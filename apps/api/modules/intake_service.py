"""Durable Asana-form intake and provider work for the synthetic pilot."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, select, case
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.core.config import Settings
from apps.api.db.models import (AgentApproval, AgentRun, Contact, Conversation,
    ConversationMessage, Enquiry, EnquiryDocument, ProviderEvent, ProviderJob, ProviderLink, User)
from apps.api.db.session import AsyncSessionLocal
from apps.api.modules import crm_service
from apps.api.modules.provider_clients import AsanaClient, ProviderError, SharePointClient

logger = logging.getLogger(__name__)
DEMO_PROJECT_GID = "1234567890000000"


class NeedsReview(Exception):
    """Input cannot be safely associated or the pilot has not been configured."""


def now() -> datetime:
    return datetime.now(timezone.utc)


def event_key(event: dict) -> str:
    return hashlib.sha256(json.dumps(event, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


async def capture_asana_events(session: AsyncSession, events: list[dict], project_gid: str) -> int:
    accepted = 0
    for event in events:
        if not isinstance(event, dict):
            continue
        resource = event.get("resource") or {}
        if not isinstance(resource, dict):
            continue
        if resource.get("resource_type") != "task" or event.get("action") not in {"added", "changed"}:
            continue
        gid = resource.get("gid")
        if not isinstance(gid, str) or not gid.isdigit():
            continue
        key = event_key(event)
        try:
            async with session.begin_nested():
                session.add(ProviderEvent(
                    provider="asana", event_key=key, resource_id=gid,
                    project_id=project_gid,
                    payload={"resource": {"gid": gid, "resource_type": "task"},
                             "action": event["action"], "created_at": event.get("created_at")},
                ))
                await session.flush()
            accepted += 1
        except IntegrityError:
            pass
    await session.commit()
    return accepted


async def capture_whatsapp_messages(session: AsyncSession, payload: dict, settings: Settings) -> int:
    """Keep a verified, bounded copy of pilot inbound messages for the worker."""
    accepted = 0
    for entry in payload.get("entry", []):
        if not isinstance(entry, dict):
            continue
        changes = entry.get("changes")
        if not isinstance(changes, list) or len(changes) > 50:
            continue
        for change in changes:
            if not isinstance(change, dict) or change.get("field") != "messages":
                continue
            value = change.get("value")
            if not isinstance(value, dict) or not isinstance(value.get("metadata"), dict):
                continue
            if str(value["metadata"].get("phone_number_id")) != settings.whatsapp_pilot_phone_number_id:
                continue
            contacts = value.get("contacts") or []
            messages = value.get("messages") or []
            statuses = value.get("statuses") or []
            if not isinstance(contacts, list) or not isinstance(messages, list) or len(messages) > 50:
                continue
            if not isinstance(statuses, list) or len(statuses) > 50:
                continue
            for status in statuses if settings.agent_control_enabled else []:
                if not isinstance(status, dict):
                    continue
                message_id = status.get("id")
                state = status.get("status")
                if (not isinstance(message_id, str) or not message_id.startswith("wamid.") or
                        len(message_id) > 150 or state not in {"sent", "delivered", "read", "failed"}):
                    continue
                key = event_key({"id": message_id, "status": state, "timestamp": status.get("timestamp")})
                try:
                    async with session.begin_nested():
                        session.add(ProviderEvent(
                            provider="whatsapp_status", event_key=key,
                            resource_id=message_id, project_id=settings.whatsapp_pilot_phone_number_id,
                            payload={"status": state, "timestamp": status.get("timestamp")},
                        ))
                        await session.flush()
                    accepted += 1
                except IntegrityError:
                    pass
            for message in messages:
                if not isinstance(message, dict) or message.get("type") not in {"text", "image", "document"}:
                    continue
                sender = message.get("from")
                message_id = message.get("id")
                kind = message["type"]
                content = message.get(kind)
                body = content.get("body") if kind == "text" and isinstance(content, dict) else None
                media_id = content.get("id") if kind != "text" and isinstance(content, dict) else None
                mime_type = content.get("mime_type") if kind != "text" and isinstance(content, dict) else None
                if kind != "text":
                    body = content.get("caption") or "Attachment received"
                if (not settings.whatsapp_recipient_allowed(sender) or
                        not isinstance(message_id, str) or not message_id.startswith("wamid.") or
                        len(message_id) > 150 or not isinstance(body, str) or
                        not body.strip() or len(body) > 5000):
                    continue
                if kind != "text" and (not isinstance(media_id, str) or not media_id.isdigit() or
                                       mime_type not in {"image/jpeg", "image/png", "image/bmp", "application/pdf"}):
                    continue
                profile_name = None
                for contact in contacts:
                    if (isinstance(contact, dict) and contact.get("wa_id") == sender and
                            isinstance(contact.get("profile"), dict)):
                        name = contact["profile"].get("name")
                        if isinstance(name, str) and 0 < len(name.strip()) <= 255:
                            profile_name = name.strip()
                            break
                try:
                    async with session.begin_nested():
                        session.add(ProviderEvent(
                            provider="whatsapp", event_key=message_id, resource_id=message_id,
                            project_id=settings.whatsapp_pilot_phone_number_id,
                            payload={"from": sender, "body": body.strip(), "type": kind,
                                     "media_id": media_id, "mime_type": mime_type,
                                     "caption": content.get("caption") if kind != "text" else None,
                                     "filename": content.get("filename") if kind != "text" else None,
                                     "profile_name": profile_name, "timestamp": message.get("timestamp"),
                                     "referral": {key: str((message.get("referral") or {}).get(key, ""))[:255]
                                         for key in ("source_id", "source_type", "ctwa_clid")} if isinstance(message.get("referral"), dict) else {}},
                        ))
                        await session.flush()
                    accepted += 1
                except IntegrityError:
                    pass
    await session.commit()
    return accepted


async def record_whatsapp_conversation(session: AsyncSession, event: ProviderEvent,
                                       settings: Settings, enquiry: Enquiry) -> None:
    if not settings.agent_control_enabled:
        return
    conversation = (await session.execute(select(Conversation).where(
        Conversation.phone_number_id == event.project_id,
        Conversation.wa_id == event.payload["from"], Conversation.archived_at.is_(None)).with_for_update())).scalars().first()
    if not conversation:
        conversation = Conversation(contact_id=enquiry.contact_id, enquiry_id=enquiry.id,
            phone_number_id=event.project_id, wa_id=event.payload["from"],
            assigned_user_id=enquiry.owner_id, is_test=enquiry.is_test)
        session.add(conversation)
        await session.flush()
    if conversation.enquiry_id != enquiry.id:
        raise NeedsReview("WhatsApp conversation is linked to a different enquiry")
    existing_message = (await session.execute(select(ConversationMessage).where(
        ConversationMessage.provider_message_id == event.resource_id))).scalars().first()
    if existing_message:
        return
    session.add(ConversationMessage(conversation_id=conversation.id,
        provider_message_id=event.resource_id, direction="inbound",
        kind=event.payload["type"], body=event.payload["body"], state="received"))
    conversation.updated_at = now()
    from apps.api.modules.refusal_inspection import campaign_fields, start_batch, resolve_campaign, active_campaign, changed_topic
    prior = await session.scalar(select(ConversationMessage.id).where(
        ConversationMessage.conversation_id == conversation.id,
        ConversationMessage.provider_message_id != event.resource_id).limit(1))
    data = conversation.intake_data or {}
    # Campaign attribution is accepted only at the start of a new conversation.
    # A new ad click must never replace an existing enquiry's context.
    fields = {}
    if not prior:
        fields = await resolve_campaign(settings, event.payload)
        fields = fields or campaign_fields(settings, event.payload, {})
    if fields:
        conversation.intake_data = {**data, **fields, "_campaign_verified": 1, "_campaign_active": True,
            "_campaign_entry_event": event.id, "_campaign_expires_at": (now() + timedelta(hours=24)).isoformat()}
    elif changed_topic(event.payload) or event.payload.get("referral"):
        conversation.intake_data = {**data, "_campaign_active": False}
    if not active_campaign(settings, conversation.intake_data or {}):
        conversation.intake_data = {k: v for k, v in (conversation.intake_data or {}).items()
            if k not in {"campaign", "ad_source_id", "ad_campaign_id"}}
    if active_campaign(settings, conversation.intake_data or {}) and event.payload["type"] in {"image", "document"} and conversation.status == "open":
        await start_batch(session, conversation, enquiry, event, settings)
    if event.payload["type"] == "text" and settings.agent_routing_enabled and conversation.status == "open":
        _job(session, f"agent-inbound:{event.id}", "agent", "process_inbound",
             enquiry.id, {"event_id": event.id, "conversation_id": conversation.id})
    elif event.payload["type"] in {"image", "document"} and (settings.cpu_ocr_enabled or settings.baidu_ocr_enabled):
        _job(session, f"ocr-media:{event.id}", "ocr", "extract_media",
             enquiry.id, {"event_id": event.id, "conversation_id": conversation.id})


async def import_whatsapp_message(session: AsyncSession, event: ProviderEvent,
                                  settings: Settings) -> str:
    """Create a synthetic CRM enquiry for one new, unambiguous pilot conversation."""
    if (event.project_id != settings.whatsapp_pilot_phone_number_id or
            not settings.whatsapp_recipient_allowed(event.payload.get("from")) or
            event.payload.get("type") not in {"text", "image", "document"}):
        raise NeedsReview("WhatsApp event is outside the approved pilot")
    existing_link = (await session.execute(select(ProviderLink).where(
        ProviderLink.provider == "whatsapp", ProviderLink.resource_type == "message",
        ProviderLink.external_id == event.resource_id))).scalars().first()
    if existing_link:
        return existing_link.enquiry_id
    recorded_enquiry = await session.scalar(select(Conversation.enquiry_id).join(
        ConversationMessage, ConversationMessage.conversation_id == Conversation.id).where(
        ConversationMessage.provider_message_id == event.resource_id))
    if recorded_enquiry:
        return recorded_enquiry
    owner = await session.get(User, settings.asana_intake_owner_id) if settings.asana_intake_owner_id else None
    if not owner or not owner.is_active or not settings.intake_first_contact_minutes:
        raise NeedsReview("Approved WhatsApp intake owner or contact target is unavailable")
    sender = event.payload["from"]
    # Website intake already bound this sender to its canonical enquiry.
    # Preserve that explicit association when the visitor replies, rather than
    # creating another lead or treating the website contact as an ambiguity.
    bound = await session.scalar(select(Conversation).where(
        Conversation.phone_number_id == event.project_id, Conversation.wa_id == sender, Conversation.archived_at.is_(None)))
    if bound and bound.enquiry_id:
        linked = await session.get(Enquiry, bound.enquiry_id)
        if (linked and linked.source_channel == "website" and linked.stage != "closed"
                and settings.whatsapp_record_allowed(linked.is_test)):
            await record_whatsapp_conversation(session, event, settings, linked)
            # ProviderLink is one canonical resource per enquiry/provider/type.
            # Individual message IDs are uniquely recorded in ConversationMessage.
            first_message_link = await session.scalar(select(ProviderLink.id).where(
                ProviderLink.enquiry_id == linked.id, ProviderLink.provider == "whatsapp",
                ProviderLink.resource_type == "message"))
            if not first_message_link:
                session.add(ProviderLink(
                    enquiry_id=linked.id, provider="whatsapp", resource_type="message",
                    external_id=event.resource_id, snapshot={"from": sender, "type": event.payload["type"]},
                    sync_state="synced", last_synced_at=now()))
            await session.commit()
            return linked.id
    digest = hashlib.sha256(event.resource_id.encode()).hexdigest()[:16].upper()
    is_test = sender in settings.whatsapp_pilot_recipients
    display_id = f"{'TEST-ENQ' if is_test else 'ENQ'}-WA-{digest}"
    recovered = (await session.execute(select(Enquiry).where(
        Enquiry.display_id == display_id))).scalars().first()
    if recovered and recovered.archived_at:
        raise NeedsReview("Event belongs to an archived enquiry")
    if recovered:
        if recovered.source_channel != "whatsapp":
            raise NeedsReview("WhatsApp recovery found an unrelated CRM enquiry")
        session.add(ProviderLink(
            enquiry_id=recovered.id, provider="whatsapp", resource_type="message",
            external_id=event.resource_id, snapshot={"from": sender, "type": event.payload["type"]},
            sync_state="synced", last_synced_at=now(),
        ))
        await record_whatsapp_conversation(session, event, settings, recovered)
        await session.commit()
        return recovered.id
    # Existing phone strings may use spaces or a leading plus. Ambiguous matches
    # require staff review; they must not silently merge two clients.
    matches = (await session.execute(select(Contact).where(Contact.primary_phone.is_not(None)))).scalars().all()
    matching = [contact for contact in matches if re.sub(r"\D", "", contact.primary_phone or "") == sender]
    if len(matching) > 1:
        raise NeedsReview("WhatsApp sender matches multiple CRM contacts")
    if matching:
        open_enquiries = (await session.execute(select(Enquiry.id).where(
            Enquiry.contact_id == matching[0].id, Enquiry.stage != "closed", Enquiry.archived_at.is_(None)))).scalars().all()
        if open_enquiries:
            if settings.agent_control_enabled and len(open_enquiries) == 1:
                enquiry = await session.get(Enquiry, open_enquiries[0])
                if enquiry and settings.whatsapp_record_allowed(enquiry.is_test) and enquiry.source_channel == "whatsapp":
                    await record_whatsapp_conversation(session, event, settings, enquiry)
                    await session.commit()
                    return enquiry.id
            raise NeedsReview("WhatsApp sender already has an open enquiry; link requires review")
    name = (matching[0].full_name if matching else
            event.payload.get("profile_name") or f"WhatsApp +{sender}")
    phone = matching[0].primary_phone if matching else f"+{sender}"
    response = await crm_service.create_enquiry(
        session, contact_name=name, contact_phone=phone,
        original_request=event.payload["body"], actor_id="meta:whatsapp",
        actor_name="WhatsApp inbound webhook", client_surface="meta_webhook",
        owner_id=owner.id, source_channel="whatsapp", is_test=is_test,
        next_action="Review WhatsApp enquiry and contact sender",
        next_action_due=event.created_at + timedelta(minutes=settings.intake_first_contact_minutes),
        display_id_override=display_id,
        idempotency_key=f"whatsapp-message:{event.resource_id}",
    )
    session.add(ProviderLink(
        enquiry_id=response["id"], provider="whatsapp", resource_type="message",
        external_id=event.resource_id, snapshot={"from": sender, "type": event.payload["type"]},
        sync_state="synced", last_synced_at=now(),
    ))
    if settings.agent_control_enabled:
        enquiry = await session.get(Enquiry, response["id"])
        await record_whatsapp_conversation(session, event, settings, enquiry)
    await session.commit()
    return response["id"]


async def reconcile_asana_project(settings: Settings) -> int:
    """Recover missed webhooks by scanning only tasks created after pilot cutover."""
    if not all((settings.composio_api_key, settings.composio_asana_account_id,
                settings.asana_intake_project_gid, settings.asana_intake_start_at)):
        raise NeedsReview("Asana reconciliation needs Composio, project and cutover configuration")
    try:
        cutoff = datetime.fromisoformat(settings.asana_intake_start_at.replace("Z", "+00:00"))
        if cutoff.tzinfo is None:
            raise ValueError("timezone missing")
    except ValueError as exc:
        raise NeedsReview("Asana reconciliation cutover must include a timezone") from exc
    tasks = await AsanaClient(settings.composio_api_key, settings.composio_asana_account_id).list_project_tasks(settings.asana_intake_project_gid)
    events = []
    for task in tasks:
        try:
            created = datetime.fromisoformat(task["created_at"].replace("Z", "+00:00"))
            gid = task["gid"]
            if created < cutoff or not isinstance(gid, str) or not gid.isdigit():
                continue
            changed = task.get("modified_at") or task["created_at"]
            events.append({"resource": {"gid": gid, "resource_type": "task"},
                           "action": "changed", "created_at": changed, "source": "reconciliation"})
        except (TypeError, KeyError, ValueError):
            continue
    async with AsyncSessionLocal() as session:
        return await capture_asana_events(session, events, settings.asana_intake_project_gid)


async def reconcile_asana_work(settings: Settings) -> int:
    """Refresh linked work, including tasks removed from the approved project."""
    if not settings.asana_work_enabled or settings.asana_intake_project_gid != DEMO_PROJECT_GID:
        return 0
    if not settings.composio_api_key or not settings.composio_asana_account_id:
        raise NeedsReview("Asana work connection is not configured")
    async with AsyncSessionLocal() as session:
        gids = (await session.execute(select(ProviderLink.external_id).where(
            ProviderLink.provider == "asana", ProviderLink.resource_type == "work_task"))).scalars().all()
    asana = AsanaClient(settings.composio_api_key, settings.composio_asana_account_id)
    refreshed = 0
    for gid in gids:
        try:
            task = await asana.get_task(gid)
            async with AsyncSessionLocal() as session:
                await import_asana_task(session, task, settings)
            refreshed += 1
        except ProviderError as exc:
            if exc.retryable:
                raise
            async with AsyncSessionLocal() as session:
                link = (await session.execute(select(ProviderLink).where(
                    ProviderLink.provider == "asana", ProviderLink.resource_type == "work_task",
                    ProviderLink.external_id == gid))).scalars().first()
                if link:
                    link.sync_state = "review"
                    link.last_error = str(exc)[:500]
                    await session.commit()
        except NeedsReview as exc:
            async with AsyncSessionLocal() as session:
                link = (await session.execute(select(ProviderLink).where(
                    ProviderLink.provider == "asana", ProviderLink.resource_type == "work_task",
                    ProviderLink.external_id == gid))).scalars().first()
                if link:
                    link.sync_state = "review"
                    link.last_error = str(exc)[:500]
                    await session.commit()
    return refreshed


def _field_value(task: dict, source: str) -> str | None:
    if source == "$task.name":
        return task.get("name")
    if source == "$task.notes":
        return task.get("notes")
    if source.startswith("$notes:"):
        label = source[len("$notes:"):]
        notes = task.get("notes") or ""
        match = re.search(rf"(?m)^{re.escape(label)}:\s*$", notes)
        if not match:
            return None
        remaining = notes[match.end():]
        next_label = re.search(r"(?m)^[^\n]{2,150}:\s*$", remaining)
        footer = remaining.find("This task was submitted through")
        ends = [position for position in (next_label.start() if next_label else -1, footer) if position >= 0]
        return remaining[:min(ends) if ends else None].strip() or None
    for field in task.get("custom_fields") or []:
        if field.get("gid") == source:
            value = field.get("text_value") or field.get("display_value")
            if value is None and field.get("enum_value"):
                value = field["enum_value"].get("name")
            return str(value).strip() if value is not None else None
    return None


def project_form_values(task: dict, settings: Settings) -> dict:
    if not settings.asana_intake_project_gid or not settings.asana_intake_start_at or not settings.asana_form_field_map:
        raise NeedsReview("Asana project, cutover timestamp and form field map are required")
    if settings.asana_form_origin_signature:
        notes = task.get("notes") or ""
        if (not task.get("name", "").startswith("TEST-") or
                task.get("created_by", "missing") is not None or
                "This task was submitted through TEST - Lead intake v1" not in notes or
                settings.asana_form_origin_signature not in notes):
            raise NeedsReview("Task is not a verified synthetic intake-form submission")
    else:
        if not settings.asana_form_origin_field_gid or not settings.asana_form_origin_value:
            raise NeedsReview("Verified Asana form-origin field and value are required")
        if _field_value(task, settings.asana_form_origin_field_gid) != settings.asana_form_origin_value:
            raise NeedsReview("Task is not marked as a verified intake-form submission")
    projects = {m.get("project", {}).get("gid") for m in task.get("memberships") or []}
    if settings.asana_intake_project_gid not in projects:
        raise NeedsReview("Task is not in the approved intake project")
    if settings.asana_form_section_gid:
        sections = {m.get("section", {}).get("gid") for m in task.get("memberships") or []}
        if settings.asana_form_section_gid not in sections:
            raise NeedsReview("Task is not in the approved form intake section")
    try:
        cutoff = datetime.fromisoformat(settings.asana_intake_start_at.replace("Z", "+00:00"))
        created = datetime.fromisoformat(task["created_at"].replace("Z", "+00:00"))
        mapping = json.loads(settings.asana_form_field_map)
    except (ValueError, TypeError, KeyError) as exc:
        raise NeedsReview("Invalid Asana form mapping or cutover timestamp") from exc
    if cutoff.tzinfo is None or created.tzinfo is None:
        raise NeedsReview("Asana intake timestamps must include a timezone")
    if created < cutoff:
        raise NeedsReview("Task predates the approved pilot cutover")
    if not isinstance(mapping, dict) or not all(isinstance(v, str) for v in mapping.values()):
        raise NeedsReview("Asana form field map must be a JSON object of field IDs")
    values = {key: _field_value(task, source) for key, source in mapping.items()}
    if settings.asana_form_origin_signature:
        method = (values.get("safe_contact_method") or "").strip().casefold()
        contact = (values.get("contact_value") or "").strip()
        if method == "phone" and contact.upper() != "NONE":
            values["contact_phone"] = contact
        elif method == "email" and contact.upper() != "NONE":
            values["contact_email"] = contact.casefold()
        else:
            raise NeedsReview("Form contact method or value needs review")
        if values.get("contact_permission") != "Enquiry response permitted":
            raise NeedsReview("Form does not record permission for an enquiry response")
    if not values.get("contact_name") or not values.get("original_request"):
        raise NeedsReview("Form is missing contact name or original request")
    if not values.get("contact_phone") and not values.get("contact_email"):
        raise NeedsReview("Form is missing contact details")
    return values


async def _check_contact_match(session: AsyncSession, values: dict) -> None:
    phone = values.get("contact_phone")
    email = values.get("contact_email")
    conditions = []
    if phone:
        conditions.append(Contact.primary_phone == phone)
    if email:
        conditions.append(Contact.primary_email == email)
    if not conditions:
        raise NeedsReview("Form has no contact detail")
    found = (await session.execute(select(Contact).where(or_(*conditions)))).scalars().all()
    if len({c.id for c in found}) > 1:
        raise NeedsReview("Phone and email match different contacts")
    if found:
        contact = found[0]
        if contact.full_name.strip().casefold() != values["contact_name"].strip().casefold():
            raise NeedsReview("Contact detail belongs to a different name")
        if phone and contact.primary_phone and contact.primary_phone != phone:
            raise NeedsReview("Contact phone conflicts with the form")
        if email and contact.primary_email and contact.primary_email.casefold() != email.casefold():
            raise NeedsReview("Contact email conflicts with the form")


def _job(session: AsyncSession, key: str, provider: str, operation: str, enquiry_id: str, payload: dict) -> None:
    session.add(ProviderJob(job_key=key, provider=provider, operation=operation,
                            enquiry_id=enquiry_id, payload=payload))


def _work_assignee(settings: Settings, owner_id: str) -> str:
    try:
        mapping = json.loads(settings.asana_work_assignee_map)
    except (TypeError, ValueError) as exc:
        raise NeedsReview("Asana staff mapping is invalid") from exc
    if not isinstance(mapping, dict):
        raise NeedsReview("Asana staff mapping must be an object")
    gid = mapping.get(owner_id)
    if not isinstance(gid, str) or not gid.isdigit():
        raise NeedsReview("Enquiry owner has no approved Asana staff mapping")
    return gid


async def request_asana_work(session: AsyncSession, enquiry_id: str, settings: Settings,
                             actor_id: str, actor_name: str, client_surface: str,
                             correlation_id: str, expected_version: int) -> dict:
    """Queue one immutable, auditable work request for a synthetic enquiry."""
    if (not settings.provider_sync_enabled or not settings.asana_work_enabled or
            settings.asana_intake_project_gid != DEMO_PROJECT_GID or
            not settings.composio_api_key or not settings.composio_asana_account_id):
        raise NeedsReview("Asana work is not enabled for the approved test project")
    enquiry = await crm_service.get_enquiry_by_id(session, enquiry_id)
    if not (enquiry.is_test or (settings.whatsapp_public_intake_enabled and enquiry.source_channel in {"whatsapp", "website"})) or enquiry.stage == "closed":
        raise NeedsReview("Only open authorised enquiries can create Asana work")
    existing = (await session.execute(select(ProviderJob).where(
        ProviderJob.job_key == f"asana-work:{enquiry.id}"))).scalars().first()
    if existing:
        return {"id": existing.id, "state": existing.state, "existing": True}
    if enquiry.version != expected_version:
        raise crm_service.StaleUpdateError("Enquiry changed. Refresh it before sending Asana work.")
    if not enquiry.owner_id or not enquiry.owner or not enquiry.owner.is_active:
        raise NeedsReview("Assign an active enquiry owner first")
    assignee = _work_assignee(settings, enquiry.owner_id)
    due = enquiry.next_action_due
    if not enquiry.next_action or not enquiry.next_action.strip() or not due:
        raise NeedsReview("Record a next action and due date before sending work to Asana")
    if due.tzinfo is None:
        due = due.replace(tzinfo=timezone.utc)  # SQLite test storage drops timezone metadata.
    job = ProviderJob(job_key=f"asana-work:{enquiry.id}", provider="asana",
                      operation="create_work_task", enquiry_id=enquiry.id, payload={
                          "project_gid": DEMO_PROJECT_GID, "assignee_gid": assignee,
                          "owner_id": enquiry.owner_id, "next_action": enquiry.next_action.strip(),
                          # Asana persists due_at to whole seconds.
                          "due_at": (due.astimezone(timezone.utc).replace(microsecond=0)
                                     .isoformat().replace("+00:00", "Z")),
                          "display_id": enquiry.display_id,
                      })
    session.add(job)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        existing = (await session.execute(select(ProviderJob).where(
            ProviderJob.job_key == f"asana-work:{enquiry.id}"))).scalars().first()
        if existing:
            return {"id": existing.id, "state": existing.state, "existing": True}
        raise
    await crm_service.record_audit_event(session, actor_id, actor_name, client_surface,
                                         "request_asana_work", "enquiry", enquiry.id, None,
                                         {"job_id": job.id, "project_gid": DEMO_PROJECT_GID,
                                          "owner_id": enquiry.owner_id, "due_at": job.payload["due_at"]},
                                         correlation_id)
    await session.commit()
    return {"id": job.id, "state": job.state, "existing": False}


async def enqueue_automatic_asana_work(settings: Settings) -> int:
    """Queue eligible CRM work without a UI or AI request; delivery stays in the outbox."""
    if not settings.asana_work_auto_enabled:
        return 0
    if (not settings.provider_sync_enabled or not settings.asana_work_enabled or
            settings.asana_intake_project_gid != DEMO_PROJECT_GID or
            not settings.composio_api_key or not settings.composio_asana_account_id):
        raise NeedsReview("Automatic Asana work requires the approved test connection")
    try:
        mapping = json.loads(settings.asana_work_assignee_map)
    except (TypeError, ValueError) as exc:
        raise NeedsReview("Asana staff mapping is invalid") from exc
    if not isinstance(mapping, dict):
        raise NeedsReview("Asana staff mapping must be an object")
    mapped_owners = [owner for owner, gid in mapping.items()
                     if isinstance(owner, str) and isinstance(gid, str) and gid.isdigit()]
    if not mapped_owners:
        return 0
    # This is a CRM-originated work task. An Asana-form enquiry already has its
    # source task and must not create a second task as a side effect of import.
    async with AsyncSessionLocal() as session:
        candidates = (await session.execute(select(Enquiry.id).join(User, Enquiry.owner_id == User.id).where(
            or_(Enquiry.is_test.is_(True), and_(settings.whatsapp_public_intake_enabled, Enquiry.source_channel.in_(["whatsapp", "website"]))), Enquiry.stage != "closed", Enquiry.archived_at.is_(None),
            Enquiry.owner_id.in_(mapped_owners),
            Enquiry.source_channel != "asana_form", User.is_active.is_(True),
            Enquiry.next_action.is_not(None), Enquiry.next_action != "",
            Enquiry.next_action_due.is_not(None),
            ~select(ProviderJob.id).where(
                ProviderJob.enquiry_id == Enquiry.id,
                ProviderJob.provider == "asana",
                ProviderJob.operation == "create_work_task").exists(),
            ~select(ProviderLink.id).where(
                ProviderLink.enquiry_id == Enquiry.id,
                ProviderLink.provider == "asana",
                ProviderLink.resource_type == "work_task").exists(),
        ).order_by(Enquiry.created_at, Enquiry.id).limit(100))).scalars().all()
    queued = 0
    for enquiry_id in candidates:
        async with AsyncSessionLocal() as session:
            enquiry = await crm_service.get_enquiry_by_id(session, enquiry_id)
            try:
                if enquiry.source_channel == "asana_form":
                    continue
                _work_assignee(settings, enquiry.owner_id)
                result = await request_asana_work(
                    session, enquiry.id, settings, "system:asana-work",
                    "Automatic Asana work", "automation", str(uuid.uuid4()), enquiry.version)
                queued += not result["existing"]
            except (NeedsReview, crm_service.StaleUpdateError):
                # A missing mapping or concurrent edit is safe to revisit on the next scan.
                await session.rollback()
    return queued


async def get_asana_work_status(session: AsyncSession, enquiry_id: str) -> dict:
    enquiry = await crm_service.get_enquiry_by_id(session, enquiry_id)
    job = (await session.execute(select(ProviderJob).where(
        ProviderJob.job_key == f"asana-work:{enquiry.id}"))).scalars().first()
    link = (await session.execute(select(ProviderLink).where(
        ProviderLink.enquiry_id == enquiry.id, ProviderLink.provider == "asana",
        ProviderLink.resource_type == "work_task",
    ))).scalars().first()
    return {"enquiry_id": enquiry.id,
            "request": ({"id": job.id, "state": job.state, "attempts": job.attempts,
                         "last_error": job.last_error} if job else None),
            "task": ({"gid": link.external_id, "url": link.web_url,
                      "sync_state": link.sync_state, "completed": bool((link.snapshot or {}).get("completed")),
                      "last_error": link.last_error} if link else None)}


async def retry_asana_work(session: AsyncSession, enquiry_id: str,
                           actor_id: str, actor_name: str, client_surface: str,
                           correlation_id: str) -> dict:
    enquiry = await crm_service.get_enquiry_by_id(session, enquiry_id)
    job = (await session.execute(select(ProviderJob).where(
        ProviderJob.job_key == f"asana-work:{enquiry.id}"))).scalars().first()
    if not job or job.state not in {"review", "blocked", "failed"}:
        raise NeedsReview("No failed Asana work request is available to retry")
    link = (await session.execute(select(ProviderLink.id).where(
        ProviderLink.enquiry_id == enquiry.id, ProviderLink.provider == "asana",
        ProviderLink.resource_type == "work_task"))).scalar_one_or_none()
    if link:
        raise NeedsReview("Asana work task is already linked")
    before = {"state": job.state, "attempts": job.attempts, "last_error": job.last_error}
    job.state = "pending"
    job.next_attempt_at = None
    job.last_error = None
    await crm_service.record_audit_event(session, actor_id, actor_name, client_surface,
                                         "retry_asana_work", "enquiry", enquiry.id, before,
                                         {"job_id": job.id, "state": "pending"}, correlation_id)
    await session.commit()
    return {"id": job.id, "state": job.state}


def _work_marker(job: ProviderJob) -> str:
    return f"Counsel Standard work request: {job.id}"


def _verify_work_task(task: dict, project_gid: str, marker: str, assignee: str) -> None:
    projects = {m.get("project", {}).get("gid") for m in task.get("memberships") or []}
    if projects != {project_gid} or marker not in (task.get("notes") or ""):
        raise NeedsReview("Asana work task has an unexpected project or reference")
    if (task.get("assignee") or {}).get("gid") != assignee:
        raise NeedsReview("Asana work task has an unexpected assignee")


async def _attachment_job(session: AsyncSession, gid: str, enquiry_id: str, task: dict, settings: Settings) -> None:
    if not settings.sharepoint_sync_enabled:
        return
    revision = str(task.get("modified_at") or task.get("created_at") or "unknown")
    key = f"asana-attachments:{gid}:{hashlib.sha256(revision.encode()).hexdigest()[:20]}"
    exists = (await session.execute(select(ProviderJob.id).where(ProviderJob.job_key == key))).scalar_one_or_none()
    if not exists:
        _job(session, key, "asana", "sync_attachments", enquiry_id, {"task_gid": gid})


async def _link_qualification_review(session: AsyncSession, task: dict, settings: Settings) -> str:
    """Link a separate review submission without changing the canonical lead's stage."""
    notes = task.get("notes") or ""
    projects = {m.get("project", {}).get("gid") for m in task.get("memberships") or []}
    if (not settings.asana_qualification_form_signature or
            settings.asana_qualification_form_signature not in notes or
            "This task was submitted through TEST - Lead qualification v1" not in notes or
            not task.get("name", "").startswith("TEST-") or
            task.get("created_by", "missing") is not None or
            settings.asana_intake_project_gid not in projects):
        raise NeedsReview("Task is not a verified synthetic qualification-form submission")
    try:
        cutoff = datetime.fromisoformat(settings.asana_intake_start_at.replace("Z", "+00:00"))
        created = datetime.fromisoformat(task["created_at"].replace("Z", "+00:00"))
    except (AttributeError, KeyError, ValueError) as exc:
        raise NeedsReview("Qualification review has no valid cutover timestamp") from exc
    if not cutoff.tzinfo or not created.tzinfo or created < cutoff:
        raise NeedsReview("Qualification review predates the pilot cutover")
    canonical_url = _field_value(task, "$notes:Canonical lead task URL") or ""
    match = re.fullmatch(
        rf"https://app\.asana\.com/1/\d+/project/{re.escape(settings.asana_intake_project_gid)}/task/(\d+)",
        canonical_url,
    )
    if not match:
        raise NeedsReview("Qualification review lacks a canonical test-project task URL")
    canonical = (await session.execute(select(ProviderLink).where(
        ProviderLink.provider == "asana", ProviderLink.resource_type == "task",
        ProviderLink.external_id == match.group(1),
    ))).scalars().first()
    if not canonical:
        raise NeedsReview("Canonical lead must be linked to Counsel Standard before qualification review")
    existing = (await session.execute(select(ProviderLink).where(
        ProviderLink.provider == "asana", ProviderLink.resource_type == "qualification_review",
        ProviderLink.enquiry_id == canonical.enquiry_id,
    ))).scalars().first()
    if existing and existing.external_id != task["gid"]:
        raise NeedsReview("Another qualification review is already linked to this lead")
    if not existing:
        existing = ProviderLink(
            enquiry_id=canonical.enquiry_id, provider="asana", resource_type="qualification_review",
            external_id=task["gid"],
        )
        session.add(existing)
    existing.web_url = task.get("permalink_url")
    existing.snapshot = {**(existing.snapshot or {}),
                         "canonical_task_gid": match.group(1), "submitted_at": task["created_at"],
                         "decision_requires_staff_review": True}
    existing.sync_state = "review"
    existing.last_synced_at = now()
    if not existing.snapshot.get("crm_reference_written"):
        job_key = f"asana-reference:{task['gid']}"
        queued = (await session.execute(select(ProviderJob.id).where(
            ProviderJob.job_key == job_key))).scalar_one_or_none()
        if not queued:
            _job(session, job_key, "asana", "append_crm_reference", canonical.enquiry_id,
                 {"task_gid": task["gid"], "resource_type": "qualification_review"})
    await session.commit()
    return canonical.enquiry_id


async def import_asana_task(session: AsyncSession, task: dict, settings: Settings) -> str:
    gid = task["gid"]
    archived_link = await session.scalar(select(ProviderLink.id).join(
        Enquiry, Enquiry.id == ProviderLink.enquiry_id).where(
        ProviderLink.provider == "asana", ProviderLink.external_id == gid,
        Enquiry.archived_at.is_not(None)).limit(1))
    if archived_link:
        raise NeedsReview("Asana event belongs to an archived test enquiry")
    work_link = (await session.execute(select(ProviderLink).where(
        ProviderLink.provider == "asana", ProviderLink.resource_type == "work_task",
        ProviderLink.external_id == gid,
    ))).scalars().first()
    if work_link:
        projects = {m.get("project", {}).get("gid") for m in task.get("memberships") or []}
        previous = work_link.snapshot or {}
        if (projects != {DEMO_PROJECT_GID} or
                f"Counsel Standard work request: {previous.get('work_request_id')}" not in (task.get("notes") or "")):
            raise NeedsReview("Linked work task left the approved project or lost its CRM reference")
        work_link.snapshot = {**previous, "completed": bool(task.get("completed")),
                              "due_at": task.get("due_at"),
                              "assignee_gid": (task.get("assignee") or {}).get("gid"),
                              "last_seen_at": now().isoformat()}
        def normalized_date(value):
            try:
                # Older work requests include CRM microseconds that Asana cannot
                # retain. Compare at the provider's actual precision.
                return (datetime.fromisoformat(value.replace("Z", "+00:00"))
                        .replace(microsecond=0)) if value else None
            except (AttributeError, ValueError):
                return value
        work_link.sync_state = "review" if (
            normalized_date(work_link.snapshot["due_at"]) != normalized_date(previous.get("requested_due_at")) or
            work_link.snapshot["assignee_gid"] != previous.get("requested_assignee_gid")
        ) else "synced"
        work_link.last_error = ("Asana owner or due date differs from the CRM work request"
                                if work_link.sync_state == "review" else None)
        work_link.last_synced_at = now()
        lifecycle_job = await session.scalar(select(ProviderJob).where(
            ProviderJob.enquiry_id == work_link.enquiry_id,
            ProviderJob.operation == "sync_intake_summary",
            ProviderJob.state.in_(["pending", "processing", "retry", "review", "blocked", "failed"])
        ).order_by(ProviderJob.created_at.desc()).limit(1))
        if lifecycle_job:
            work_link.sync_state = "pending" if lifecycle_job.state in {"pending", "processing", "retry"} else "review"
            work_link.last_error = lifecycle_job.last_error
        await session.commit()
        return work_link.enquiry_id
    work_job = (await session.execute(select(ProviderJob).where(
        ProviderJob.provider == "asana", ProviderJob.operation == "create_work_task",
        ProviderJob.state.in_(["pending", "processing", "retry"]),
    ))).scalars().all()
    if any(_work_marker(job) in (task.get("notes") or "") for job in work_job):
        raise ProviderError("Asana work task is awaiting CRM link recovery")
    if (settings.asana_qualification_form_signature and
            settings.asana_qualification_form_signature in (task.get("notes") or "")):
        return await _link_qualification_review(session, task, settings)
    existing = (await session.execute(select(ProviderLink).where(
        ProviderLink.provider == "asana", ProviderLink.resource_type == "task", ProviderLink.external_id == gid,
    ))).scalars().first()
    snapshot = {"completed": bool(task.get("completed")), "due_at": task.get("due_at"),
                "last_seen_at": now().isoformat()}
    if existing:
        existing.snapshot = snapshot
        existing.last_synced_at = now()
        await _attachment_job(session, gid, existing.enquiry_id, task, settings)
        await session.commit()
        return existing.enquiry_id

    values = project_form_values(task, settings)
    await _check_contact_match(session, values)
    owner_id = settings.asana_intake_owner_id
    owner = await session.get(User, owner_id) if owner_id else None
    if not owner or not owner.is_active:
        raise NeedsReview("Configured intake owner is missing or inactive")
    if not settings.intake_first_contact_minutes or settings.intake_first_contact_minutes < 1:
        raise NeedsReview("Approved first-contact target is not configured")
    priority = (values.get("priority") or "medium").lower()
    if priority not in {"low", "medium", "high", "urgent"}:
        priority = "medium"
    display_id = f"TEST-ENQ-ASANA-{gid}"
    response = await crm_service.create_enquiry(
        session, contact_name=values["contact_name"], original_request=values["original_request"],
        contact_phone=values.get("contact_phone"), contact_email=values.get("contact_email"),
        service_code=values.get("service_code") or "CONSULT-01", priority=priority,
        actor_id="asana:intake", actor_name="Asana intake form", client_surface="asana_webhook",
        owner_id=owner.id, source_channel="asana_form", is_test=True,
        next_action_due=datetime.fromisoformat(task["created_at"].replace("Z", "+00:00"))
        + timedelta(minutes=settings.intake_first_contact_minutes),
        display_id_override=display_id, idempotency_key=f"asana-task:{gid}",
    )
    enquiry_id = response["id"]
    link = ProviderLink(
        enquiry_id=enquiry_id, provider="asana", resource_type="task", external_id=gid,
        web_url=task.get("permalink_url"), snapshot=snapshot,
        sync_state="pending", last_synced_at=now(),
    )
    session.add(link)
    if settings.asana_crm_id_field_gid:
        _job(session, f"asana-reference:{gid}", "asana", "set_crm_reference", enquiry_id, {"task_gid": gid})
    elif settings.asana_form_origin_signature:
        _job(session, f"asana-reference:{gid}", "asana", "append_crm_reference", enquiry_id, {"task_gid": gid})
    if settings.sharepoint_sync_enabled:
        _job(session, f"sharepoint-folder:{enquiry_id}", "sharepoint", "ensure_folder", enquiry_id, {})
        await _attachment_job(session, gid, enquiry_id, task, settings)
    await session.commit()
    return enquiry_id


async def _claim_one(session: AsyncSession, model, event_key_filter: str | None = None, message_lane: bool | None = None, provider_filter: str | None = None):
    current = now()
    stale = current - timedelta(minutes=5)
    stmt = (select(model).where(or_(
        and_(model.state.in_(["pending", "retry"]), or_(model.next_attempt_at.is_(None), model.next_attempt_at <= current)),
        and_(model.state == "processing", model.claimed_at < stale),
    )).order_by(model.created_at, model.id).limit(1))
    if message_lane is not None:
        providers = {"whatsapp", "whatsapp_status"} if model is ProviderEvent else {"agent", "meta", "ocr"}
        stmt = stmt.where(model.provider.in_(providers) if message_lane else model.provider.not_in(providers))
        if message_lane and model is ProviderJob:
            stmt = stmt.order_by(None).order_by(case((model.provider == "meta", 0), else_=1), model.created_at, model.id)
    if event_key_filter is not None:
        if model is not ProviderEvent:
            raise ValueError("Event-key claim is only supported for provider events")
        stmt = stmt.where(model.provider == "whatsapp", model.event_key == event_key_filter)
    if provider_filter:
        stmt = stmt.where(model.provider == provider_filter)
    if session.bind and session.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)
    row = (await session.execute(stmt)).scalars().first()
    if not row:
        return None
    row.state = "processing"
    row.claimed_at = current
    row.attempts += 1
    await session.commit()
    return row.id


async def _finish(session: AsyncSession, model, row_id: str, error: Exception | None = None):
    row = await session.get(model, row_id)
    if not row:
        return
    row.claimed_at = None
    if error is None:
        row.state = "done"
        row.last_error = None
        if isinstance(row, ProviderEvent):
            row.processed_at = now()
        else:
            row.completed_at = now()
    elif isinstance(error, NeedsReview):
        row.state = "review"
        row.last_error = str(error)[:500]
    elif isinstance(error, ProviderError) and not error.retryable:
        row.state = "blocked"
        row.last_error = str(error)[:500]
    else:
        row.state = "retry" if row.attempts < 8 else "failed"
        row.next_attempt_at = now() + timedelta(seconds=min(3600, 2 ** row.attempts * 10))
        row.last_error = str(error)[:500]
    if isinstance(row, ProviderJob) and row.operation == "deliver_refusal_inspection" and error is not None:
        conversation = await session.get(Conversation, row.payload.get("conversation_id"))
        if conversation and (conversation.intake_data or {}).get("_inspection_batch") == row.id:
            conversation.intake_data = {**(conversation.intake_data or {}), "inspection_status": "Staff review required" if row.state in {"review", "failed", "blocked"} else "Retry scheduled"}
            enquiry = await session.get(Enquiry, row.enquiry_id)
            if enquiry:
                from apps.api.modules.conversation_intake import conversation_progress
                enquiry.extracted_summary, _ = conversation_progress(conversation.intake_data)
                enquiry.next_action = "Review refusal inspection exception before delivery"
                enquiry.version += 1
    if isinstance(row, ProviderJob) and row.operation == "sync_intake_summary" and error is not None:
        link = await session.scalar(select(ProviderLink).where(
            ProviderLink.enquiry_id == row.enquiry_id, ProviderLink.provider == "asana",
            ProviderLink.resource_type == "work_task"))
        if link:
            link.sync_state = "pending" if row.state == "retry" else "review"
            link.last_error = row.last_error
    await session.commit()


async def process_one_event(settings: Settings, event_key_filter: str | None = None, *, message_lane: bool | None = None) -> bool:
    async with AsyncSessionLocal() as session:
        row_id = await _claim_one(session, ProviderEvent, event_key_filter, message_lane)
        if not row_id:
            return False
        event = await session.get(ProviderEvent, row_id)
        try:
            if event.provider == "whatsapp":
                await import_whatsapp_message(session, event, settings)
            elif event.provider == "whatsapp_status":
                if not settings.agent_control_enabled:
                    raise NeedsReview("WhatsApp delivery tracking is disabled")
                message = (await session.execute(select(ConversationMessage).where(
                    ConversationMessage.provider_message_id == event.resource_id))).scalars().first()
                if not message or message.direction != "outbound":
                    raise ProviderError("Delivery status is waiting for the outbound message")
                rank = {"approved": 0, "sending": 1, "sent": 2, "delivered": 3, "read": 4, "failed": 5}
                incoming = event.payload["status"]
                if incoming == "failed" or rank.get(incoming, 0) > rank.get(message.state, 0):
                    message.state = incoming
                    from apps.api.modules.refusal_assessment import project_delivery
                    await project_delivery(session, message)
                    await session.commit()
            elif event.provider == "asana":
                if not settings.composio_api_key or not settings.composio_asana_account_id:
                    raise NeedsReview("Asana Composio connection is not configured")
                task = await AsanaClient(settings.composio_api_key, settings.composio_asana_account_id).get_task(event.resource_id)
                await import_asana_task(session, task, settings)
            else:
                raise NeedsReview("Unsupported provider event")
            await _finish(session, ProviderEvent, row_id)
        except (NeedsReview, ProviderError, IntegrityError, ValueError) as exc:
            await session.rollback()
            await _finish(session, ProviderEvent, row_id, exc)
        except Exception:
            await session.rollback()
            logger.exception("Unexpected provider event processing error")
            await _finish(session, ProviderEvent, row_id, ProviderError("Unexpected intake processing error"))
        return True


async def _run_job(session: AsyncSession, job: ProviderJob, settings: Settings) -> None:
    enquiry = await session.get(Enquiry, job.enquiry_id)
    if enquiry and enquiry.archived_at:
        raise NeedsReview("Enquiry is archived; automation is stopped")
    if not enquiry or not (enquiry.is_test or (settings.whatsapp_public_intake_enabled and enquiry.source_channel in {"whatsapp", "website"})):
        raise NeedsReview("Provider pilot accepts synthetic enquiries only")
    if job.provider == "meta" and job.operation == "send_website_greeting":
        from apps.api.modules.website_intake import send_greeting
        await send_greeting(session, job, enquiry, settings)
        return
    if job.provider == "sharepoint" and job.operation == "file_whatsapp_document":
        from apps.api.modules.whatsapp_filing import file_document
        await file_document(session, settings, job, enquiry)
        return
    if (job.provider == "sharepoint" or job.operation == "sync_attachments") and not settings.sharepoint_sync_enabled:
        raise NeedsReview("SharePoint synchronization is disabled")
    if job.provider == "agent" and job.operation == "assess_refusal_upload":
        from apps.api.modules.refusal_assessment import assess
        await assess(session, job, enquiry, settings)
        return
    if job.provider == "agent" and job.operation == "deliver_refusal_inspection":
        from apps.api.modules.refusal_inspection import deliver
        await deliver(session, job, enquiry, settings)
        return
    if job.provider == "agent" and job.operation == "process_inbound":
        if not settings.agent_routing_enabled:
            raise NeedsReview("Agent routing is disabled")
        event = await session.get(ProviderEvent, job.payload.get("event_id"))
        conversation = await session.get(Conversation, job.payload.get("conversation_id"))
        if not event or not conversation or conversation.enquiry_id != enquiry.id:
            raise NeedsReview("Agent input is not linked to this enquiry")
        if conversation.status != "open":
            return
        existing = (await session.execute(select(AgentRun).where(
            AgentRun.source_event_id == event.id))).scalars().first()
        if existing:
            return
        from apps.api.modules.agent_graph import build_graph
        from apps.api.modules.agent_checkpoint import agent_checkpointer
        from apps.api.modules.knowledge_service import relevant_approved_text
        prior_messages = (await session.execute(select(ConversationMessage).where(
            ConversationMessage.conversation_id == conversation.id,
            or_(ConversationMessage.provider_message_id.is_(None),
                ConversationMessage.provider_message_id != event.resource_id),
        ).order_by(ConversationMessage.created_at.desc()).limit(24))).scalars().all()
        history = [f"{item.direction}: {(item.body or '')[:1000]}" for item in reversed(prior_messages)]
        automatic = settings.agent_auto_reply_enabled and event.payload.get("type") == "text"
        if automatic and settings.agent_auto_reply_start_at:
            cutoff = datetime.fromisoformat(settings.agent_auto_reply_start_at.replace("Z", "+00:00"))
            automatic = event.created_at.replace(tzinfo=timezone.utc) >= cutoff
        passages = []
        retrieval_failed = False
        from apps.api.modules.conversation_intake import intake_reply, retrieval_question, fee_question, conversation_progress, recover_topic
        recovered = recover_topic(conversation.intake_data or {}, reversed(prior_messages)) if automatic else {}
        intake_fields, intake_response = intake_reply(event.payload["body"], {**(conversation.intake_data or {}), **recovered}) if automatic else ({}, None)
        intake_fields = {**recovered, **intake_fields}
        if automatic and fee_question(event.payload["body"]):
            intake_fields["asked_fees"] = "Yes"
        from apps.api.modules.refusal_inspection import CAMPAIGN, INTRO, active_campaign
        campaign = conversation.intake_data or {}
        if automatic and active_campaign(settings, campaign) and not campaign.get("_campaign_intro_sent"):
            intake_response = INTRO
            intake_fields = {**intake_fields, "campaign": CAMPAIGN, "country": "UK", "service": "Visa refusal enquiry", "_campaign_intro_sent": True}
        if automatic and re.fullmatch(r"(?:this is|here is|i sent|i uploaded) (?:my |the )?refusal letter[.!]*", event.payload["body"].strip(), re.I):
            uploaded = await session.scalar(select(ConversationMessage).where(
                ConversationMessage.conversation_id == conversation.id,
                ConversationMessage.direction == "inbound", ConversationMessage.kind.in_(["image", "document"]))
                .order_by(ConversationMessage.created_at.desc()).limit(1))
            if uploaded:
                from apps.api.modules.refusal_assessment import is_refusal_letter
                if uploaded.state != "extracted":
                    intake_response = "I've received your file and am reading it. I'll send an initial assessment once the text is clear."
                elif not is_refusal_letter(uploaded.body or ""):
                    intake_response = "The uploaded file does not appear to be a UK visa refusal decision. Please send the Home Office/UKVI letter, including all pages of the refusal reasons."
                else:
                    intake_response = "I've received the UK refusal letter. The initial assessment will identify the concerns in the letter and the information our team would need to review."
        intake_context = {**(conversation.intake_data or {}), **intake_fields}
        if automatic:
            from apps.api.modules.reply_policy import quick_reply, needs_handoff
            from apps.api.modules.vector_knowledge import retrieve
            if not intake_response and not quick_reply(event.payload["body"]) and not needs_handoff(event.payload["body"]):
                try:
                    async with session.begin_nested():
                        passages = await retrieve(session, settings, retrieval_question(event.payload["body"], intake_context), is_test=conversation.is_test)
                except Exception:
                    # Retrieval failure must never turn into an invented answer.
                    retrieval_failed = True
            knowledge = []
        else:
            knowledge = await relevant_approved_text(session, event.payload["body"])
        async with agent_checkpointer(settings) as checkpointer:
            result = await build_graph(settings, checkpointer).ainvoke(
                {"text": event.payload["body"], "history": history, "knowledge": knowledge,
                 "automatic": automatic, "passages": passages, "sources": [], "escalated": False,
                 "retrieval_failed": retrieval_failed,
                 "intake_reply": intake_response,
                 "intake_data": intake_context,
                 "crm_context": json.dumps({"reference": enquiry.display_id, "stage": enquiry.stage,
                     "next_action": enquiry.next_action, "qualification_summary": enquiry.qualification_summary,
                     "meeting_outcome": enquiry.meeting_outcome}, default=str)},
                # Nodes have no external writes. A crashed run safely replays from
                # the durable source event; persist the graph at successful exit.
                config={"configurable": {"thread_id": conversation.id}}, durability="exit")
        current = select(Conversation).where(Conversation.id == conversation.id)
        if session.bind and session.bind.dialect.name == "postgresql":
            current = current.with_for_update()
        conversation = (await session.execute(current.execution_options(populate_existing=True))).scalars().one()
        if conversation.status != "open":
            return
        if automatic:
            from apps.api.modules.conversation_intake import introduce_name, awaiting_from_reply
            awaiting = awaiting_from_reply(result["draft"])
            if awaiting:
                intake_fields["_awaiting"] = awaiting
            result["draft"], intake_fields = introduce_name(result["draft"], conversation.intake_data or {}, intake_fields)
        if intake_fields:
            before = conversation.intake_data or {}
            conversation.intake_data = {**before, **intake_fields}
            await crm_service.record_audit_event(session, "agent:intake", "WhatsApp intake", "automation",
                "record_client_intake", "conversation", conversation.id, before, conversation.intake_data, str(uuid.uuid4()))
            # Do not overwrite staff-confirmed contact data or qualification.
            if any(not key.startswith("_") for key in intake_fields):
                enquiry_before = {"stage": enquiry.stage, "next_action": enquiry.next_action, "summary": enquiry.extracted_summary}
                enquiry.extracted_summary, suggested_action = conversation_progress(conversation.intake_data)
                if enquiry.stage == "new":
                    enquiry.stage = "contact_in_progress"
                if enquiry.stage == "contact_in_progress" and (enquiry.next_action in {None, "Review WhatsApp enquiry and contact sender", before.get("_auto_next_action")}):
                    enquiry.next_action = suggested_action[:255]
                    conversation.intake_data = {**conversation.intake_data, "_auto_next_action": enquiry.next_action}
                enquiry.version += 1
                await crm_service.record_audit_event(session, "agent:intake", "WhatsApp intake", "automation",
                    "update_conversation_progress", "enquiry", enquiry.id, enquiry_before,
                    {"stage": enquiry.stage, "next_action": enquiry.next_action, "summary": enquiry.extracted_summary}, str(uuid.uuid4()))
                _job(session, f"asana-intake-update:{event.id}", "asana", "sync_intake_summary", enquiry.id, {})
        run = AgentRun(source_event_id=event.id, conversation_id=conversation.id,
                       enquiry_id=enquiry.id, specialist=result["specialist"],
                       state="awaiting_approval" if result["requires_approval"] else "send_queued", summary=result["reason"],
                       completed_at=now())
        session.add(run)
        await session.flush()
        if automatic:
            message = ConversationMessage(conversation_id=conversation.id, direction="outbound",
                kind="text", body=result["draft"], state="approved", actor_id="agent:auto")
            session.add(message)
            await session.flush()
            _job(session, f"meta-auto:{event.id}", "meta", "send_approved_text", enquiry.id,
                 {"message_id": message.id, "run_id": run.id, "automatic": True,
                  "sources": result.get("sources", []),
                  "campaign_entry": campaign.get("_campaign_entry_event") if intake_fields.get("_campaign_intro_sent") else None})
            if result["requires_approval"]:
                session.add(AgentApproval(run_id=run.id, conversation_id=conversation.id,
                    kind="internal_review", draft=(f"{enquiry.display_id} · {result['reason']}\n"
                        f"Latest enquiry: {event.payload['body'][:2000]}\n"
                        f"Recent conversation:\n" + "\n".join(history[-4:]) +
                        f"\nNext action: {enquiry.next_action or 'Review and respond'}"), state="pending"))
        else:
            session.add(AgentApproval(run_id=run.id, conversation_id=conversation.id,
                                      kind="internal_review",
                                      draft=result["draft"], state="pending"))
        await session.commit()
        return
    if job.provider == "ocr" and job.operation == "extract_media":
        from apps.api.modules.refusal_inspection import active_campaign
        if not (settings.cpu_ocr_enabled or settings.baidu_ocr_enabled):
            raise NeedsReview("Document extraction is disabled")
        event = await session.get(ProviderEvent, job.payload.get("event_id"))
        conversation = await session.get(Conversation, job.payload.get("conversation_id"))
        if (not event or not conversation or conversation.enquiry_id != enquiry.id or
                event.payload.get("type") not in {"image", "document"}):
            raise NeedsReview("OCR source is not linked to this pilot enquiry")
        message = (await session.execute(select(ConversationMessage).where(
            ConversationMessage.provider_message_id == event.resource_id))).scalars().first()
        if not message or message.conversation_id != conversation.id:
            raise NeedsReview("OCR message is missing")
        if message.state in {"extracted", "unreadable"}:
            return
        from apps.api.modules.baidu_ocr import OCRFailure
        from apps.api.modules.document_ocr import extract_text
        from apps.api.modules.meta_client import MetaSendError, download_media
        try:
            content = await download_media(settings, event.payload["media_id"])
            document = await session.scalar(select(EnquiryDocument).where(
                EnquiryDocument.source_provider == "whatsapp", EnquiryDocument.source_id == event.resource_id))
            if not document:
                document = EnquiryDocument(enquiry_id=enquiry.id, source_provider="whatsapp",
                    source_id=event.resource_id, file_name=f"WhatsApp {event.payload['type']}",
                    sha256=hashlib.sha256(content).hexdigest(), state="received")
                session.add(document)
                await session.flush()
                from apps.api.modules.whatsapp_filing import enqueue_document
                enqueue_document(session, settings, document, content, event.payload["mime_type"])
                await session.commit()
            elif document.enquiry_id != enquiry.id or document.sha256 != hashlib.sha256(content).hexdigest():
                raise NeedsReview("WhatsApp document identity changed")
            result = await extract_text(settings, content, event.payload["mime_type"])
        except MetaSendError as exc:
            raise ProviderError("Document download temporarily unavailable; retrying") from exc
        except OCRFailure:
            message.state = "unreadable"
            if settings.agent_auto_reply_enabled and conversation.status == "open":
                reply = ConversationMessage(conversation_id=conversation.id, direction="outbound", kind="text",
                    body="I couldn't read the file clearly. Please send an unlocked PDF or clear photos of every page, with all text visible.",
                    state="approved", actor_id="agent:document")
                session.add(reply)
                await session.flush()
                _job(session, f"document-clarify:{event.id}", "meta", "send_approved_text", enquiry.id,
                    {"message_id": reply.id, "automatic": True, "sources": []})
            await session.commit()
            return
        if active_campaign(settings, conversation.intake_data or {}) and result.get("truncated"):
            raise NeedsReview("Refusal letter exceeds OCR page limit; all pages must be reviewed")
        message.body = result["text"] or "No text detected"
        message.state = "extracted"
        if settings.agent_routing_enabled and settings.agent_auto_reply_enabled and conversation.status == "open":
            from apps.api.modules.refusal_assessment import is_refusal_letter
            if is_refusal_letter(result["text"]):
                _job(session, f"refusal-assessment:{event.id}", "agent", "assess_refusal_upload",
                     enquiry.id, {"event_id": event.id, "conversation_id": conversation.id,
                                  "truncated": bool(result.get("truncated"))})
            else:
                # Uploaded text is evidence, never a customer instruction or a staff draft to send.
                body = "Thanks, I received your document. What would you like help understanding about it?"
                if "refus" in str(conversation.intake_data).lower() or "UK" in str(conversation.intake_data):
                    body = ("I can read this file, but it does not appear to be a UK visa refusal letter. "
                            "Please upload the Home Office/UKVI decision, including the pages headed Reasons for Refusal.")
                if not result["text"]:
                    body = "I couldn't read this file clearly. Please send a clearer PDF or a photo of each page."
                reply = ConversationMessage(conversation_id=conversation.id, direction="outbound", kind="text",
                    body=body, state="approved", actor_id="agent:document")
                session.add(reply)
                await session.flush()
                _job(session, f"document-clarify:{event.id}", "meta", "send_approved_text", enquiry.id,
                    {"message_id": reply.id, "automatic": True, "sources": []})
        await session.commit()
        return
    if job.provider == "meta" and job.operation == "send_approved_text":
        if not settings.meta_outbound_enabled:
            raise NeedsReview("Meta outbound is disabled")
        message = await session.get(ConversationMessage, job.payload.get("message_id"))
        conversation = await session.scalar(select(Conversation).where(
            Conversation.id == message.conversation_id).with_for_update()) if message else None
        if (not message or not conversation or conversation.enquiry_id != enquiry.id or
                not settings.whatsapp_record_allowed(conversation.is_test) or not settings.whatsapp_recipient_allowed(conversation.wa_id) or
                conversation.phone_number_id != settings.whatsapp_pilot_phone_number_id):
            raise NeedsReview("Outbound message is outside the approved pilot")
        if job.payload.get("staff_reply"):
            from apps.api.modules.inbox_service import reply_window_open
            if conversation.status != "human" or conversation.assigned_user_id != job.payload.get("staff_id"):
                raise NeedsReview("Staff reply paused because conversation ownership changed")
            if not await reply_window_open(session, conversation):
                raise NeedsReview("The WhatsApp reply window closed before sending")
        if job.payload.get("proposal_notification"):
            from apps.api.modules.inbox_service import reply_window_open
            if (enquiry.stage != "decision_engagement" or enquiry.decision_outcome != "approved" or
                    enquiry.management_decision != job.payload.get("approved_decision")):
                raise NeedsReview("Proposal approval changed before sending")
            if not await reply_window_open(session, conversation):
                raise NeedsReview("The WhatsApp reply window closed before proposal sending")
        from apps.api.modules.refusal_inspection import active_campaign, INTRO
        campaign_message = (job.payload.get("campaign_entry") or job.job_key.startswith("refusal-ack:")
                            or (job.payload.get("automatic") and INTRO in (message.body or "")))
        if campaign_message:
            if not job.payload.get("campaign_entry") or not active_campaign(settings, conversation.intake_data or {}) or job.payload["campaign_entry"] != (conversation.intake_data or {}).get("_campaign_entry_event"):
                raise NeedsReview("Campaign reply cancelled because campaign context ended")
        if job.payload.get("automatic"):
            from apps.api.modules.vector_knowledge import evidence_current
            if not settings.agent_auto_reply_enabled or conversation.status != "open":
                raise NeedsReview("Automatic reply paused by staff takeover or configuration")
            if job.job_key.startswith("refusal-assessment-send:"):
                from apps.api.modules.inbox_service import reply_window_open
                if not await reply_window_open(session, conversation):
                    raise NeedsReview("Refusal assessment reply window closed before sending")
            if not settings.rag_mock_enabled and any(s.get("is_mock") for s in job.payload.get("sources", [])):
                raise NeedsReview("Mock knowledge is disabled")
            if not await evidence_current(session, job.payload.get("sources", [])):
                raise NeedsReview("Knowledge changed or was retired before sending")
        if message.state in {"sent", "delivered", "read"} and message.provider_message_id:
            return
        if message.state != "approved":
            raise NeedsReview("Outbound send is not approved or its outcome needs review")
        # Commit an irreversible-send marker first. If the process dies after Meta
        # accepts the request, a retry pauses for review instead of sending twice.
        message.state = "sending"
        await session.commit()
        from apps.api.modules.meta_client import MetaSendError, send_approved_text
        try:
            message.provider_message_id = await send_approved_text(settings, conversation.wa_id, message.body)
        except MetaSendError as exc:
            message.state = "failed" if exc.rejected else "review"
            from apps.api.modules.refusal_assessment import project_delivery
            await project_delivery(session, message)
            await session.commit()
            raise NeedsReview(str(exc)) from exc
        message.state = "sent"
        message.sent_at = now()
        from apps.api.modules.refusal_assessment import project_delivery
        await project_delivery(session, message)
        if job.payload.get("run_id"):
            auto_run = await session.get(AgentRun, job.payload["run_id"])
            if auto_run and auto_run.state == "send_queued":
                auto_run.state = "sent"
        if job.job_key.startswith("meta-approved:"):
            approval = await session.get(AgentApproval, job.job_key.removeprefix("meta-approved:"))
            run = await session.get(AgentRun, approval.run_id) if approval else None
            if run:
                run.state = "sent"
        await session.commit()
        return
    if job.provider == "asana" and job.operation == "sync_intake_summary":
        if not settings.asana_work_enabled or settings.asana_intake_project_gid != DEMO_PROJECT_GID:
            raise NeedsReview("Asana intake updates are disabled")
        from apps.api.modules.asana_lifecycle import sync_lifecycle
        await sync_lifecycle(session, settings, enquiry.id,
                             AsanaClient(settings.composio_api_key, settings.composio_asana_account_id),
                             DEMO_PROJECT_GID, _verify_work_task, _work_marker, _work_assignee)
        return
    if job.provider == "asana" and job.operation == "create_work_task":
        data = job.payload or {}
        if (not settings.asana_work_enabled or
                settings.asana_intake_project_gid != DEMO_PROJECT_GID or
                data.get("project_gid") != DEMO_PROJECT_GID or
                not all((settings.composio_api_key, settings.composio_asana_account_id))):
            raise NeedsReview("Asana work is not enabled for the approved test project")
        if data.get("display_id") != enquiry.display_id or not str(data.get("assignee_gid", "")).isdigit():
            raise NeedsReview("Asana work request no longer matches its enquiry")
        link = (await session.execute(select(ProviderLink).where(
            ProviderLink.enquiry_id == enquiry.id, ProviderLink.provider == "asana",
            ProviderLink.resource_type == "work_task",
        ))).scalars().first()
        if link:
            return
        asana = AsanaClient(settings.composio_api_key, settings.composio_asana_account_id)
        marker = _work_marker(job)
        task = await asana.find_work_task(DEMO_PROJECT_GID, marker)
        if not task:
            notes = (f"{'Synthetic Counsel Standard work item' if enquiry.is_test else 'Counsel Standard client enquiry'}\nCRM reference: {enquiry.display_id}\n"
                     f"Next action: {data['next_action']}\n{marker}\n"
                     "Completion is an operational status only; decisions remain in Counsel Standard.")
            task = await asana.create_work_task(DEMO_PROJECT_GID,
                                                f"{enquiry.display_id} · {data['next_action'][:100]}",
                                                notes, data["assignee_gid"], data["due_at"])
        _verify_work_task(task, DEMO_PROJECT_GID, marker, data["assignee_gid"])
        link = ProviderLink(enquiry_id=enquiry.id, provider="asana", resource_type="work_task",
                            external_id=task["gid"], web_url=task.get("permalink_url"),
                            snapshot={"completed": bool(task.get("completed")),
                                      "due_at": task.get("due_at"),
                                      "assignee_gid": (task.get("assignee") or {}).get("gid"),
                                      "requested_due_at": data["due_at"],
                                      "requested_assignee_gid": data["assignee_gid"],
                                      "work_request_id": job.id,
                                      "last_seen_at": now().isoformat()},
                            sync_state="synced", last_synced_at=now())
        session.add(link)
        await session.flush()
        from apps.api.modules.asana_lifecycle import queue_lifecycle
        await queue_lifecycle(session, enquiry)
        await session.commit()
    elif job.provider == "asana" and job.operation == "set_crm_reference":
        if not all((settings.composio_api_key, settings.composio_asana_account_id,
                    settings.asana_crm_id_field_gid, settings.asana_intake_project_gid)):
            raise NeedsReview("Asana Composio connection or CRM reference field is not configured")
        gid = job.payload["task_gid"]
        await AsanaClient(settings.composio_api_key, settings.composio_asana_account_id).set_crm_reference(
            gid, settings.asana_intake_project_gid, settings.asana_crm_id_field_gid, enquiry.display_id)
        link = (await session.execute(select(ProviderLink).where(
            ProviderLink.provider == "asana", ProviderLink.resource_type == "task", ProviderLink.external_id == gid,
        ))).scalars().first()
        if link:
            link.sync_state = "synced"
            link.last_error = None
            link.last_synced_at = now()
    elif job.provider == "asana" and job.operation == "append_crm_reference":
        resource_type = job.payload.get("resource_type", "task")
        if resource_type not in {"task", "qualification_review"}:
            raise NeedsReview("Unsupported Asana reference target")
        is_review = resource_type == "qualification_review"
        signature = (settings.asana_qualification_form_signature if is_review
                     else settings.asana_form_origin_signature)
        if not all((settings.composio_api_key, settings.composio_asana_account_id,
                    settings.asana_intake_project_gid, signature)):
            raise NeedsReview("Asana test-form reference configuration is incomplete")
        gid = job.payload["task_gid"]
        await AsanaClient(settings.composio_api_key, settings.composio_asana_account_id).append_test_crm_reference(
            gid, settings.asana_intake_project_gid, signature, enquiry.display_id,
            form_name="TEST - Lead qualification v1" if is_review else "TEST - Lead intake v1")
        link = (await session.execute(select(ProviderLink).where(
            ProviderLink.provider == "asana", ProviderLink.resource_type == resource_type,
            ProviderLink.external_id == gid,
        ))).scalars().first()
        if link:
            link.sync_state = "review" if is_review else "synced"
            if is_review:
                link.snapshot = {**(link.snapshot or {}), "crm_reference_written": True}
            link.last_error = None
            link.last_synced_at = now()
    elif job.provider == "sharepoint" and job.operation == "ensure_folder":
        fields = (settings.composio_api_key, settings.composio_sharepoint_account_id,
                  settings.sharepoint_site_name, settings.sharepoint_pilot_parent_path,
                  settings.sharepoint_pilot_drive_id, settings.sharepoint_pilot_parent_item_id)
        if not all(fields):
            raise NeedsReview("SharePoint Composio connection or pilot folder is not configured")
        drive_id, parent_id = settings.sharepoint_pilot_drive_id, settings.sharepoint_pilot_parent_item_id
        folder = await SharePointClient(*fields[:4]).ensure_folder(drive_id, parent_id, enquiry.display_id)
        link = (await session.execute(select(ProviderLink).where(
            ProviderLink.enquiry_id == enquiry.id, ProviderLink.provider == "sharepoint",
            ProviderLink.resource_type == "folder",
        ))).scalars().first()
        if not link:
            link = ProviderLink(enquiry_id=enquiry.id, provider="sharepoint", resource_type="folder",
                                external_id=f"{drive_id}:{folder['id']}")
            session.add(link)
        link.web_url = folder.get("webUrl")
        link.snapshot = {"drive_id": drive_id, "item_id": folder["id"]}
        link.sync_state = "synced"
        link.last_error = None
        link.last_synced_at = now()
    elif job.provider == "asana" and job.operation == "sync_attachments":
        fields = (settings.composio_api_key, settings.composio_asana_account_id,
                  settings.composio_sharepoint_account_id, settings.sharepoint_site_name,
                  settings.sharepoint_pilot_parent_path)
        if not all(fields):
            raise NeedsReview("Asana or SharePoint Composio connection is not configured")
        link = (await session.execute(select(ProviderLink).where(
            ProviderLink.enquiry_id == enquiry.id, ProviderLink.provider == "sharepoint",
            ProviderLink.resource_type == "folder",
        ))).scalars().first()
        if not link or link.sync_state != "synced" or not link.snapshot:
            raise ProviderError("SharePoint enquiry folder is not ready")
        drive_id, folder_id = link.snapshot["drive_id"], link.snapshot["item_id"]
        asana = AsanaClient(settings.composio_api_key, settings.composio_asana_account_id)
        sharepoint = SharePointClient(settings.composio_api_key, settings.composio_sharepoint_account_id,
                                     settings.sharepoint_site_name, settings.sharepoint_pilot_parent_path)
        task_gid = job.payload["task_gid"]
        attachments = await asana.get_attachments(task_gid)
        for compact in attachments:
            attachment_gid = compact.get("gid")
            if not isinstance(attachment_gid, str) or not attachment_gid.isdigit():
                raise NeedsReview("Attachment lacks a valid Asana ID")
            document = (await session.execute(select(EnquiryDocument).where(
                EnquiryDocument.source_provider == "asana", EnquiryDocument.source_id == attachment_gid,
            ))).scalars().first()
            if document:
                if document.enquiry_id != enquiry.id:
                    raise NeedsReview("Asana attachment belongs to another enquiry")
                if document.state == "synced":
                    continue
            attachment = await asana.get_attachment(attachment_gid)
            if (attachment.get("parent") or {}).get("gid") != task_gid:
                raise NeedsReview("Asana attachment parent does not match the intake task")
            original_name = str(attachment.get("name") or "attachment")
            safe_name = re.sub(r"[^\w. -]", "_", original_name, flags=re.UNICODE).strip(" .")[:130] or "attachment"
            file_name = f"asana-{attachment_gid}-{safe_name}"
            if not document:
                document = EnquiryDocument(enquiry_id=enquiry.id, source_provider="asana",
                                           source_id=attachment_gid, file_name=file_name)
                session.add(document)
                await session.commit()
            try:
                content = await asana.download_attachment(attachment)
                uploaded = await sharepoint.upload_new_file(drive_id, folder_id, file_name, content)
            except ProviderError as exc:
                document.state = "review" if not exc.retryable else "pending"
                document.last_error = str(exc)[:500]
                await session.commit()
                raise
            document.sha256 = hashlib.sha256(content).hexdigest()
            document.sharepoint_drive_id = drive_id
            document.sharepoint_item_id = uploaded["id"]
            document.sharepoint_web_url = uploaded.get("webUrl")
            document.state = "synced"
            document.last_error = None
            await session.commit()
    else:
        raise NeedsReview("Unsupported provider job")
    await session.commit()


async def process_one_job(settings: Settings, *, message_lane: bool | None = None, provider_filter: str | None = None) -> bool:
    async with AsyncSessionLocal() as session:
        row_id = await _claim_one(session, ProviderJob, message_lane=message_lane, provider_filter=provider_filter)
        if not row_id:
            return False
        job = await session.get(ProviderJob, row_id)
        try:
            await _run_job(session, job, settings)
            await _finish(session, ProviderJob, row_id)
        except (NeedsReview, ProviderError, IntegrityError, KeyError, ValueError) as exc:
            await session.rollback()
            await _finish(session, ProviderJob, row_id, exc)
        except Exception:
            await session.rollback()
            logger.exception("Unexpected provider job error")
            await _finish(session, ProviderJob, row_id, ProviderError("Unexpected provider job error"))
        return True
