"""Explicit customer-facing approval messages, queued with the CRM transaction."""
from sqlalchemy import select
from apps.api.db.models import Conversation, ConversationMessage, ProviderJob
from apps.api.modules.crm_service import ValidationError
from apps.api.modules.inbox_service import reply_window_open


async def queue_proposal_notification(session, settings, enquiry, actor_id, body):
    body = body.strip()
    if not body or len(body) > 4000:
        raise ValidationError("Enter a customer proposal message of 1–4000 characters.")
    conversations = (await session.scalars(select(Conversation).where(
        Conversation.enquiry_id == enquiry.id, Conversation.archived_at.is_(None),
        Conversation.status.in_(["open", "human"])
    ).with_for_update())).all()
    if len(conversations) != 1:
        raise ValidationError("A single active WhatsApp conversation is required to send the proposal.")
    conversation = conversations[0]
    if (not settings.meta_outbound_enabled or
            not settings.whatsapp_record_allowed(conversation.is_test) or
            not settings.whatsapp_recipient_allowed(conversation.wa_id) or
            conversation.phone_number_id != settings.whatsapp_pilot_phone_number_id):
        raise ValidationError("WhatsApp sending is not enabled for this recipient.")
    if not await reply_window_open(session, conversation):
        raise ValidationError("The WhatsApp reply window is closed. Request a new incoming message before sending.")
    key = f"proposal-approved:{enquiry.id}:{enquiry.version}"
    if await session.scalar(select(ProviderJob).where(ProviderJob.job_key == key)):
        return
    message = ConversationMessage(conversation_id=conversation.id, direction="outbound",
                                  kind="text", body=body, state="approved", actor_id=actor_id)
    session.add(message)
    await session.flush()
    session.add(ProviderJob(job_key=key, provider="meta", operation="send_approved_text",
                           enquiry_id=enquiry.id, payload={"message_id": message.id,
                           "proposal_notification": True,
                           "approved_decision": enquiry.management_decision}))
