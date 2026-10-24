"""Staff inbox actions use the same durable, allowlisted outbound transport."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select

from apps.api.db.models import Conversation, ConversationMessage, ProviderEvent, ProviderJob
from apps.api.modules.crm_service import record_audit_event


async def queue_staff_reply(session, settings, user, conversation_id, body, request_id):
    body = body.strip()
    if not body:
        raise HTTPException(400, "Enter a message")
    stmt = select(Conversation).where(Conversation.id == conversation_id).with_for_update()
    conversation = await session.scalar(stmt)
    if not conversation or conversation.archived_at or not settings.whatsapp_record_allowed(conversation.is_test) or not conversation.enquiry_id:
        raise HTTPException(404, "Pilot conversation not found")
    if conversation.status != "human" or conversation.assigned_user_id != user.id:
        raise HTTPException(409, "Take over this conversation before replying")
    key = f"meta-staff:{conversation.id}:{request_id}"
    previous = await session.scalar(select(ProviderJob).where(ProviderJob.job_key == key))
    if previous:
        message = await session.get(ConversationMessage, previous.payload["message_id"])
        if message.actor_id != user.id or message.body != body:
            raise HTTPException(409, "This send request was already used for another message")
        return {"id": message.id, "state": message.state}
    if not settings.meta_outbound_enabled:
        raise HTTPException(503, "WhatsApp sending is disabled")
    if (not settings.whatsapp_recipient_allowed(conversation.wa_id) or
            conversation.phone_number_id != settings.whatsapp_pilot_phone_number_id):
        raise HTTPException(403, "Recipient is outside the approved pilot")
    if not await reply_window_open(session, conversation):
        raise HTTPException(409, "The 24-hour reply window has closed. Ask the contact to message again.")
    message = ConversationMessage(conversation_id=conversation.id, direction="outbound", kind="text",
                                  body=body, state="approved", actor_id=user.id)
    session.add(message)
    await session.flush()
    session.add(ProviderJob(job_key=key, provider="meta", operation="send_approved_text",
                           enquiry_id=conversation.enquiry_id,
                           payload={"message_id": message.id, "staff_reply": True, "staff_id": user.id}))
    conversation.updated_at = datetime.now(timezone.utc)
    await record_audit_event(session, user.id, user.name, "ui", "queue_staff_reply", "conversation",
                            conversation.id, None, {"message_id": message.id}, str(uuid4()))
    await session.commit()
    return {"id": message.id, "state": message.state}


async def reply_window_open(session, conversation, *, recipient_scope=False):
    # Use Meta's original timestamp: replaying a webhook cannot reopen the window.
    scope = (Conversation.phone_number_id == conversation.phone_number_id,
             Conversation.wa_id == conversation.wa_id) if recipient_scope else (Conversation.id == conversation.id,)
    payloads = (await session.execute(select(ProviderEvent.payload).join(
        ConversationMessage, ConversationMessage.provider_message_id == ProviderEvent.resource_id
    ).join(Conversation, Conversation.id == ConversationMessage.conversation_id).where(*scope,
            ConversationMessage.direction == "inbound", ProviderEvent.provider == "whatsapp"
    ).order_by(ConversationMessage.created_at.desc()).limit(20))).scalars().all()
    current = datetime.now(timezone.utc)
    for payload in payloads:
        try:
            stamp = datetime.fromtimestamp(float(payload["timestamp"]), timezone.utc)
            if current - timedelta(hours=24) < stamp <= current + timedelta(minutes=1):
                return True
        except (ValueError, TypeError, KeyError, OverflowError, OSError):
            continue
    return False


async def retry_message(session, settings, user, conversation_id, message_id, confirm_uncertain):
    conversation = await session.scalar(select(Conversation).where(Conversation.id == conversation_id).with_for_update())
    if not conversation or conversation.archived_at or not settings.whatsapp_record_allowed(conversation.is_test) or not conversation.enquiry_id:
        raise HTTPException(404, "Pilot conversation not found")
    if not settings.meta_outbound_enabled:
        raise HTTPException(503, "WhatsApp sending is disabled")
    if (not settings.whatsapp_recipient_allowed(conversation.wa_id) or
            conversation.phone_number_id != settings.whatsapp_pilot_phone_number_id):
        raise HTTPException(403, "Recipient is outside the approved pilot")
    message = await session.scalar(select(ConversationMessage).where(
        ConversationMessage.id == message_id, ConversationMessage.conversation_id == conversation.id).with_for_update())
    if not message or message.direction != "outbound":
        raise HTTPException(404, "Outbound message not found")
    if message.state not in {"failed", "review"} or message.provider_message_id:
        raise HTTPException(409, "This message cannot be retried")
    if message.state == "review" and not confirm_uncertain:
        raise HTTPException(409, "Delivery is uncertain. Confirm that you checked the chat before retrying.")
    if not await reply_window_open(session, conversation):
        raise HTTPException(409, "The 24-hour reply window has closed. Ask the contact to message again.")
    jobs = (await session.scalars(select(ProviderJob).where(
        ProviderJob.enquiry_id == conversation.enquiry_id,
        ProviderJob.operation.in_(["send_approved_text", "deliver_refusal_inspection"])).with_for_update())).all()
    matches = [j for j in jobs if j.payload.get("message_id") == message.id]
    if len(matches) != 1 or matches[0].state not in {"review", "failed", "blocked"}:
        raise HTTPException(409, "The send job is not available for retry")
    job = matches[0]
    if job.payload.get("staff_reply"):
        if conversation.status != "human" or conversation.assigned_user_id != job.payload.get("staff_id"):
            raise HTTPException(409, "Restore the original staff ownership before retrying")
    elif conversation.status != "open":
        raise HTTPException(409, "Return this conversation to the assistant before retrying")
    before = message.state
    message.state = "approved"
    job.state = "pending"
    job.claimed_at = job.completed_at = job.next_attempt_at = None
    job.last_error = None
    await record_audit_event(session, user.id, user.name, "ui", "retry_whatsapp_message", "conversation_message",
                            message.id, {"state": before}, {"state": "approved", "confirmed_uncertain": confirm_uncertain}, str(uuid4()))
    await session.commit()
    return {"id": message.id, "state": message.state}
