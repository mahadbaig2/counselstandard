"""Tenant-scoped WhatsApp Business onboarding, webhook routing, and shared inbox."""

import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.core.config import load_settings
from apps.api.core.secrets import encrypt_secret
from apps.api.db.models import Organization, utcnow
from apps.api.db.session import get_db
from apps.api.db.workspace_crm import (
    WorkspaceContact, WorkspaceConversation, WorkspaceConversationNote,
    WorkspaceEnquiry, WorkspaceJob, WorkspaceMessage,
    WorkspaceProviderConnection, WorkspaceProviderEvent,
    WorkspaceSubscription, WorkspaceTemplate, WorkspaceWhatsappRouting,
)
from apps.api.modules.providers import meta as meta_provider
from apps.api.modules.workspace_jobs import enqueue
from apps.api.routers.workspace_crm import Identity, Session, active_assignee, audit, scope, set_firm_scope

router = APIRouter(prefix="/api/workspaces/{organization_id}", tags=["workspace whatsapp"])
webhook_router = APIRouter(prefix="/api/webhooks/meta/workspace", tags=["workspace whatsapp webhook"])


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class WhatsappConnectInput(BaseModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2048)]
    waba_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    phone_number_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class AutoAckInput(BaseModel):
    enabled: bool
    template_id: Annotated[str, StringConstraints(min_length=36, max_length=36)] | None = None


class ConversationUpdateInput(BaseModel):
    version: int = Field(ge=1)
    assigned_user_id: Annotated[str, StringConstraints(min_length=1, max_length=64)] | None = None
    human_takeover: bool | None = None
    mark_read: bool = False


class NoteInput(BaseModel):
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


class SendMessageInput(BaseModel):
    version: int = Field(ge=1)
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4096)] | None = None
    template_id: Annotated[str, StringConstraints(min_length=36, max_length=36)] | None = None


@router.get("/whatsapp/status")
async def whatsapp_status(organization_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:enquiries:read")
    org = await session.get(Organization, organization_id)
    conn = await session.scalar(select(WorkspaceProviderConnection).where(
        WorkspaceProviderConnection.organization_id == organization_id,
        WorkspaceProviderConnection.provider == "meta_whatsapp",
    ).order_by(WorkspaceProviderConnection.created_at.desc()))
    if conn is None:
        return {
            "status": "not_started",
            "external_account_id": None,
            "scopes": [],
            "last_verified_at": None,
            "last_error": None,
            "auto_ack_enabled": bool(org and org.auto_ack_enabled),
            "auto_ack_template_id": org.auto_ack_template_id if org else None,
        }
    return {
        "connection_id": conn.id,
        "status": conn.status,
        "external_account_id": conn.external_account_id,
        "scopes": conn.scopes or [],
        "last_verified_at": _utc(conn.last_verified_at),
        "last_error": conn.last_error,
        "auto_ack_enabled": bool(org and org.auto_ack_enabled),
        "auto_ack_template_id": org.auto_ack_template_id if org else None,
    }


@router.post("/whatsapp/connect")
async def connect_whatsapp(
    organization_id: str, data: WhatsappConnectInput, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:integrations:manage", write=True)
    settings = load_settings()
    app_secret = settings.meta_app_secret or settings.meta_webhook_app_secret
    if not settings.meta_app_id or not app_secret:
        raise HTTPException(503, "Meta WhatsApp onboarding is not configured for this deployment.")

    existing_routing = await session.get(WorkspaceWhatsappRouting, data.phone_number_id)
    if existing_routing is not None and existing_routing.active and existing_routing.organization_id != organization_id:
        raise HTTPException(409, "This WhatsApp phone number is already connected to another firm.")

    conn = await session.scalar(select(WorkspaceProviderConnection).where(
        WorkspaceProviderConnection.organization_id == organization_id,
        WorkspaceProviderConnection.provider == "meta_whatsapp",
    ))
    sub = await session.get(WorkspaceSubscription, organization_id)
    if sub is not None and (conn is None or conn.status != "connected"):
        connected_count = await session.scalar(select(func.count()).select_from(WorkspaceProviderConnection).where(
            WorkspaceProviderConnection.organization_id == organization_id,
            WorkspaceProviderConnection.provider == "meta_whatsapp",
            WorkspaceProviderConnection.status == "connected",
        )) or 0
        if connected_count >= sub.whatsapp_numbers:
            raise HTTPException(402, "WhatsApp number limit reached for this firm's plan.")
    if conn is None:
        conn = WorkspaceProviderConnection(
            organization_id=organization_id,
            provider="meta_whatsapp",
            status="verifying",
            external_account_id=data.phone_number_id,
        )
        session.add(conn)
        await session.flush()
    else:
        conn.external_account_id = data.phone_number_id
        conn.status = "verifying"

    try:
        token_data = await meta_provider.exchange_embedded_signup_code(
            data.code, app_id=settings.meta_app_id, app_secret=app_secret,
            graph_version=settings.meta_graph_version,
        )
        access_token = str(token_data.get("access_token") or "")
        if not access_token:
            raise ValueError("Meta did not return an access token.")
        await meta_provider.fetch_phone_number(
            data.waba_id, data.phone_number_id, access_token, graph_version=settings.meta_graph_version,
        )
        await meta_provider.subscribe_app(
            data.waba_id, access_token, graph_version=settings.meta_graph_version,
        )
    except (httpx.HTTPError, ValueError) as exc:
        conn.status = "degraded"
        conn.last_error = f"Meta verification failed: {exc}"[:500]
        await session.commit()
        raise HTTPException(502, "Could not verify WhatsApp Business assets with Meta.") from None

    conn.encrypted_credentials = encrypt_secret(json.dumps({
        "access_token": access_token,
        "waba_id": data.waba_id,
    }))
    conn.scopes = ["whatsapp_business_management", "whatsapp_business_messaging"]
    conn.status = "connected"
    conn.last_verified_at = utcnow()
    conn.last_error = None
    conn.version += 1

    if existing_routing is None:
        session.add(WorkspaceWhatsappRouting(
            phone_number_id=data.phone_number_id,
            organization_id=organization_id,
            connection_id=conn.id,
            waba_id=data.waba_id,
            active=True,
            updated_at=utcnow(),
        ))
    else:
        existing_routing.organization_id = organization_id
        existing_routing.connection_id = conn.id
        existing_routing.waba_id = data.waba_id
        existing_routing.active = True
        existing_routing.updated_at = utcnow()

    audit(session, organization_id, identity, conn.id, "whatsapp.connected", {
        "phone_number_id": data.phone_number_id,
    })
    await session.commit()
    return {
        "connection_id": conn.id,
        "status": conn.status,
        "external_account_id": conn.external_account_id,
        "scopes": conn.scopes,
        "last_verified_at": _utc(conn.last_verified_at),
    }


@router.post("/whatsapp/disconnect")
async def disconnect_whatsapp(organization_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:integrations:manage", write=True)
    conn = await session.scalar(select(WorkspaceProviderConnection).where(
        WorkspaceProviderConnection.organization_id == organization_id,
        WorkspaceProviderConnection.provider == "meta_whatsapp",
    ))
    sub = await session.get(WorkspaceSubscription, organization_id)
    if sub is not None and (conn is None or conn.status != "connected"):
        connected_count = await session.scalar(select(func.count()).select_from(WorkspaceProviderConnection).where(
            WorkspaceProviderConnection.organization_id == organization_id,
            WorkspaceProviderConnection.provider == "meta_whatsapp",
            WorkspaceProviderConnection.status == "connected",
        )) or 0
        if connected_count >= sub.whatsapp_numbers:
            raise HTTPException(402, "WhatsApp number limit reached for this firm's plan.")
    if conn is None:
        raise HTTPException(404, "WhatsApp connection not found.")

    conn.status = "disconnected"
    conn.encrypted_credentials = None
    conn.version += 1
    if conn.external_account_id:
        routing = await session.get(WorkspaceWhatsappRouting, conn.external_account_id)
        if routing is not None and routing.organization_id == organization_id:
            routing.active = False
            routing.updated_at = utcnow()

    await session.execute(
        update(WorkspaceJob)
        .where(
            WorkspaceJob.organization_id == organization_id,
            WorkspaceJob.connection_id == conn.id,
            WorkspaceJob.state.in_(("pending", "failed")),
        )
        .values(state="blocked", last_error="WhatsApp connection disconnected.", updated_at=utcnow())
    )
    audit(session, organization_id, identity, conn.id, "whatsapp.disconnected", {})
    await session.commit()
    return {"status": conn.status}


@router.patch("/whatsapp/auto-ack")
async def set_auto_ack(organization_id: str, data: AutoAckInput, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write", write=True)
    org = await session.get(Organization, organization_id)
    if org is None:
        raise HTTPException(404, "Firm not found.")
    if data.enabled:
        if not data.template_id:
            raise HTTPException(422, "Choose an approved WhatsApp template for auto-acknowledgement.")
        tpl = await session.scalar(select(WorkspaceTemplate).where(
            WorkspaceTemplate.organization_id == organization_id,
            WorkspaceTemplate.id == data.template_id,
            WorkspaceTemplate.channel == "whatsapp",
            WorkspaceTemplate.approved_at.is_not(None),
        ))
        if tpl is None:
            raise HTTPException(422, "Choose an approved WhatsApp template belonging to this firm.")
    org.auto_ack_enabled = data.enabled
    org.auto_ack_template_id = data.template_id
    audit(session, organization_id, identity, organization_id, "whatsapp.auto_ack_updated", {
        "enabled": data.enabled, "template_id": data.template_id,
    })
    await session.commit()
    return {"auto_ack_enabled": org.auto_ack_enabled, "auto_ack_template_id": org.auto_ack_template_id}


def _serialize_conversation(conv: WorkspaceConversation, contact: WorkspaceContact | None) -> dict:
    return {
        "id": conv.id,
        "connection_id": conv.connection_id,
        "contact_id": conv.contact_id,
        "contact_name": contact.full_name if contact else conv.wa_id,
        "opted_out": bool(contact and contact.opted_out_at is not None),
        "enquiry_id": conv.enquiry_id,
        "wa_id": conv.wa_id,
        "assigned_user_id": conv.assigned_user_id,
        "human_takeover": conv.human_takeover,
        "contact_match": conv.contact_match,
        "last_inbound_at": _utc(conv.last_inbound_at),
        "unread_count": conv.unread_count,
        "version": conv.version,
        "created_at": _utc(conv.created_at),
    }


def _serialize_message(msg: WorkspaceMessage) -> dict:
    return {
        "id": msg.id,
        "conversation_id": msg.conversation_id,
        "direction": msg.direction,
        "body": msg.body,
        "media": msg.media,
        "provider_message_id": msg.provider_message_id,
        "status": msg.status,
        "author_id": msg.author_id,
        "template_name": msg.template_name,
        "error": msg.error,
        "created_at": _utc(msg.created_at),
    }


@router.get("/conversations")
async def list_conversations(
    organization_id: str, session: Session, identity: Identity,
    filter: Literal["all", "assigned", "unassigned", "unread"] = "all",
    offset: int = Query(0, ge=0),
):
    await scope(session, identity, organization_id, "firm:enquiries:read")
    stmt = select(WorkspaceConversation, WorkspaceContact).join(
        WorkspaceContact,
        (WorkspaceContact.organization_id == WorkspaceConversation.organization_id)
        & (WorkspaceContact.id == WorkspaceConversation.contact_id),
    ).where(WorkspaceConversation.organization_id == organization_id)
    if filter == "assigned":
        stmt = stmt.where(WorkspaceConversation.assigned_user_id == identity.user_id)
    elif filter == "unassigned":
        stmt = stmt.where(WorkspaceConversation.assigned_user_id.is_(None))
    elif filter == "unread":
        stmt = stmt.where(WorkspaceConversation.unread_count > 0)
    rows = (await session.execute(stmt.order_by(
        WorkspaceConversation.last_inbound_at.desc(), WorkspaceConversation.id,
    ).offset(offset).limit(50))).all()
    return [_serialize_conversation(conv, contact) for conv, contact in rows]


@router.get("/conversations/{conversation_id}")
async def get_conversation(organization_id: str, conversation_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:enquiries:read")
    row = (await session.execute(
        select(WorkspaceConversation, WorkspaceContact)
        .join(
            WorkspaceContact,
            (WorkspaceContact.organization_id == WorkspaceConversation.organization_id)
            & (WorkspaceContact.id == WorkspaceConversation.contact_id),
        )
        .where(
            WorkspaceConversation.organization_id == organization_id,
            WorkspaceConversation.id == conversation_id,
        )
    )).one_or_none()
    if row is None:
        raise HTTPException(404, "Conversation not found.")
    conv, contact = row
    messages = (await session.scalars(select(WorkspaceMessage).where(
        WorkspaceMessage.organization_id == organization_id,
        WorkspaceMessage.conversation_id == conversation_id,
    ).order_by(WorkspaceMessage.created_at, WorkspaceMessage.id))).all()
    notes = (await session.scalars(select(WorkspaceConversationNote).where(
        WorkspaceConversationNote.organization_id == organization_id,
        WorkspaceConversationNote.conversation_id == conversation_id,
    ).order_by(WorkspaceConversationNote.created_at, WorkspaceConversationNote.id))).all()
    return {
        **_serialize_conversation(conv, contact),
        "messages": [_serialize_message(m) for m in messages],
        "notes": [{
            "id": n.id, "author_id": n.author_id, "body": n.body, "created_at": _utc(n.created_at),
        } for n in notes],
    }


@router.patch("/conversations/{conversation_id}")
async def update_conversation(
    organization_id: str, conversation_id: str, data: ConversationUpdateInput, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:enquiries:write", write=True)
    conv = await session.scalar(select(WorkspaceConversation).where(
        WorkspaceConversation.organization_id == organization_id,
        WorkspaceConversation.id == conversation_id,
    ))
    if conv is None:
        raise HTTPException(404, "Conversation not found.")
    if conv.version != data.version:
        raise HTTPException(409, "Conversation changed. Reload before saving.")
    values: dict = {"version": data.version + 1}
    fields_set = data.model_fields_set
    if "assigned_user_id" in fields_set:
        if data.assigned_user_id and not await active_assignee(session, organization_id, data.assigned_user_id):
            raise HTTPException(422, "Choose an active firm member.")
        values["assigned_user_id"] = data.assigned_user_id
    if "human_takeover" in fields_set and data.human_takeover is not None:
        values["human_takeover"] = data.human_takeover
    if data.mark_read:
        values["unread_count"] = 0

    result = await session.execute(
        update(WorkspaceConversation)
        .where(
            WorkspaceConversation.organization_id == organization_id,
            WorkspaceConversation.id == conversation_id,
            WorkspaceConversation.version == data.version,
        )
        .values(**values)
        .returning(WorkspaceConversation),
        execution_options={"populate_existing": True},
    )
    updated = result.scalar_one_or_none()
    if updated is None:
        raise HTTPException(409, "Conversation changed. Reload before saving.")
    contact = await session.get(WorkspaceContact, updated.contact_id)
    audit(session, organization_id, identity, updated.id, "conversation.updated", {
        "assigned_user_id": updated.assigned_user_id, "human_takeover": updated.human_takeover,
    })
    await session.commit()
    return _serialize_conversation(updated, contact)


@router.post("/conversations/{conversation_id}/notes", status_code=201)
async def add_note(
    organization_id: str, conversation_id: str, data: NoteInput, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:enquiries:write", write=True)
    conv_id = await session.scalar(select(WorkspaceConversation.id).where(
        WorkspaceConversation.organization_id == organization_id,
        WorkspaceConversation.id == conversation_id,
    ))
    if conv_id is None:
        raise HTTPException(404, "Conversation not found.")
    note = WorkspaceConversationNote(
        organization_id=organization_id, conversation_id=conversation_id,
        author_id=identity.user_id, body=data.body,
    )
    session.add(note)
    await session.flush()
    audit(session, organization_id, identity, conversation_id, "conversation.note_added", {})
    await session.commit()
    return {"id": note.id, "author_id": note.author_id, "body": note.body, "created_at": _utc(note.created_at)}


@router.post("/conversations/{conversation_id}/messages", status_code=202)
async def send_conversation_message(
    organization_id: str, conversation_id: str, data: SendMessageInput, session: Session, identity: Identity,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key", min_length=8, max_length=128)] = None,
):
    await scope(session, identity, organization_id, "firm:enquiries:write", write=True)
    if not data.body and not data.template_id:
        raise HTTPException(422, "Provide a message body or an approved WhatsApp template.")

    conv = await session.scalar(select(WorkspaceConversation).where(
        WorkspaceConversation.organization_id == organization_id,
        WorkspaceConversation.id == conversation_id,
    ))
    if conv is None:
        raise HTTPException(404, "Conversation not found.")
    conn = await session.scalar(select(WorkspaceProviderConnection).where(
        WorkspaceProviderConnection.organization_id == organization_id,
        WorkspaceProviderConnection.id == conv.connection_id,
    ))
    if conn is None or conn.status != "connected":
        raise HTTPException(409, "WhatsApp is not connected for this firm.")
    contact = await session.scalar(select(WorkspaceContact).where(
        WorkspaceContact.organization_id == organization_id,
        WorkspaceContact.id == conv.contact_id,
    ))
    if contact is not None and contact.opted_out_at is not None:
        raise HTTPException(422, "This contact has opted out of messages.")

    now = utcnow()
    template_name = None
    template_lang = "en"
    body = data.body
    if data.template_id:
        tpl = await session.scalar(select(WorkspaceTemplate).where(
            WorkspaceTemplate.organization_id == organization_id,
            WorkspaceTemplate.id == data.template_id,
            WorkspaceTemplate.channel == "whatsapp",
            WorkspaceTemplate.approved_at.is_not(None),
        ))
        if tpl is None:
            raise HTTPException(422, "Choose an approved WhatsApp template.")
        template_name = tpl.meta_template_name or tpl.name
        template_lang = tpl.language
        body = body or tpl.body
    else:
        last_in = _utc(conv.last_inbound_at)
        if last_in is None or (now - last_in) > timedelta(hours=24):
            raise HTTPException(422, "24-hour customer service window closed; choose an approved WhatsApp template.")

    if idempotency_key:
        existing = await session.scalar(select(WorkspaceMessage).where(
            WorkspaceMessage.organization_id == organization_id,
            WorkspaceMessage.idempotency_key == idempotency_key,
        ))
        if existing is not None:
            return _serialize_message(existing)

    # Optimistic version bump prevents simultaneous staff sends.
    bumped = await session.execute(
        update(WorkspaceConversation)
        .where(
            WorkspaceConversation.organization_id == organization_id,
            WorkspaceConversation.id == conversation_id,
            WorkspaceConversation.version == data.version,
        )
        .values(version=data.version + 1, human_takeover=True)
        .returning(WorkspaceConversation),
        execution_options={"populate_existing": True},
    )
    if bumped.scalar_one_or_none() is None:
        raise HTTPException(409, "Another staff update happened first. Reload the conversation before sending.")

    msg_key = idempotency_key or f"wa:out:{secrets.token_hex(16)}"
    msg = WorkspaceMessage(
        organization_id=organization_id,
        conversation_id=conversation_id,
        direction="outbound",
        body=body,
        status="queued",
        author_id=identity.user_id,
        template_name=template_name,
        idempotency_key=msg_key,
    )
    session.add(msg)
    await session.flush()
    await enqueue(
        session,
        organization_id,
        "whatsapp.send",
        {"message_id": msg.id, "language": template_lang},
        idempotency_key=msg_key,
        connection_id=conn.id,
    )
    if conv.enquiry_id:
        enq = await session.scalar(select(WorkspaceEnquiry).where(
            WorkspaceEnquiry.organization_id == organization_id,
            WorkspaceEnquiry.id == conv.enquiry_id,
        ))
        if enq is not None and enq.first_response_at is None:
            enq.first_response_at = now
    audit(session, organization_id, identity, msg.id, "whatsapp.queued", {"conversation_id": conversation_id})
    await session.commit()
    return _serialize_message(msg)


@router.post("/conversations/{conversation_id}/messages/{message_id}/reconcile")
async def reconcile_unknown_message(
    organization_id: str, conversation_id: str, message_id: str, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:enquiries:write", write=True)
    msg = await session.scalar(select(WorkspaceMessage).where(
        WorkspaceMessage.organization_id == organization_id,
        WorkspaceMessage.conversation_id == conversation_id,
        WorkspaceMessage.id == message_id,
    ))
    if msg is None:
        raise HTTPException(404, "Message not found.")
    if msg.status != "unknown":
        raise HTTPException(409, "Only messages with unknown delivery status can be reconciled.")
    msg.status = "failed"
    msg.error = "Marked failed by staff after uncertain provider timeout."
    audit(session, organization_id, identity, msg.id, "whatsapp.reconciled", {})
    await session.commit()
    return _serialize_message(msg)


@webhook_router.get("")
async def verify_workspace_webhook(request: Request):
    settings = load_settings()
    expected = settings.meta_webhook_verify_token or ""
    params = request.query_params
    if (
        not expected
        or params.get("hub.mode") != "subscribe"
        or not secrets.compare_digest(params.get("hub.verify_token", ""), expected)
    ):
        raise HTTPException(403, "Webhook verification failed.")
    challenge = params.get("hub.challenge", "")
    if not challenge or len(challenge) > 256:
        raise HTTPException(400, "Invalid webhook challenge.")
    return PlainTextResponse(challenge)


@webhook_router.post("")
async def receive_workspace_webhook(
    request: Request,
    session: AsyncSession = Depends(get_db),
    signature: str | None = Header(None, alias="X-Hub-Signature-256"),
):
    settings = load_settings()
    secret = settings.meta_app_secret or settings.meta_webhook_app_secret
    if not secret:
        raise HTTPException(503, "Webhook signature secret is not configured.")
    body = await request.body()
    expected = "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    if not signature or not hmac.compare_digest(signature, expected):
        raise HTTPException(401, "Invalid webhook signature.")

    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise HTTPException(400, "Invalid JSON payload.") from None

    received = 0
    dropped = 0
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            value = change.get("value") or {}
            phone_number_id = str((value.get("metadata") or {}).get("phone_number_id") or "")
            if not phone_number_id:
                dropped += 1
                continue
            routing = await session.get(WorkspaceWhatsappRouting, phone_number_id)
            if routing is None or not routing.active:
                dropped += 1
                continue
            org_id = routing.organization_id
            await set_firm_scope(session, org_id)
            conn = await session.scalar(select(WorkspaceProviderConnection).where(
                WorkspaceProviderConnection.organization_id == org_id,
                WorkspaceProviderConnection.id == routing.connection_id,
                WorkspaceProviderConnection.status == "connected",
            ))
            if conn is None:
                dropped += 1
                continue

            contacts_map = {
                str(c.get("wa_id")): (c.get("profile") or {}).get("name")
                for c in (value.get("contacts") or [])
                if isinstance(c, dict) and c.get("wa_id")
            }

            for msg in value.get("messages") or []:
                msg_id = str(msg.get("id") or "")
                if not msg_id:
                    continue
                event_key = f"msg:{msg_id}"
                existing = await session.scalar(select(WorkspaceProviderEvent).where(
                    WorkspaceProviderEvent.provider == "meta_whatsapp",
                    WorkspaceProviderEvent.event_key == event_key,
                ))
                if existing is not None:
                    continue
                ev = WorkspaceProviderEvent(
                    organization_id=org_id, provider="meta_whatsapp", event_key=event_key, payload=msg,
                )
                session.add(ev)
                await session.flush()
                await enqueue(
                    session,
                    org_id,
                    "whatsapp.inbound",
                    {
                        "event_id": ev.id,
                        "message": msg,
                        "profile_name": contacts_map.get(str(msg.get("from") or "")),
                    },
                    idempotency_key=f"wa:in:{msg_id}",
                    connection_id=conn.id,
                )
                received += 1

            for st in value.get("statuses") or []:
                st_id = str(st.get("id") or "")
                st_status = str(st.get("status") or "")
                if not st_id or not st_status:
                    continue
                event_key = f"status:{st_id}:{st_status}:{st.get('timestamp', '')}"
                existing = await session.scalar(select(WorkspaceProviderEvent).where(
                    WorkspaceProviderEvent.provider == "meta_whatsapp",
                    WorkspaceProviderEvent.event_key == event_key,
                ))
                if existing is not None:
                    continue
                ev = WorkspaceProviderEvent(
                    organization_id=org_id, provider="meta_whatsapp", event_key=event_key, payload=st,
                )
                session.add(ev)
                await session.flush()
                await enqueue(
                    session,
                    org_id,
                    "whatsapp.status",
                    {"event_id": ev.id, "status_event": st},
                    idempotency_key=f"wa:st:{event_key}",
                    connection_id=conn.id,
                )
                received += 1

    await session.commit()
    return {"received": received, "dropped": dropped}
