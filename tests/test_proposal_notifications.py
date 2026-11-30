import asyncio
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select
from apps.api.db.init_db import init_db
from apps.api.db.models import Conversation, ConversationMessage, Enquiry, ProviderJob
from apps.api.db.session import AsyncSessionLocal
from apps.api.modules.proposal_notifications import queue_proposal_notification
from apps.api.modules.crm_service import ValidationError
from apps.api.modules.intake_service import process_one_event, _run_job, NeedsReview
from tests.test_agent_architecture import configure, payload, signed_post


def test_explicit_proposal_is_durable_deduplicated_and_rechecks_approval(monkeypatch):
    asyncio.run(init_db())
    sender = "923" + str(uuid4().int)[:9]
    settings = configure(monkeypatch, sender=sender)
    settings.meta_outbound_enabled = True
    mid = "wamid." + uuid4().hex
    event = payload(mid, sender=sender)
    event["entry"][0]["changes"][0]["value"]["messages"][0]["timestamp"] = str(int(datetime.now(timezone.utc).timestamp()))
    assert signed_post(event).status_code == 200
    asyncio.run(process_one_event(settings, mid))

    async def check():
        async with AsyncSessionLocal() as db:
            conversation = await db.scalar(select(Conversation).where(Conversation.wa_id == sender))
            enquiry = await db.get(Enquiry, conversation.enquiry_id)
            enquiry.stage = "decision_engagement"
            enquiry.decision_outcome = "approved"
            enquiry.management_decision = "Internal notes: never send these"
            with pytest.raises(ValidationError, match="1–4000"):
                await queue_proposal_notification(db, settings, enquiry, "usr-test-manager-001", " ")
            await queue_proposal_notification(db, settings, enquiry, "usr-test-manager-001", "Customer proposal")
            await queue_proposal_notification(db, settings, enquiry, "usr-test-manager-001", "Customer proposal")
            await db.flush()
            jobs = (await db.scalars(select(ProviderJob).where(ProviderJob.job_key.like(f"proposal-approved:{enquiry.id}:%")))).all()
            assert len(jobs) == 1
            message = await db.get(ConversationMessage, jobs[0].payload["message_id"])
            assert message.body == "Customer proposal"
            enquiry.decision_outcome = "declined"
            with pytest.raises(NeedsReview, match="approval changed"):
                await _run_job(db, jobs[0], settings)
            await db.rollback()
    asyncio.run(check())
