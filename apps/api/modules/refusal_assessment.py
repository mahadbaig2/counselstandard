"""Immediate, source-bound inspection for campaign and general refusal uploads."""
import re
import httpx
from sqlalchemy import select
from apps.api.db.models import Conversation, ConversationMessage, ProviderEvent


def is_refusal_letter(text: str) -> bool:
    return bool(re.search(r"UK Visas|United Kingdom|Home Office|UKVI|Immigration Rules", text, re.I)
                and re.search(r"refus", text, re.I))


async def assess(session, job, enquiry, settings):
    from apps.api.modules.intake_service import NeedsReview, _job, now
    from apps.api.modules.refusal_inspection import inspect_text
    from apps.api.modules.inbox_service import reply_window_open
    conversation = await session.get(Conversation, job.payload["conversation_id"])
    event = await session.get(ProviderEvent, job.payload["event_id"])
    if (not conversation or not event or conversation.enquiry_id != enquiry.id
            or conversation.status != "open" or not settings.agent_auto_reply_enabled
            or not settings.agent_routing_enabled
            or conversation.phone_number_id != settings.whatsapp_pilot_phone_number_id
            or not settings.whatsapp_recipient_allowed(conversation.wa_id)
            or conversation.archived_at):
        raise NeedsReview("Document assessment context changed; staff review required")
    if job.payload.get("assessment_message_id"):
        return
    source = await session.scalar(select(ConversationMessage).where(
        ConversationMessage.conversation_id == conversation.id,
        ConversationMessage.provider_message_id == event.resource_id))
    if (not source or source.state != "extracted" or job.payload.get("truncated")
            or not is_refusal_letter(source.body or "")):
        raise NeedsReview("Complete readable UK refusal letter required for assessment")
    if not await reply_window_open(session, conversation):
        raise NeedsReview("Document assessment needs an open WhatsApp reply window")
    try:
        reasons = await inspect_text(settings, source.body)
    except (ValueError, KeyError, IndexError, TypeError, httpx.HTTPError) as exc:
        from apps.api.modules.provider_clients import ProviderError
        raise ProviderError("Refusal assessment temporarily unavailable; retrying source verification") from exc
    data = conversation.intake_data or {}
    next_question = ("Would you like our team to discuss these points at your requested consultation?"
                     if data.get("meeting_requested") else
                     "When did you receive this decision?" if not data.get("refusal_date") else
                     "Would you like a consultation to discuss the letter and your supporting evidence?")
    body = ("*Initial assessment of your refusal letter*\n\n"
            "The letter gives these reasons:\n" + "\n".join(f"• {reason}" for reason in reasons)
            + "\n\nThe next step is to compare these concerns with the documents submitted in your application. "
              "This is a preliminary reading, not a decision about your legal options.\n\n" + next_question)
    reply = ConversationMessage(conversation_id=conversation.id, direction="outbound",
        kind="text", state="approved", actor_id="agent:refusal", body=body)
    session.add(reply)
    await session.flush()
    job.payload = {**job.payload, "assessment_message_id": reply.id}
    conversation.intake_data = {**(conversation.intake_data or {}),
        "country": "UK", "service": "Visa refusal enquiry",
        "has_refusal_letter": "yes", "decision_received": "yes",
        "refusal_reasons": "\n".join(reasons),
        "_awaiting": "meeting_confirmation" if data.get("meeting_requested") else "refusal_date" if not data.get("refusal_date") else "next_step",
        "refusal_assessment": {"source_message_id": source.id, "reasons": reasons,
                               "message_id": reply.id, "delivery_state": "queued",
                               "status": "Preliminary document reading; professional review pending"}}
    enquiry.extracted_summary = "Preliminary refusal letter reading:\n" + "\n".join(reasons)
    if enquiry.stage in {"new", "contact_in_progress", "qualification_pending"}:
        enquiry.next_action = ("Confirm requested consultation availability and review refusal evidence"
                               if data.get("meeting_requested") else
                               "Confirm decision receipt date and offer a consultation on the refusal evidence")
        enquiry.next_action_due = now()
    enquiry.version += 1
    _job(session, f"refusal-assessment-send:{event.id}", "meta", "send_approved_text",
         enquiry.id, {"message_id": reply.id, "automatic": True, "sources": []})
    _job(session, f"refusal-assessment-sync:{event.id}", "asana", "sync_intake_summary",
         enquiry.id, {})
    await session.commit()


async def project_delivery(session, message):
    """Project actual transport state; never treat a queued reply as delivered."""
    from apps.api.db.models import Enquiry
    from apps.api.modules.asana_lifecycle import queue_lifecycle
    conversation = await session.get(Conversation, message.conversation_id)
    if not conversation or conversation.archived_at:
        return
    data = conversation.intake_data or {}
    assessment = data.get("refusal_assessment") or {}
    if assessment.get("message_id") != message.id or assessment.get("delivery_state") == message.state:
        return
    conversation.intake_data = {**data, "refusal_assessment": {**assessment, "delivery_state": message.state}}
    enquiry = await session.get(Enquiry, conversation.enquiry_id)
    if not enquiry or enquiry.archived_at:
        return
    before_stage = enquiry.stage
    if message.state in {"sent", "delivered", "read"} and enquiry.stage in {"new", "contact_in_progress"}:
        enquiry.stage = "qualification_pending"
    enquiry.version += 1
    from apps.api.modules.crm_service import record_audit_event
    await record_audit_event(session, "agent:refusal", "Refusal assistant", "api",
        "refusal_assessment_delivery", "enquiry", enquiry.id,
        {"stage": before_stage, "delivery_state": assessment.get("delivery_state")},
        {"stage": enquiry.stage, "delivery_state": message.state, "message_id": message.id}, message.id)
    await queue_lifecycle(session, enquiry)
