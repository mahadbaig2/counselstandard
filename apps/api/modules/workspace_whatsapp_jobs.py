"""Durable job handlers for tenant-scoped WhatsApp inbound, status, media, and outbound."""

import json
import secrets
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import or_, select
from sqlalchemy.orm import undefer

from apps.api.core.config import load_settings
from apps.api.core.secrets import decrypt_secret
from apps.api.db.models import Organization, utcnow
from apps.api.db.workspace_crm import (
    WorkspaceContact, WorkspaceConversation, WorkspaceEnquiry,
    WorkspaceJob, WorkspaceMessage, WorkspaceProviderConnection,
    WorkspaceProviderEvent, WorkspaceTemplate,
)
from apps.api.modules.providers import meta as meta_provider
from apps.api.routers.workspace_crm import normalize_phone

WEEKDAY_KEYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


def _within_business_hours(org: Organization, now: datetime) -> bool:
    hours = org.business_hours if isinstance(org.business_hours, dict) else {}
    if not hours:
        return True
    try:
        local = now.astimezone(ZoneInfo(org.timezone or "UTC"))
    except Exception:
        local = now.astimezone(timezone.utc)
    day_key = WEEKDAY_KEYS[local.weekday()]
    if day_key not in hours:
        return False
    slot = hours.get(day_key)
    if not isinstance(slot, dict):
        return False
    hhmm = local.strftime("%H:%M")
    return str(slot.get("open", "")) <= hhmm < str(slot.get("close", ""))


def _extract_body_and_media(msg: dict) -> tuple[str, dict | None]:
    msg_type = str(msg.get("type") or "text")
    if msg_type == "text":
        return str((msg.get("text") or {}).get("body") or ""), None
    media_obj = msg.get(msg_type)
    if isinstance(media_obj, dict) and media_obj.get("id"):
        caption = str(media_obj.get("caption") or f"[{msg_type} attachment]")
        return caption, {
            "id": str(media_obj["id"]),
            "type": msg_type,
            "mime_type": media_obj.get("mime_type"),
            "status": "pending",
        }
    return f"[{msg_type} message]", None


async def handle_whatsapp_inbound(session, job: WorkspaceJob) -> str:
    from apps.api.modules.workspace_jobs import enqueue

    payload = job.payload or {}
    org_id = job.organization_id
    msg = payload.get("message") or {}
    msg_id = str(msg.get("id") or "")
    wa_id = str(msg.get("from") or "").strip()
    if not msg_id or not wa_id:
        return "succeeded"

    existing_msg = await session.scalar(select(WorkspaceMessage).where(
        WorkspaceMessage.organization_id == org_id,
        WorkspaceMessage.provider_message_id == msg_id,
    ))
    if existing_msg is not None:
        return "succeeded"

    norm_digits = wa_id.lstrip("+")
    candidates = (await session.scalars(select(WorkspaceContact).where(
        WorkspaceContact.organization_id == org_id,
        WorkspaceContact.merged_into_id.is_(None),
        or_(
            WorkspaceContact.normalized_phone == norm_digits,
            WorkspaceContact.normalized_phone == f"+{norm_digits}",
        ),
    ).order_by(WorkspaceContact.created_at, WorkspaceContact.id))).all()

    body, media = _extract_body_and_media(msg)
    profile_name = str(payload.get("profile_name") or f"+{norm_digits}")
    if not candidates:
        contact = WorkspaceContact(
            organization_id=org_id,
            full_name=profile_name[:255],
            phone=f"+{norm_digits}",
            normalized_phone=f"+{norm_digits}",
            preferred_channel="whatsapp",
            consent_whatsapp=True,
            consent_updated_at=utcnow(),
        )
        session.add(contact)
        await session.flush()
        contact_match = "created"
    elif len(candidates) == 1:
        contact = candidates[0]
        contact_match = "matched"
    else:
        contact = candidates[0]
        contact_match = "ambiguous"

    conv = await session.scalar(select(WorkspaceConversation).where(
        WorkspaceConversation.organization_id == org_id,
        WorkspaceConversation.connection_id == job.connection_id,
        WorkspaceConversation.wa_id == norm_digits,
    ))
    is_new_conv = conv is None
    now = utcnow()
    if conv is None:
        enquiry = WorkspaceEnquiry(
            organization_id=org_id,
            contact_id=contact.id,
            original_request=body or "[WhatsApp message]",
            source_channel="whatsapp",
            next_action="Review WhatsApp enquiry" if contact_match != "ambiguous" else "Resolve ambiguous WhatsApp contact",
            request_key=f"wa-conv:{secrets.token_hex(16)}",
            request_hash=secrets.token_hex(32),
        )
        session.add(enquiry)
        await session.flush()
        conv = WorkspaceConversation(
            organization_id=org_id,
            connection_id=job.connection_id,
            contact_id=contact.id,
            enquiry_id=enquiry.id,
            wa_id=norm_digits,
            contact_match=contact_match,
            last_inbound_at=now,
            unread_count=1,
        )
        session.add(conv)
        await session.flush()
    else:
        conv.last_inbound_at = now
        conv.unread_count += 1
        conv.version += 1

    inbound_msg = WorkspaceMessage(
        organization_id=org_id,
        conversation_id=conv.id,
        direction="inbound",
        body=body,
        media=media,
        provider_message_id=msg_id,
        status="delivered",
        idempotency_key=f"wa:in:{msg_id}",
    )
    session.add(inbound_msg)
    await session.flush()

    if media and media.get("id"):
        await enqueue(
            session,
            org_id,
            "whatsapp.media_fetch",
            {"message_id": inbound_msg.id, "media_id": media["id"]},
            idempotency_key=f"wa:media:{msg_id}",
            connection_id=job.connection_id,
        )

    event_id = payload.get("event_id")
    if event_id:
        event_row = await session.get(WorkspaceProviderEvent, event_id)
        if event_row is not None:
            event_row.state = "processed"

    # AI-05: opt-in auto-acknowledgement within business hours on first inbound of a new conversation.
    org = await session.get(Organization, org_id)
    if (
        is_new_conv
        and org is not None
        and org.auto_ack_enabled
        and org.auto_ack_template_id
        and not conv.human_takeover
        and contact.opted_out_at is None
        and _within_business_hours(org, now)
    ):
        template = await session.scalar(select(WorkspaceTemplate).where(
            WorkspaceTemplate.organization_id == org_id,
            WorkspaceTemplate.id == org.auto_ack_template_id,
            WorkspaceTemplate.channel == "whatsapp",
            WorkspaceTemplate.approved_at.is_not(None),
        ))
        if template is not None:
            ack_key = f"wa:autoack:{conv.id}"
            ack_msg = WorkspaceMessage(
                organization_id=org_id,
                conversation_id=conv.id,
                direction="outbound",
                body=template.body,
                status="queued",
                template_name=template.meta_template_name or template.name,
                idempotency_key=ack_key,
            )
            session.add(ack_msg)
            await session.flush()
            await enqueue(
                session,
                org_id,
                "whatsapp.send",
                {"message_id": ack_msg.id},
                idempotency_key=ack_key,
                connection_id=job.connection_id,
            )

    return "succeeded"


async def handle_whatsapp_status(session, job: WorkspaceJob) -> str:
    payload = job.payload or {}
    st = payload.get("status_event") or {}
    provider_msg_id = str(st.get("id") or "")
    new_status = str(st.get("status") or "")
    if not provider_msg_id or new_status not in ("sent", "delivered", "read", "failed"):
        return "succeeded"
    msg = await session.scalar(select(WorkspaceMessage).where(
        WorkspaceMessage.organization_id == job.organization_id,
        WorkspaceMessage.provider_message_id == provider_msg_id,
    ))
    if msg is not None:
        msg.status = new_status
        if new_status == "failed":
            errors = st.get("errors") or []
            msg.error = str(errors[0].get("title") if errors and isinstance(errors[0], dict) else "Delivery failed")[:500]
    event_id = payload.get("event_id")
    if event_id:
        event_row = await session.get(WorkspaceProviderEvent, event_id)
        if event_row is not None:
            event_row.state = "processed"
    return "succeeded"


async def handle_whatsapp_send(session, job: WorkspaceJob) -> str:
    payload = job.payload or {}
    message_id = payload.get("message_id")
    msg = await session.scalar(select(WorkspaceMessage).where(
        WorkspaceMessage.organization_id == job.organization_id,
        WorkspaceMessage.id == message_id,
    ))
    if msg is None:
        return "succeeded"
    if msg.status not in ("queued",):
        return "succeeded"

    conv = await session.scalar(select(WorkspaceConversation).where(
        WorkspaceConversation.organization_id == job.organization_id,
        WorkspaceConversation.id == msg.conversation_id,
    ))
    conn = await session.scalar(
        select(WorkspaceProviderConnection)
        .where(
            WorkspaceProviderConnection.organization_id == job.organization_id,
            WorkspaceProviderConnection.id == job.connection_id,
        )
        .options(undefer(WorkspaceProviderConnection.encrypted_credentials))
    )
    if conv is None or conn is None or not conn.encrypted_credentials:
        msg.status = "failed"
        msg.error = "WhatsApp connection is unavailable."
        return "blocked"

    creds = json.loads(decrypt_secret(conn.encrypted_credentials))
    token = creds["access_token"]
    settings = load_settings()

    if msg.template_name:
        wa_payload = {
            "messaging_product": "whatsapp",
            "to": conv.wa_id,
            "type": "template",
            "template": {"name": msg.template_name, "language": {"code": payload.get("language") or "en"}},
        }
    else:
        wa_payload = {
            "messaging_product": "whatsapp",
            "to": conv.wa_id,
            "type": "text",
            "text": {"body": msg.body or ""},
        }

    try:
        result = await meta_provider.send_message(
            conn.external_account_id,
            token,
            wa_payload,
            msg.idempotency_key or msg.id,
            graph_version=settings.meta_graph_version,
        )
    except httpx.TimeoutException:
        msg.status = "unknown"
        msg.error = "Provider request timed out; reconcile status before sending again."
        job.last_error = msg.error
        return "unknown"
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code >= 500:
            msg.status = "unknown"
            msg.error = f"Provider returned {exc.response.status_code}; reconcile before sending again."
            job.last_error = msg.error
            return "unknown"
        msg.status = "failed"
        msg.error = f"Provider rejected message ({exc.response.status_code})."
        raise

    messages = result.get("messages") or []
    if messages and isinstance(messages[0], dict) and messages[0].get("id"):
        msg.provider_message_id = str(messages[0]["id"])
    msg.status = "sent"
    msg.error = None
    return "succeeded"


async def handle_whatsapp_media_fetch(session, job: WorkspaceJob) -> str:
    payload = job.payload or {}
    msg = await session.scalar(select(WorkspaceMessage).where(
        WorkspaceMessage.organization_id == job.organization_id,
        WorkspaceMessage.id == payload.get("message_id"),
    ))
    conn = await session.scalar(
        select(WorkspaceProviderConnection)
        .where(
            WorkspaceProviderConnection.organization_id == job.organization_id,
            WorkspaceProviderConnection.id == job.connection_id,
        )
        .options(undefer(WorkspaceProviderConnection.encrypted_credentials))
    )
    if msg is None or conn is None or not conn.encrypted_credentials:
        return "blocked"

    creds = json.loads(decrypt_secret(conn.encrypted_credentials))
    settings = load_settings()
    try:
        info = await meta_provider.fetch_media_url(
            str(payload.get("media_id")), creds["access_token"], graph_version=settings.meta_graph_version,
        )
        media = dict(msg.media or {})
        media["status"] = "available"
        media["sha256"] = info.get("sha256")
        media["file_size"] = info.get("file_size")
        msg.media = media
        return "succeeded"
    except httpx.HTTPStatusError as exc:
        media = dict(msg.media or {})
        media["status"] = "expired" if exc.response.status_code in (404, 410) else "error"
        msg.media = media
        raise
