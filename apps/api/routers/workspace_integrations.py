"""Per-firm Composio Asana and SharePoint authorization, resource grants, and health."""

import json
from datetime import timezone
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, HttpUrl, StringConstraints
from sqlalchemy import func, select, update
from sqlalchemy.orm import undefer

from apps.api.core.config import load_settings
from apps.api.core.secrets import decrypt_secret, encrypt_secret
from apps.api.db.models import utcnow
from apps.api.db.workspace_crm import (
    WorkspaceDocument, WorkspaceDocumentFiling, WorkspaceEnquiry, WorkspaceJob,
    WorkspaceMatter, WorkspaceProviderConnection, WorkspaceResourceGrant, WorkspaceTaskLink,
)
from apps.api.modules.providers import composio as composio_provider
from apps.api.modules.workspace_jobs import enqueue
from apps.api.routers.workspace_crm import Identity, Session, ShortText, audit, scope

router = APIRouter(prefix="/api/workspaces/{organization_id}/integrations", tags=["workspace integrations"])
ProviderKey = Literal["asana", "sharepoint"]
PROVIDER_MAP = {
    "asana": "composio_asana",
    "sharepoint": "composio_sharepoint",
}


def _utc(value):
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _auth_config_id(provider: ProviderKey, settings) -> str | None:
    if provider == "asana":
        return settings.composio_asana_auth_config_id
    return settings.composio_sharepoint_auth_config_id


def _account_id(conn: WorkspaceProviderConnection) -> str:
    if conn.encrypted_credentials:
        data = json.loads(decrypt_secret(conn.encrypted_credentials))
        if data.get("connected_account_id"):
            return str(data["connected_account_id"])
    return str(conn.external_account_id or "")


class ConnectInput(BaseModel):
    callback_url: HttpUrl


class VerifyInput(BaseModel):
    connected_account_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class GrantInput(BaseModel):
    resource_type: Literal["project", "site", "folder"]
    external_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    display_name: ShortText
    capabilities: list[str] = Field(default_factory=lambda: ["read", "write"])


class AsanaTaskInput(BaseModel):
    enquiry_id: Annotated[str, StringConstraints(min_length=36, max_length=36)]
    matter_id: Annotated[str, StringConstraints(min_length=36, max_length=36)] | None = None
    grant_id: Annotated[str, StringConstraints(min_length=36, max_length=36)]
    title: ShortText
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] = ""
    idempotency_key: Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=128)]


class SharePointFileInput(BaseModel):
    document_id: Annotated[str, StringConstraints(min_length=36, max_length=36)]
    grant_id: Annotated[str, StringConstraints(min_length=36, max_length=36)]


@router.get("/health")
async def integration_health(organization_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:enquiries:read")
    conns = (await session.scalars(select(WorkspaceProviderConnection).where(
        WorkspaceProviderConnection.organization_id == organization_id,
    ).order_by(WorkspaceProviderConnection.provider))).all()
    by_provider = {c.provider: c for c in conns}

    grants = (await session.scalars(select(WorkspaceResourceGrant).where(
        WorkspaceResourceGrant.organization_id == organization_id,
        WorkspaceResourceGrant.revoked_at.is_(None),
    ).order_by(WorkspaceResourceGrant.display_name))).all()
    grants_by_conn: dict[str, list[dict]] = {}
    for g in grants:
        grants_by_conn.setdefault(g.connection_id, []).append({
            "id": g.id, "resource_type": g.resource_type, "external_id": g.external_id,
            "display_name": g.display_name, "capabilities": g.capabilities or [],
        })

    job_counts_rows = (await session.execute(select(
        WorkspaceJob.connection_id, WorkspaceJob.state, func.count(),
    ).where(
        WorkspaceJob.organization_id == organization_id,
        WorkspaceJob.connection_id.is_not(None),
    ).group_by(WorkspaceJob.connection_id, WorkspaceJob.state))).all()
    backlog: dict[str, dict[str, int]] = {}
    for conn_id, state, count in job_counts_rows:
        backlog.setdefault(conn_id, {})[state] = count

    items = []
    for key, provider_name in PROVIDER_MAP.items():
        conn = by_provider.get(provider_name)
        if conn is None:
            items.append({
                "provider": key, "status": "not_started", "scopes": [],
                "last_verified_at": None, "last_error": None, "grants": [], "backlog": {},
            })
        else:
            items.append({
                "provider": key,
                "connection_id": conn.id,
                "status": conn.status,
                "external_account_id": conn.external_account_id,
                "scopes": conn.scopes or [],
                "last_verified_at": _utc(conn.last_verified_at),
                "last_error": conn.last_error,
                "grants": grants_by_conn.get(conn.id, []),
                "backlog": backlog.get(conn.id, {}),
            })
    return items


@router.post("/{provider}/connect")
async def connect_provider(
    organization_id: str, provider: ProviderKey, data: ConnectInput, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:integrations:manage", write=True)
    settings = load_settings()
    auth_config_id = _auth_config_id(provider, settings)
    if not settings.composio_api_key or not auth_config_id:
        raise HTTPException(503, f"Composio {provider} authorization is not configured.")

    provider_name = PROVIDER_MAP[provider]
    conn = await session.scalar(select(WorkspaceProviderConnection).where(
        WorkspaceProviderConnection.organization_id == organization_id,
        WorkspaceProviderConnection.provider == provider_name,
    ))
    if conn is None:
        conn = WorkspaceProviderConnection(
            organization_id=organization_id, provider=provider_name, status="authorization_pending",
        )
        session.add(conn)
        await session.flush()
    else:
        conn.status = "authorization_pending"
        conn.last_error = None

    try:
        link = await composio_provider.create_connection_link(
            api_key=settings.composio_api_key,
            user_id=organization_id,
            auth_config_id=auth_config_id,
            callback_url=str(data.callback_url),
        )
    except httpx.HTTPError as exc:
        conn.status = "degraded"
        conn.last_error = f"Composio link error: {exc}"[:500]
        await session.commit()
        raise HTTPException(502, "Could not start provider authorization.") from None

    if link.get("id"):
        conn.external_account_id = str(link["id"])
    audit(session, organization_id, identity, conn.id, "integration.connect_started", {"provider": provider})
    await session.commit()
    return {
        "connection_id": conn.id,
        "status": conn.status,
        "redirect_url": link.get("redirect_url"),
    }


@router.post("/{provider}/verify")
async def verify_provider(
    organization_id: str, provider: ProviderKey, data: VerifyInput, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:integrations:manage", write=True)
    settings = load_settings()
    if not settings.composio_api_key:
        raise HTTPException(503, "Composio is not configured.")
    provider_name = PROVIDER_MAP[provider]
    conn = await session.scalar(select(WorkspaceProviderConnection).where(
        WorkspaceProviderConnection.organization_id == organization_id,
        WorkspaceProviderConnection.provider == provider_name,
    ))
    if conn is None:
        conn = WorkspaceProviderConnection(
            organization_id=organization_id, provider=provider_name, status="verifying",
        )
        session.add(conn)
        await session.flush()
    else:
        conn.status = "verifying"

    try:
        account = await composio_provider.get_connected_account(
            api_key=settings.composio_api_key, connected_account_id=data.connected_account_id,
        )
    except httpx.HTTPError as exc:
        conn.status = "degraded"
        conn.last_error = f"Verification error: {exc}"[:500]
        await session.commit()
        raise HTTPException(502, "Could not verify provider connection.") from None

    if account.get("user_id") != organization_id or account.get("status") != "ACTIVE":
        conn.status = "degraded"
        conn.last_error = "Connected account does not match this firm or is inactive."
        await session.commit()
        raise HTTPException(403, "Connected account is not active for this firm.")

    conn.external_account_id = data.connected_account_id
    conn.encrypted_credentials = encrypt_secret(json.dumps({
        "connected_account_id": data.connected_account_id,
    }))
    conn.scopes = account.get("scopes") if isinstance(account.get("scopes"), list) else []
    conn.status = "connected"
    conn.last_verified_at = utcnow()
    conn.last_error = None
    conn.version += 1
    audit(session, organization_id, identity, conn.id, "integration.connected", {"provider": provider})
    await session.commit()
    return {"connection_id": conn.id, "status": conn.status, "scopes": conn.scopes}


@router.get("/{provider}/resources")
async def list_provider_resources(organization_id: str, provider: ProviderKey, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:integrations:manage")
    settings = load_settings()
    if not settings.composio_api_key:
        raise HTTPException(503, "Composio is not configured.")
    conn = await session.scalar(
        select(WorkspaceProviderConnection)
        .where(
            WorkspaceProviderConnection.organization_id == organization_id,
            WorkspaceProviderConnection.provider == PROVIDER_MAP[provider],
            WorkspaceProviderConnection.status == "connected",
        )
        .options(undefer(WorkspaceProviderConnection.encrypted_credentials))
    )
    if conn is None:
        raise HTTPException(409, f"Connect {provider} before listing resources.")
    slug = "ASANA_GET_MULTIPLE_PROJECTS" if provider == "asana" else "SHARE_POINT_LIST_SITES"
    res = await composio_provider.execute_tool(
        api_key=settings.composio_api_key,
        slug=slug,
        connected_account_id=_account_id(conn),
        user_id=organization_id,
        arguments={},
    )
    items = res.get("data", res) if isinstance(res, dict) else res
    return items if isinstance(items, list) else []


@router.post("/{provider}/grants", status_code=201)
async def add_resource_grant(
    organization_id: str, provider: ProviderKey, data: GrantInput, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:integrations:manage", write=True)
    settings = load_settings()
    if not settings.composio_api_key:
        raise HTTPException(503, "Composio is not configured.")
    conn = await session.scalar(
        select(WorkspaceProviderConnection)
        .where(
            WorkspaceProviderConnection.organization_id == organization_id,
            WorkspaceProviderConnection.provider == PROVIDER_MAP[provider],
            WorkspaceProviderConnection.status == "connected",
        )
        .options(undefer(WorkspaceProviderConnection.encrypted_credentials))
    )
    if conn is None:
        raise HTTPException(409, f"Connect {provider} before granting resources.")

    # Verify read access to the selected resource before activating grant.
    verify_slug = "ASANA_GET_A_PROJECT" if provider == "asana" else "SHARE_POINT_GET_ITEM"
    verify_args = {"project_gid": data.external_id} if provider == "asana" else {"item_id": data.external_id}
    try:
        await composio_provider.execute_tool(
            api_key=settings.composio_api_key,
            slug=verify_slug,
            connected_account_id=_account_id(conn),
            user_id=organization_id,
            arguments=verify_args,
        )
    except (httpx.HTTPError, RuntimeError, ValueError):
        raise HTTPException(422, "Could not verify read access to the selected resource.") from None

    grant = await session.scalar(select(WorkspaceResourceGrant).where(
        WorkspaceResourceGrant.organization_id == organization_id,
        WorkspaceResourceGrant.connection_id == conn.id,
        WorkspaceResourceGrant.resource_type == data.resource_type,
        WorkspaceResourceGrant.external_id == data.external_id,
    ))
    if grant is None:
        grant = WorkspaceResourceGrant(
            organization_id=organization_id,
            connection_id=conn.id,
            **data.model_dump(),
        )
        session.add(grant)
        await session.flush()
    else:
        grant.display_name = data.display_name
        grant.capabilities = data.capabilities
        grant.revoked_at = None

    audit(session, organization_id, identity, grant.id, "integration.grant_added", {
        "provider": provider, "resource_type": data.resource_type,
    })
    await session.commit()
    return {
        "id": grant.id, "resource_type": grant.resource_type, "external_id": grant.external_id,
        "display_name": grant.display_name, "capabilities": grant.capabilities,
    }


@router.delete("/{provider}/grants/{grant_id}")
async def revoke_resource_grant(
    organization_id: str, provider: ProviderKey, grant_id: str, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:integrations:manage", write=True)
    grant = await session.scalar(select(WorkspaceResourceGrant).where(
        WorkspaceResourceGrant.organization_id == organization_id,
        WorkspaceResourceGrant.id == grant_id,
    ))
    if grant is None:
        raise HTTPException(404, "Resource grant not found.")
    grant.revoked_at = utcnow()
    await session.execute(
        update(WorkspaceJob)
        .where(
            WorkspaceJob.organization_id == organization_id,
            WorkspaceJob.grant_id == grant.id,
            WorkspaceJob.state.in_(("pending", "failed")),
        )
        .values(state="blocked", last_error="Resource grant revoked.", updated_at=utcnow())
    )
    audit(session, organization_id, identity, grant.id, "integration.grant_revoked", {"provider": provider})
    await session.commit()
    return {"revoked": True}


@router.post("/{provider}/disconnect")
async def disconnect_provider(
    organization_id: str, provider: ProviderKey, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:integrations:manage", write=True)
    settings = load_settings()
    conn = await session.scalar(
        select(WorkspaceProviderConnection)
        .where(
            WorkspaceProviderConnection.organization_id == organization_id,
            WorkspaceProviderConnection.provider == PROVIDER_MAP[provider],
        )
        .options(undefer(WorkspaceProviderConnection.encrypted_credentials))
    )
    if conn is None:
        raise HTTPException(404, "Integration connection not found.")
    account_id = _account_id(conn)
    if account_id and settings.composio_api_key:
        try:
            await composio_provider.delete_connected_account(
                api_key=settings.composio_api_key, connected_account_id=account_id,
            )
        except httpx.HTTPError:
            pass

    now = utcnow()
    conn.status = "disconnected"
    conn.encrypted_credentials = None
    conn.version += 1
    await session.execute(
        update(WorkspaceResourceGrant)
        .where(WorkspaceResourceGrant.organization_id == organization_id, WorkspaceResourceGrant.connection_id == conn.id)
        .values(revoked_at=now)
    )
    await session.execute(
        update(WorkspaceJob)
        .where(
            WorkspaceJob.organization_id == organization_id,
            WorkspaceJob.connection_id == conn.id,
            WorkspaceJob.state.in_(("pending", "failed")),
        )
        .values(state="blocked", last_error=f"{provider} integration disconnected.", updated_at=now)
    )
    audit(session, organization_id, identity, conn.id, "integration.disconnected", {"provider": provider})
    await session.commit()
    return {"status": conn.status}


@router.post("/asana/tasks", status_code=202)
async def queue_asana_task(
    organization_id: str, data: AsanaTaskInput, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:enquiries:write", write=True)
    enq_id = await session.scalar(select(WorkspaceEnquiry.id).where(
        WorkspaceEnquiry.organization_id == organization_id, WorkspaceEnquiry.id == data.enquiry_id,
    ))
    if enq_id is None:
        raise HTTPException(404, "Enquiry not found.")
    if data.matter_id and await session.scalar(select(WorkspaceMatter.id).where(
        WorkspaceMatter.organization_id == organization_id, WorkspaceMatter.id == data.matter_id,
    )) is None:
        raise HTTPException(404, "Matter not found.")
    conn = await session.scalar(select(WorkspaceProviderConnection).where(
        WorkspaceProviderConnection.organization_id == organization_id,
        WorkspaceProviderConnection.provider == "composio_asana",
        WorkspaceProviderConnection.status == "connected",
    ))
    if conn is None:
        raise HTTPException(409, "Asana is not connected for this firm.")
    grant = await session.scalar(select(WorkspaceResourceGrant).where(
        WorkspaceResourceGrant.organization_id == organization_id,
        WorkspaceResourceGrant.id == data.grant_id,
        WorkspaceResourceGrant.connection_id == conn.id,
        WorkspaceResourceGrant.revoked_at.is_(None),
    ))
    if grant is None:
        raise HTTPException(403, "Choose an active Asana project grant for this firm.")

    existing = await session.scalar(select(WorkspaceTaskLink).where(
        WorkspaceTaskLink.organization_id == organization_id,
        WorkspaceTaskLink.idempotency_key == data.idempotency_key,
    ))
    if existing is not None:
        return {"task_link_id": existing.id, "status": existing.status, "external_id": existing.external_id}

    link = WorkspaceTaskLink(
        organization_id=organization_id,
        enquiry_id=data.enquiry_id,
        matter_id=data.matter_id,
        connection_id=conn.id,
        grant_id=grant.id,
        idempotency_key=data.idempotency_key,
        status="pending",
    )
    session.add(link)
    await session.flush()
    await enqueue(
        session,
        organization_id,
        "asana.create_task",
        {"task_link_id": link.id, "title": data.title, "notes": data.notes},
        idempotency_key=f"asana:{data.idempotency_key}",
        connection_id=conn.id,
        grant_id=grant.id,
    )
    audit(session, organization_id, identity, link.id, "asana.task_queued", {"enquiry_id": data.enquiry_id})
    await session.commit()
    return {"task_link_id": link.id, "status": link.status}


@router.post("/sharepoint/file-document", status_code=202)
async def queue_sharepoint_filing(
    organization_id: str, data: SharePointFileInput, session: Session, identity: Identity,
):
    permissions = await scope(session, identity, organization_id, "firm:enquiries:write", write=True)
    doc_stmt = select(WorkspaceDocument).where(
        WorkspaceDocument.organization_id == organization_id, WorkspaceDocument.id == data.document_id,
    )
    if "firm:settings:write" not in permissions:
        doc_stmt = doc_stmt.where(WorkspaceDocument.access_category == "firm")
    doc = await session.scalar(doc_stmt)
    if doc is None:
        raise HTTPException(404, "Document not found.")
    conn = await session.scalar(select(WorkspaceProviderConnection).where(
        WorkspaceProviderConnection.organization_id == organization_id,
        WorkspaceProviderConnection.provider == "composio_sharepoint",
        WorkspaceProviderConnection.status == "connected",
    ))
    if conn is None:
        raise HTTPException(409, "SharePoint is not connected for this firm.")
    grant = await session.scalar(select(WorkspaceResourceGrant).where(
        WorkspaceResourceGrant.organization_id == organization_id,
        WorkspaceResourceGrant.id == data.grant_id,
        WorkspaceResourceGrant.connection_id == conn.id,
        WorkspaceResourceGrant.revoked_at.is_(None),
    ))
    if grant is None:
        raise HTTPException(403, "Choose an active SharePoint folder grant for this firm.")

    filing = await session.scalar(select(WorkspaceDocumentFiling).where(
        WorkspaceDocumentFiling.organization_id == organization_id,
        WorkspaceDocumentFiling.document_id == doc.id,
        WorkspaceDocumentFiling.grant_id == grant.id,
    ))
    if filing is None:
        filing = WorkspaceDocumentFiling(
            organization_id=organization_id,
            document_id=doc.id,
            connection_id=conn.id,
            grant_id=grant.id,
            sha256=doc.sha256,
            filing_state="pending",
        )
        session.add(filing)
        await session.flush()
    await enqueue(
        session,
        organization_id,
        "sharepoint.file_document",
        {"filing_id": filing.id},
        idempotency_key=f"sp:{doc.id}:{grant.id}:v{filing.version}",
        connection_id=conn.id,
        grant_id=grant.id,
    )
    audit(session, organization_id, identity, filing.id, "sharepoint.filing_queued", {"document_id": doc.id})
    await session.commit()
    return {"filing_id": filing.id, "filing_state": filing.filing_state}
