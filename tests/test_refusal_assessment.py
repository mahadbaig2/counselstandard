import asyncio
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from apps.api.db.init_db import init_db
from apps.api.db.models import Conversation, ConversationMessage, Enquiry, ProviderEvent, ProviderJob
from apps.api.db.session import AsyncSessionLocal
from apps.api.modules import refusal_assessment, refusal_inspection
from apps.api.modules.intake_service import process_one_event, NeedsReview
from tests.test_agent_architecture import configure, payload, signed_post
from tests.test_refusal_inspection import LETTER, REASON


@pytest.mark.parametrize("campaign", [False, True])
def test_general_upload_assessment_idempotency_and_takeover(monkeypatch, campaign):
    sender = "923" + str(uuid4().int)[:9]
    settings = configure(monkeypatch, agents=True, cpu_ocr=True, sender=sender)
    settings.agent_auto_reply_enabled = True
    settings.refusal_inspection_enabled = campaign
    settings.refusal_campaign_ad_ids = "123"
    mid = "wamid." + uuid4().hex
    data = payload(mid, kind="document", sender=sender)
    data["entry"][0]["changes"][0]["value"]["messages"][0]["timestamp"] = str(int(datetime.now(timezone.utc).timestamp()))
    async def analyse(*args):
        return [REASON]
    monkeypatch.setattr(refusal_inspection, "inspect_text", analyse)

    async def run():
        await init_db()
        assert signed_post(data).status_code == 200
        await process_one_event(settings, mid)
        async with AsyncSessionLocal() as db:
            conversation = await db.scalar(select(Conversation).where(Conversation.wa_id == sender))
            enquiry = await db.get(Enquiry, conversation.enquiry_id)
            event = await db.scalar(select(ProviderEvent).where(ProviderEvent.resource_id == mid))
            source = await db.scalar(select(ConversationMessage).where(ConversationMessage.provider_message_id == mid))
            source.state, source.body = "extracted", LETTER
            if campaign:
                conversation.intake_data = {"_campaign_verified": 1, "_campaign_active": True, "ad_source_id": "123", "_campaign_expires_at": "2099-01-01T00:00:00+00:00"}
            job = ProviderJob(job_key="assessment-test:" + mid, provider="agent",
                operation="assess_refusal_upload", enquiry_id=enquiry.id,
                payload={"conversation_id": conversation.id, "event_id": event.id, "truncated": True})
            db.add(job)
            await db.commit()
            with pytest.raises(NeedsReview, match="Complete readable"):
                await refusal_assessment.assess(db, job, enquiry, settings)
            job.payload = {**job.payload, "truncated": False}
            conversation.status = "human"
            await db.commit()
            with pytest.raises(NeedsReview, match="context changed"):
                await refusal_assessment.assess(db, job, enquiry, settings)
            conversation.status = "open"
            await db.commit()
            await refusal_assessment.assess(db, job, enquiry, settings)
            await refusal_assessment.assess(db, job, enquiry, settings)
            messages = (await db.scalars(select(ConversationMessage).where(
                ConversationMessage.conversation_id == conversation.id,
                ConversationMessage.actor_id == "agent:refusal"))).all()
            assert len(messages) == 1
            assert REASON in messages[0].body
            assert "not a decision about your legal options" in messages[0].body
            assert conversation.intake_data["refusal_assessment"]["source_message_id"] == source.id
            assert conversation.intake_data["has_refusal_letter"] == "yes"
            assert conversation.intake_data["refusal_reasons"] == REASON
            assert conversation.intake_data["refusal_assessment"]["delivery_state"] == "queued"
            enquiry.stage = "contact_in_progress"
            messages[0].state = "sent"
            await refusal_assessment.project_delivery(db, messages[0])
            assert enquiry.stage == "qualification_pending"
            assert conversation.intake_data["refusal_assessment"]["delivery_state"] == "sent"
            version = enquiry.version
            await refusal_assessment.project_delivery(db, messages[0])
            assert enquiry.version == version
            enquiry.stage = "meeting_booked"
            messages[0].state = "delivered"
            await refusal_assessment.project_delivery(db, messages[0])
            assert enquiry.stage == "meeting_booked"
            assert conversation.intake_data["refusal_assessment"]["delivery_state"] == "delivered"
            assert refusal_inspection.active_campaign(settings, conversation.intake_data) == campaign
            jobs = (await db.scalars(select(ProviderJob).where(ProviderJob.enquiry_id == enquiry.id))).all()
            assert not any(j.operation == "deliver_refusal_inspection" for j in jobs)
            assert sum(j.job_key == f"refusal-assessment-send:{event.id}" for j in jobs) == 1
            for queued in jobs:
                queued.state = "done"
            await db.commit()
    asyncio.run(run())

@pytest.mark.parametrize('mode', ['unreadable', 'unrelated', 'refusal'])
def test_document_routing_never_sends_internal_ocr_drafts(monkeypatch, mode):
    from apps.api.modules import document_ocr, meta_client
    from apps.api.modules.baidu_ocr import OCRFailure
    from apps.api.modules.intake_service import _run_job
    sender='923'+str(uuid4().int)[:9]
    settings=configure(monkeypatch,agents=True,cpu_ocr=True,sender=sender)
    settings.agent_auto_reply_enabled=True
    settings.sharepoint_whatsapp_sync_enabled=False
    mid='wamid.'+uuid4().hex
    async def download(*args):return b'%PDF-1.4 test'
    async def extract(*args):
        if mode=='unreadable':raise OCRFailure('Unreadable')
        return {'text':LETTER if mode=='refusal' else 'Employment rejection example', 'truncated':False}
    monkeypatch.setattr(meta_client,'download_media',download)
    monkeypatch.setattr(document_ocr,'extract_text',extract)
    async def verify():
        await init_db()
        assert signed_post(payload(mid,kind='document',sender=sender)).status_code==200
        await process_one_event(settings,mid)
        async with AsyncSessionLocal() as db:
            c=await db.scalar(select(Conversation).where(Conversation.wa_id==sender))
            c.intake_data={'country':'UK','service':'Visa refusal enquiry'}
            await db.commit()
            j=await db.scalar(select(ProviderJob).where(ProviderJob.enquiry_id==c.enquiry_id,ProviderJob.operation=='extract_media'))
            await _run_job(db,j,settings)
            await _run_job(db,j,settings)
            jobs=(await db.scalars(select(ProviderJob).where(ProviderJob.enquiry_id==c.enquiry_id))).all()
            assert not any(x.operation=='process_inbound' for x in jobs)
            assert sum(x.operation=='assess_refusal_upload' for x in jobs)==(1 if mode=='refusal' else 0)
            replies=(await db.scalars(select(ConversationMessage).where(ConversationMessage.conversation_id==c.id,ConversationMessage.direction=='outbound'))).all()
            assert len(replies)==(0 if mode=='refusal' else 1)
            if mode=='unreadable':assert "couldn't read" in replies[0].body
            if mode=='unrelated':assert 'does not appear' in replies[0].body
            for x in jobs:x.state='done'
            await db.commit()
    asyncio.run(verify())
