"""Pilot website handoff. One atomic CRM record and outbox per submission."""
import hashlib
import json
import os
import re
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID
from pathlib import Path

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, text

from apps.api.db.models import (Conversation, ConversationMessage, Enquiry, IdempotencyRecord,
                               ProviderJob, ProviderLink, Service, User)
from apps.api.modules import crm_service
from apps.api.modules.inbox_service import reply_window_open
from apps.api.modules.intake_service import _work_assignee, PILOT_PROJECT_GID, NeedsReview


SERVICES = json.loads(Path(__file__).with_name("website_services.json").read_text(encoding="utf-8"))


class WebsiteSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=3, max_length=254)
    phone: str = Field(min_length=8, max_length=40)
    location: str = Field(min_length=2, max_length=160)
    service_code: str
    message: str = Field(min_length=10, max_length=5000)
    source_path: str = Field(max_length=300, pattern=r"^/($|[^/])")
    whatsapp_consent: Literal[True]
    source_site: Literal["wordpress", "nextjs"] = "nextjs"

    @field_validator("service_code")
    @classmethod
    def registered_service(cls, value):
        if value not in SERVICES:
            raise ValueError("Unknown website service")
        return value

    @field_validator("phone")
    @classmethod
    def phone_number(cls, value):
        value = re.sub(r"[\s()\-]", "", value)
        if not re.fullmatch(r"\+[1-9][0-9]{7,14}", value):
            raise ValueError("Include the country code, starting with +")
        return value

    @field_validator("email")
    @classmethod
    def email_address(cls, value):
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Invalid email address")
        return value.lower()


async def receive(session, data: WebsiteSubmission, settings):
    key = f"website:{data.request_id}"
    # Preserve replay compatibility with Next.js submissions created before source labels.
    digest = hashlib.sha256(data.model_dump_json(exclude={"source_site"} if data.source_site == "nextjs" else set()).encode()).hexdigest()
    # Serialise the narrow pilot ingestion path, including service registration
    # and contact/conversation matching. Unique keys remain the final safeguard.
    if session.bind.dialect.name == "postgresql":
        await session.execute(text("SELECT pg_advisory_xact_lock(684192031)"))
    previous = await session.get(IdempotencyRecord, key)
    if previous:
        if previous.response_json["digest"] != digest:
            raise HTTPException(409, "Submission reference already used with different details")
        return previous.response_json["result"]
    recipient = data.phone[1:]
    if not settings.whatsapp_recipient_allowed(recipient):
        raise HTTPException(403, "Website handoff is restricted to authorised pilot recipients")
    is_test = recipient in settings.whatsapp_pilot_recipients
    if not all((settings.provider_sync_enabled, settings.asana_work_enabled,
                settings.asana_intake_project_gid == PILOT_PROJECT_GID,
                settings.asana_intake_owner_id, settings.whatsapp_pilot_phone_number_id,
                settings.website_greeting_template, settings.website_greeting_body)):
        raise HTTPException(503, "Website pilot routing and approved greeting must be configured")
    owner = await session.get(User, settings.asana_intake_owner_id)
    if not owner or not owner.is_active:
        raise HTTPException(503, "Website intake owner is unavailable")
    try:
        assignee = _work_assignee(settings, owner.id)
    except NeedsReview:
        raise HTTPException(503, "Website intake owner needs an Asana mapping")
    conversation = await session.scalar(select(Conversation).where(
        Conversation.phone_number_id == settings.whatsapp_pilot_phone_number_id,
        Conversation.wa_id == recipient, Conversation.archived_at.is_(None)))
    if conversation and conversation.enquiry_id:
        prior_enquiry = await session.get(Enquiry, conversation.enquiry_id)
        if prior_enquiry and prior_enquiry.stage == "closed":
            conversation.status = "archived"
            conversation.archived_at = datetime.now(timezone.utc)
            conversation = None
    association_review = bool(conversation and conversation.enquiry_id)
    service = await session.scalar(select(Service).where(Service.code == data.service_code))
    if not service:
        service = Service(id=f"website-{data.service_code}", code=data.service_code,
                          name=SERVICES[data.service_code], category="website",
                          standard_fee=None, is_active=True, is_test=is_test)
        session.add(service)
        await session.flush()
    elif not service.is_active or service.name != SERVICES[data.service_code]:
        raise HTTPException(409, "Requested service mapping needs review")
    due = datetime.now(timezone.utc) + timedelta(minutes=settings.intake_first_contact_minutes or 10)
    source_label = "WordPress website" if data.source_site == "wordpress" else "Next.js website"
    greeting_enabled = os.getenv("WEBSITE_GREETING_ENABLED", "false").lower() == "true"
    record = await crm_service.create_enquiry(
        session, data.name, data.message, contact_phone=data.phone, contact_email=data.email,
        service_code=data.service_code, owner_id=owner.id, actor_id=owner.id,
        actor_name=source_label, client_surface="website", source_channel="website",
        next_action=f"Review {source_label} enquiry: {SERVICES[data.service_code]}" + ("; associate existing WhatsApp conversation" if association_review else ""),
        next_action_due=due, display_id_override=f"{'TEST-WEB' if is_test else 'WEB'}-{data.request_id}",
        is_test=is_test, commit=False)
    if not conversation:
        conversation = Conversation(phone_number_id=settings.whatsapp_pilot_phone_number_id,
                                    wa_id=recipient, is_test=is_test)
        session.add(conversation)
    if not association_review:
        conversation.contact_id = record["contact_id"]
        conversation.enquiry_id = record["id"]
    # Website interest is not a verified ad referral: do not enable campaign offers.
    if not association_review:
        conversation.intake_data = {"name": data.name,
                                   "service": SERVICES[data.service_code],
                                   "website_service_code": data.service_code}
    if not association_review and data.service_code in {"ST-028", "SD-002", "DB-015"}:
        conversation.intake_data["country"] = "UK"
        conversation.intake_data["visa_type"] = "visitor"
    await session.flush()
    message = None
    window_open = not association_review and await reply_window_open(session, conversation, recipient_scope=True)
    can_greet = greeting_enabled or window_open
    if not association_review:
        message = ConversationMessage(conversation_id=conversation.id, direction="outbound",
                                      kind="text" if window_open else "template", body=settings.website_greeting_body,
                                      state="approved", actor_id="website:intake")
        session.add(message)
    await session.flush()
    session.add(ProviderLink(enquiry_id=record["id"], provider="website",
        resource_type="submission", external_id=str(data.request_id), sync_state="synced",
        snapshot={"service_code": data.service_code, "location": data.location,
                  "source_path": data.source_path, "source_site": data.source_site, "whatsapp_consent": True,
                  "message_id": message.id if message else None, "association_review": association_review}, last_synced_at=datetime.now(timezone.utc)))
    session.add(ProviderJob(job_key=f"asana-work:{record['id']}", provider="asana",
        operation="create_work_task", enquiry_id=record["id"], payload={
            "project_gid": PILOT_PROJECT_GID, "assignee_gid": assignee, "owner_id": owner.id,
            "next_action": record["next_action"], "display_id": record["display_id"],
            "due_at": due.replace(microsecond=0).isoformat().replace("+00:00", "Z")}))
    session.add(ProviderJob(job_key=f"website-greeting:{data.request_id}", provider="meta",
        operation="send_website_greeting", enquiry_id=record["id"],
        state="pending" if can_greet and not association_review else "review",
        last_error=("Existing WhatsApp conversation requires staff association review" if association_review else
                    None if can_greet else "No open reply window; awaiting Meta template approval."), payload={
            "message_id": message.id if message else None, "template": settings.website_greeting_template,
            "language": settings.website_greeting_language}))
    result = {"enquiry_id": record["id"], "reference": record["display_id"],
              "service_code": data.service_code, "whatsapp_status": "association_review" if association_review else "queued" if can_greet else "awaiting_template",
              "asana_status": "queued"}
    session.add(IdempotencyRecord(key=key, operation="website_intake",
                                  response_json={"digest": digest, "result": result}))
    await session.commit()
    return result


async def send_greeting(session, job, enquiry, settings):
    from apps.api.modules.meta_client import send_approved_template, send_approved_text, MetaSendError
    message = await session.get(ConversationMessage, job.payload["message_id"])
    conversation = await session.get(Conversation, message.conversation_id) if message else None
    if (not conversation or conversation.enquiry_id != enquiry.id or conversation.status != "open"
            or not settings.website_intake_enabled
            or job.payload["template"] != settings.website_greeting_template
            or job.payload["language"] != settings.website_greeting_language
            or message.body != settings.website_greeting_body):
        raise NeedsReview("Website greeting context changed; staff review required")
    if message.provider_message_id:
        return
    if message.state != "approved":
        raise NeedsReview("Website greeting outcome is uncertain; do not resend automatically")
    # The window belongs to this business number and recipient, including archived
    # cases. Recheck the original inbound timestamp immediately before sending.
    window_open = await reply_window_open(session, conversation, recipient_scope=True)
    if not window_open and os.getenv("WEBSITE_GREETING_ENABLED", "false").lower() != "true":
        raise NeedsReview("No open reply window; website template approval is still pending")
    message.kind = "text" if window_open else "template"
    message.state = "sending"
    await session.commit()
    try:
        if window_open:
            message.provider_message_id = await send_approved_text(settings, conversation.wa_id, message.body)
        else:
            message.provider_message_id = await send_approved_template(
                settings, conversation.wa_id, job.payload["template"], job.payload["language"])
    except MetaSendError as exc:
        message.state = "failed" if exc.rejected else "review"
        await session.commit()
        raise NeedsReview(str(exc)) from exc
    message.state = "sent"  # Accepted by Meta, not proof of delivery.
    message.sent_at = datetime.now(timezone.utc)
    await session.commit()
