"""Durable job handlers for per-firm Asana task creation and SharePoint document filing."""

import base64
import json

import httpx
from sqlalchemy import select
from sqlalchemy.orm import undefer

from apps.api.core.config import load_settings
from apps.api.core.secrets import decrypt_secret
from apps.api.db.workspace_crm import (
    WorkspaceDocument, WorkspaceDocumentFiling, WorkspaceJob,
    WorkspaceProviderConnection, WorkspaceResourceGrant, WorkspaceTaskLink,
)
from apps.api.modules.providers import composio as composio_provider

ALLOWED_FILE_EXTENSIONS = (".txt", ".pdf", ".docx", ".png", ".jpg", ".jpeg")


def _connection_account_id(conn: WorkspaceProviderConnection) -> str:
    if conn.encrypted_credentials:
        data = json.loads(decrypt_secret(conn.encrypted_credentials))
        if data.get("connected_account_id"):
            return str(data["connected_account_id"])
    return str(conn.external_account_id or "")


async def handle_asana_create_task(session, job: WorkspaceJob) -> str:
    payload = job.payload or {}
    org_id = job.organization_id
    link = await session.scalar(select(WorkspaceTaskLink).where(
        WorkspaceTaskLink.organization_id == org_id,
        WorkspaceTaskLink.id == payload.get("task_link_id"),
    ))
    if link is None or link.status == "linked":
        return "succeeded"

    conn = await session.scalar(
        select(WorkspaceProviderConnection)
        .where(
            WorkspaceProviderConnection.organization_id == org_id,
            WorkspaceProviderConnection.id == job.connection_id,
        )
        .options(undefer(WorkspaceProviderConnection.encrypted_credentials))
    )
    grant = await session.scalar(select(WorkspaceResourceGrant).where(
        WorkspaceResourceGrant.organization_id == org_id,
        WorkspaceResourceGrant.id == job.grant_id,
    ))
    settings = load_settings()
    if conn is None or grant is None or not settings.composio_api_key:
        link.status = "failed"
        return "blocked"

    account_id = _connection_account_id(conn)
    marker = f"[cs:{job.idempotency_key}]"
    notes = f"{payload.get('notes') or ''}\n\n{marker}".strip()

    try:
        res = await composio_provider.execute_tool(
            api_key=settings.composio_api_key,
            slug="ASANA_CREATE_A_TASK",
            connected_account_id=account_id,
            user_id=org_id,
            arguments={
                "projects": [grant.external_id],
                "name": str(payload.get("title") or "Firm follow-up task"),
                "notes": notes,
            },
        )
        task = res.get("data", res) if isinstance(res, dict) else {}
        link.external_id = str(task.get("gid") or task.get("id") or "")
        link.permalink_url = task.get("permalink_url")
        link.status = "linked"
        return "succeeded"
    except (httpx.TimeoutException, httpx.HTTPStatusError, RuntimeError) as exc:
        # Reconcile by searching project tasks for the idempotency marker before retrying.
        try:
            listed = await composio_provider.execute_tool(
                api_key=settings.composio_api_key,
                slug="ASANA_GET_TASKS_FROM_A_PROJECT",
                connected_account_id=account_id,
                user_id=org_id,
                arguments={"project_gid": grant.external_id, "opt_fields": ["gid", "notes", "permalink_url"]},
            )
            items = listed.get("data", listed) if isinstance(listed, dict) else listed
            if isinstance(items, list):
                matches = [t for t in items if isinstance(t, dict) and marker in str(t.get("notes") or "")]
                if len(matches) == 1:
                    link.external_id = str(matches[0].get("gid") or "")
                    link.permalink_url = matches[0].get("permalink_url")
                    link.status = "linked"
                    return "succeeded"
                if len(matches) > 1:
                    link.status = "quarantined"
                    job.last_error = "Multiple matching Asana tasks found during reconciliation."
                    return "unknown"
        except Exception:
            pass
        if isinstance(exc, httpx.TimeoutException):
            link.status = "quarantined"
            job.last_error = "Asana create timed out and marker was not found; reconcile before retry."
            return "unknown"
        link.status = "failed"
        raise


async def handle_sharepoint_file_document(session, job: WorkspaceJob) -> str:
    payload = job.payload or {}
    org_id = job.organization_id
    filing = await session.scalar(select(WorkspaceDocumentFiling).where(
        WorkspaceDocumentFiling.organization_id == org_id,
        WorkspaceDocumentFiling.id == payload.get("filing_id"),
    ))
    if filing is None or filing.filing_state == "filed":
        return "succeeded"

    doc = await session.scalar(
        select(WorkspaceDocument)
        .where(WorkspaceDocument.organization_id == org_id, WorkspaceDocument.id == filing.document_id)
        .options(undefer(WorkspaceDocument.original))
    )
    conn = await session.scalar(
        select(WorkspaceProviderConnection)
        .where(WorkspaceProviderConnection.organization_id == org_id, WorkspaceProviderConnection.id == job.connection_id)
        .options(undefer(WorkspaceProviderConnection.encrypted_credentials))
    )
    grant = await session.scalar(select(WorkspaceResourceGrant).where(
        WorkspaceResourceGrant.organization_id == org_id,
        WorkspaceResourceGrant.id == job.grant_id,
    ))
    settings = load_settings()
    if doc is None or conn is None or grant is None or not settings.composio_api_key:
        filing.filing_state = "failed"
        filing.last_error = "Document or SharePoint connection unavailable."
        return "blocked"

    if not doc.filename.lower().endswith(ALLOWED_FILE_EXTENSIONS):
        filing.filing_state = "quarantined"
        filing.last_error = "Unsupported file type for SharePoint filing."
        return "blocked"

    account_id = _connection_account_id(conn)
    try:
        res = await composio_provider.execute_tool(
            api_key=settings.composio_api_key,
            slug="SHARE_POINT_UPLOAD_FILE",
            connected_account_id=account_id,
            user_id=org_id,
            arguments={
                "folder_id": grant.external_id,
                "filename": doc.filename,
                "content_base64": base64.b64encode(doc.original).decode("ascii"),
            },
        )
        item = res.get("data", res) if isinstance(res, dict) else {}
        filing.external_reference = str(item.get("id") or item.get("webUrl") or grant.external_id)
        filing.filing_state = "filed"
        filing.last_error = None
        return "succeeded"
    except httpx.TimeoutException:
        filing.filing_state = "quarantined"
        filing.last_error = "SharePoint upload timed out; quarantined to prevent duplicate filing."
        job.last_error = filing.last_error
        return "unknown"
    except Exception as exc:
        filing.filing_state = "failed"
        filing.last_error = str(exc)[:500]
        raise
