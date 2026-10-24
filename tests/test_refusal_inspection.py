import asyncio
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pypdfium2
import pytest
from sqlalchemy import select

from apps.api.db.init_db import init_db
from apps.api.db.models import Conversation, ConversationMessage, Enquiry, ProviderEvent, ProviderJob
from apps.api.db.session import AsyncSessionLocal
from apps.api.modules import refusal_inspection as inspection, meta_client
from apps.api.modules.intake_service import process_one_event, _run_job, NeedsReview
from tests.test_agent_architecture import configure, payload, signed_post

REASON = "I am not satisfied that the evidence demonstrates the source of the funds in your bank account."
LETTER = "UK Visas and Immigration. Your application for a United Kingdom visit visa has been refused. Reasons for refusal: " + REASON + " You have stated that you intend to visit for two weeks."


def test_campaign_attribution_is_explicit(monkeypatch):
    settings = configure(monkeypatch)
    settings.refusal_inspection_enabled = True
    settings.refusal_campaign_ad_ids = "123,456"
    assert inspection.campaign_fields(settings, {"body": "I need more info"}, {}) == {}
    assert inspection.campaign_fields(settings, {"body": "I need more info", "referral": {"source_type": "ad", "source_id": "123"}}, {})["country"] == "UK"
    assert inspection.campaign_fields(settings, {"body": "I need more info", "referral": {"source_type": "ad", "source_id": "999"}}, {}) == {}
    assert inspection.campaign_fields(settings, {"body": "my UK visa was refused"}, {}) == {}
    assert inspection.campaign_fields(settings, {"body": "Attachment received"}, {"country": "UK", "service": "Visa refusal enquiry", "campaign": "uk_refusal"}) == {}


def test_report_is_readable_single_page_and_escaped():
    content = inspection.render_report("TEST-REFUSAL", [REASON, "This & that <tag> is treated as quoted evidence rather than markup."])
    pdf = pypdfium2.PdfDocument(content)
    assert len(pdf) == 1
    page = pdf[0]
    textpage = page.get_textpage()
    text = textpage.get_text_bounded()
    assert "preliminary refusal inspection" in text and "Not a legal opinion" in text
    assert "<tag>" in text
    textpage.close(); page.close(); pdf.close()


def test_parent_campaign_lookup_requires_verified_membership(monkeypatch):
    settings = configure(monkeypatch)
    settings.refusal_inspection_enabled = True
    settings.refusal_campaign_ids = "456"
    settings.meta_marketing_access_token = "synthetic-ads-token"
    parent = {"id": "123", "campaign_id": "456"}
    class Response:
        def raise_for_status(self): pass
        def json(self): return parent
    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def get(self, *args, **kwargs): return Response()
    monkeypatch.setattr(inspection.httpx, "AsyncClient", Client)
    message = {"referral": {"source_id": "123", "source_type": "ad"}}
    assert asyncio.run(inspection.resolve_campaign(settings, message))["ad_campaign_id"] == "456"
    parent["campaign_id"] = "999"
    assert asyncio.run(inspection.resolve_campaign(settings, message)) == {}
    settings.meta_marketing_access_token = None
    assert asyncio.run(inspection.resolve_campaign(settings, message)) == {}


def test_analyser_rejects_fabricated_evidence(monkeypatch):
    import json
    settings = configure(monkeypatch, agents=True)
    class Response:
        def raise_for_status(self): pass
        def json(self): return {"choices": [{"message": {"content": json.dumps({"reasons": ["You are guaranteed to win an appeal with our company."]})}}]}
    class Client:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, *args, **kwargs): return Response()
    monkeypatch.setattr(inspection.httpx, "AsyncClient", Client)
    with pytest.raises(ValueError, match="verified"):
        asyncio.run(inspection.inspect_text(settings, LETTER))


def test_durable_hour_batch_takeover_and_send_idempotency(monkeypatch):
    asyncio.run(init_db())
    sender = "923" + str(uuid4().int)[:9]
    settings = configure(monkeypatch, cpu_ocr=True, sender=sender)
    settings.refusal_inspection_enabled = True
    settings.agent_auto_reply_enabled = True
    settings.meta_outbound_enabled = True
    settings.refusal_campaign_ad_ids = "123"
    # Persist referral through the signed webhook, rather than injecting CRM state.
    first = "wamid." + uuid4().hex
    data = payload(first, kind="document", sender=sender)
    inbound = data["entry"][0]["changes"][0]["value"]["messages"][0]
    inbound["referral"] = {"source_id": "123", "source_type": "ad"}
    inbound["timestamp"] = str(int(datetime.now(timezone.utc).timestamp()))
    assert signed_post(data).status_code == 200
    asyncio.run(process_one_event(settings, first))
    second = "wamid." + uuid4().hex
    data2 = payload(second, kind="image", sender=sender)
    data2["entry"][0]["changes"][0]["value"]["messages"][0]["timestamp"] = inbound["timestamp"]
    assert signed_post(data2).status_code == 200
    asyncio.run(process_one_event(settings, second))
    sends = []
    async def analyse(*args): return [REASON]
    async def upload(*args): return "123456"
    async def send(*args): sends.append(args); return "wamid.report-test"
    monkeypatch.setattr(inspection, "inspect_text", analyse)
    monkeypatch.setattr(meta_client, "upload_pdf", upload)
    monkeypatch.setattr(meta_client, "send_document", send)
    async def verify():
        async with AsyncSessionLocal() as db:
            conversation = await db.scalar(select(Conversation).where(Conversation.wa_id == sender))
            enquiry = await db.get(Enquiry, conversation.enquiry_id)
            jobs = (await db.scalars(select(ProviderJob).where(ProviderJob.enquiry_id == enquiry.id, ProviderJob.operation == "deliver_refusal_inspection"))).all()
            assert len(jobs) == 1
            job = jobs[0]
            assert len(job.payload["event_ids"]) == 2
            event = await db.get(ProviderEvent, job.payload["event_ids"][0])
            assert (job.next_attempt_at.replace(tzinfo=timezone.utc) - event.created_at.replace(tzinfo=timezone.utc)).total_seconds() == 0
            from apps.api.modules.provider_clients import ProviderError
            with pytest.raises(ProviderError, match="Waiting for document extraction"):
                await _run_job(db, job, settings)
            for mid in (first, second):
                message = await db.scalar(select(ConversationMessage).where(ConversationMessage.provider_message_id == mid))
                message.state, message.body = "extracted", LETTER
            conversation.status = "human"
            await db.commit()
            with pytest.raises(NeedsReview, match="paused"):
                await _run_job(db, job, settings)
            conversation.status = "open"
            await db.commit()
            await _run_job(db, job, settings)
            await _run_job(db, job, settings)
            assert len(sends) == 1
            assert conversation.intake_data["inspection_status"] == "Inspection sent"
            assert job.payload["pdf_base64"] and job.payload["pdf_sha256"]
            # Do not leave mocked jobs for unrelated queue tests.
            for queued in (await db.scalars(select(ProviderJob).where(ProviderJob.enquiry_id == enquiry.id))).all():
                queued.state = "done"
            await db.commit()
    asyncio.run(verify())


def test_campaign_never_adopts_general_or_existing_chats(monkeypatch):
    asyncio.run(init_db())
    async def scenario(initial_ad=False, later_ad=False, topic_change=False):
        sender = "923" + str(uuid4().int)[:9]
        settings = configure(monkeypatch, cpu_ocr=True, sender=sender)
        settings.refusal_inspection_enabled = True
        settings.refusal_campaign_ad_ids = "123"
        async def receive(body, kind="text", ad=False):
            mid = "wamid." + uuid4().hex
            data = payload(mid, kind=kind, sender=sender)
            message = data["entry"][0]["changes"][0]["value"]["messages"][0]
            if kind == "text": message["text"]["body"] = body
            if ad: message["referral"] = {"source_id": "123", "source_type": "ad"}
            assert signed_post(data).status_code == 200
            await process_one_event(settings, mid)
        await receive("my UK visa was refused", ad=initial_ad)
        if later_ad: await receive("I need more info", ad=True)
        if topic_change: await receive("A different question: I need help with a property dispute")
        await receive("", kind="document")
        async with AsyncSessionLocal() as db:
            conversation = await db.scalar(select(Conversation).where(Conversation.wa_id == sender))
            jobs = (await db.scalars(select(ProviderJob).where(ProviderJob.enquiry_id == conversation.enquiry_id))).all()
            reports = [j for j in jobs if j.operation == "deliver_refusal_inspection"]
            assert len(reports) == (1 if initial_ad and not topic_change else 0)
            if not reports:
                assert not inspection.active_campaign(settings, conversation.intake_data)
            for job in jobs: job.state = "done"
            await db.commit()
    for args in ({}, {"later_ad": True}, {"initial_ad": True}, {"initial_ad": True, "topic_change": True}):
        asyncio.run(scenario(**args))


def test_legacy_and_expired_campaign_flags_are_inactive(monkeypatch):
    settings = configure(monkeypatch)
    settings.refusal_inspection_enabled = True
    settings.refusal_campaign_ad_ids = "123"
    assert not inspection.active_campaign(settings, {"campaign": "uk_refusal", "ad_source_id": "123"})
    data = {"_campaign_verified": 1, "_campaign_active": True, "ad_source_id": "123", "_campaign_expires_at": (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()}
    assert not inspection.active_campaign(settings, data)
