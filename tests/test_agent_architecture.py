"""Synthetic checks for the new disabled-by-default agent pipeline."""

import asyncio
import hashlib
import hmac
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from langgraph.checkpoint.memory import InMemorySaver

from apps.api.core.config import load_settings
from apps.api.db.init_db import init_db
from apps.api.db.models import AgentApproval, AgentRun, AuditEvent, Conversation, ConversationMessage, ProviderEvent, ProviderJob
from apps.api.db.session import AsyncSessionLocal
from apps.api.main import app
from apps.api.modules import agent_graph, baidu_ocr
from apps.api.modules.agent_checkpoint import checkpoint_url
from apps.api.modules.intake_service import process_one_event, process_one_job
from apps.api.modules.meta_client import MetaSendError, send_approved_text
from apps.api.modules import meta_client

client = TestClient(app)
ROUTE = "/api/integrations/meta/whatsapp/webhook"
SECRET = "synthetic-meta-secret"
PHONE = "788545871008094"
SENDER = "923000000111"


def configure(monkeypatch, agents=False, ocr=False, cpu_ocr=False, sender=SENDER):
    monkeypatch.setenv("PROVIDER_SYNC_ENABLED", "true")
    monkeypatch.setenv("COMPOSIO_API_KEY", "synthetic-composio")
    monkeypatch.setenv("COMPOSIO_ASANA_ACCOUNT_ID", "synthetic-asana")
    monkeypatch.setenv("COMPOSIO_SHAREPOINT_ACCOUNT_ID", "synthetic-sharepoint")
    monkeypatch.setenv("META_WEBHOOK_APP_SECRET", SECRET)
    monkeypatch.setenv("WHATSAPP_PILOT_PHONE_NUMBER_ID", PHONE)
    monkeypatch.setenv("WHATSAPP_PILOT_SENDER_WA_ID", sender)
    monkeypatch.setenv("ASANA_INTAKE_OWNER_ID", "usr-test-staff-001")
    monkeypatch.setenv("INTAKE_FIRST_CONTACT_MINUTES", "10")
    monkeypatch.setenv("AGENT_CONTROL_ENABLED", "true")
    monkeypatch.setenv("AGENT_ROUTING_ENABLED", "true" if agents else "false")
    monkeypatch.setenv("BAIDU_OCR_ENABLED", "true" if ocr else "false")
    monkeypatch.setenv("CPU_OCR_ENABLED", "true" if cpu_ocr else "false")
    if agents:
        monkeypatch.setenv("AI_MODEL_API_URL", "https://example.test/v1/chat/completions")
        monkeypatch.setenv("AI_MODEL_API_KEY", "synthetic-ai-key")
        monkeypatch.setenv("AI_MODEL_NAME", "synthetic-model")
    if ocr:
        monkeypatch.setenv("BAIDU_OCR_WORKER_URL", "https://ocr.example.test")
        monkeypatch.setenv("BAIDU_OCR_WORKER_TOKEN", "synthetic-ocr-key")
    return load_settings()


def signed_post(payload):
    body = json.dumps(payload).encode()
    signature = hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    return client.post(ROUTE, content=body, headers={"X-Hub-Signature-256": f"sha256={signature}"})


def payload(message_id, kind="text", sender=SENDER):
    message = {"id": message_id, "from": sender, "type": kind, "timestamp": "1792130000"}
    if kind == "text":
        message["text"] = {"body": "Synthetic refusal enquiry"}
    else:
        message[kind] = {"id": "123456789", "mime_type": "application/pdf" if kind == "document" else "image/png"}
    return {"object": "whatsapp_business_account", "entry": [{"changes": [{"field": "messages", "value": {
        "metadata": {"phone_number_id": PHONE}, "contacts": [{"wa_id": sender, "profile": {"name": "Pilot Contact"}}],
        "messages": [message],
    }}]}]}


def test_agent_configuration_fails_closed():
    with pytest.raises(ValueError, match="AI model endpoint"):
        load_settings({"ENVIRONMENT": "test", "SECRET_KEY": "x" * 32,
                       "MCP_AUTH_TOKEN": "y" * 32, "AGENT_ROUTING_ENABLED": "true"})


def test_langgraph_routes_to_refusal_and_supervisor(monkeypatch):
    settings = configure(monkeypatch, agents=True)

    async def fake_draft(state, _settings):
        assert state["specialist"] == "refusal"
        return {"draft": "Internal draft for lawyer review."}

    monkeypatch.setattr(agent_graph, "draft_with_model", fake_draft)
    result = asyncio.run(agent_graph.build_graph(settings).ainvoke({"text": "My visa was refused"}))
    assert result["specialist"] == "refusal"
    assert result["requires_approval"] is True
    assert result["draft"] == "Internal draft for lawyer review."


def test_graph_keeps_conversation_thread_state(monkeypatch):
    settings = configure(monkeypatch, agents=True)

    async def fake_draft(state, _settings):
        return {"draft": f"Reviewed: {state['text']}"}

    monkeypatch.setattr(agent_graph, "draft_with_model", fake_draft)

    async def verify():
        graph = agent_graph.build_graph(settings, InMemorySaver())
        config = {"configurable": {"thread_id": "synthetic-conversation"}}
        await graph.ainvoke({"text": "Visa refused"}, config=config)
        await graph.ainvoke({"text": "Follow up meeting"}, config=config)
        state = await graph.aget_state(config)
        assert state.values["text"] == "Follow up meeting"
        assert state.values["specialist"] == "crm"
        assert state.values["draft"] == "Reviewed: Follow up meeting"

    asyncio.run(verify())


@pytest.mark.parametrize("text,specialist", [
    ("Hello, I need help", "reception"), ("My visa was refused", "refusal"),
    ("Book an appointment", "crm"), ("What is your service?", "knowledge"),
    ("Please check my case status", "casework"),
])
def test_every_specialist_routes_through_supervision(monkeypatch, text, specialist):
    settings = configure(monkeypatch, agents=True)

    async def fake_draft(state, _settings):
        return {"draft": "Internal draft by " + state["specialist"]}

    monkeypatch.setattr(agent_graph, "draft_with_model", fake_draft)

    async def verify():
        graph = agent_graph.build_graph(settings)
        steps = [step async for step in graph.astream({"text": text}, stream_mode="updates")]
        assert [next(iter(step)) for step in steps] == ["route", specialist, "supervisor"]
        assert steps[-1]["supervisor"]["requires_approval"] is True

    asyncio.run(verify())


def test_checkpoint_connection_uses_private_schema_and_verified_tls():
    settings = load_settings({"ENVIRONMENT": "staging", "SECRET_KEY": "x" * 32,
        "MCP_AUTH_TOKEN": "y" * 32,
        "DATABASE_URL": "postgresql+asyncpg://user:secret@db.example.test:5432/crm?sslmode=require"})
    uri = checkpoint_url(settings)
    assert "search_path" not in uri
    assert "verify-full" in uri


def test_inbound_creates_conversation_and_approval_without_sending(monkeypatch):
    asyncio.run(init_db())
    settings = configure(monkeypatch, agents=True)
    message_id = "wamid." + uuid4().hex
    assert signed_post(payload(message_id)).json() == {"accepted": 1}
    assert asyncio.run(process_one_event(settings))

    async def fake_draft(state, _settings):
        return {"draft": "Please allow a member of staff to review this."}

    monkeypatch.setattr(agent_graph, "draft_with_model", fake_draft)
    assert asyncio.run(process_one_job(settings))
    followup_id = "wamid." + uuid4().hex
    assert signed_post(payload(followup_id)).json() == {"accepted": 1}
    assert asyncio.run(process_one_event(settings))

    async def verify():
        async with AsyncSessionLocal() as session:
            conversation = (await session.execute(select(Conversation).where(Conversation.wa_id == SENDER))).scalars().one()
            messages = (await session.execute(select(ConversationMessage).where(
                ConversationMessage.conversation_id == conversation.id))).scalars().all()
            assert len(messages) == 2 and all(item.direction == "inbound" for item in messages)
            run = (await session.execute(select(AgentRun).where(
                AgentRun.conversation_id == conversation.id))).scalars().one()
            assert run.specialist == "refusal" and run.state == "awaiting_approval"
            approval = (await session.execute(select(AgentApproval).where(
                AgentApproval.run_id == run.id))).scalars().one()
            assert approval.state == "pending"
            # Keep this shared test database free of queued synthetic work for
            # the independent provider-sync tests that run later.
            queued = (await session.execute(select(ProviderJob).where(
                ProviderJob.provider == "agent", ProviderJob.enquiry_id == conversation.enquiry_id,
                ProviderJob.state == "pending"))).scalars().all()
            for job in queued:
                job.state = "done"
            await session.commit()
    asyncio.run(verify())


def test_media_is_queued_for_ocr_and_outbound_is_disabled(monkeypatch):
    asyncio.run(init_db())
    other_sender = "923" + str(uuid4().int)[:9]
    settings = configure(monkeypatch, ocr=True, sender=other_sender)
    message_id = "wamid." + uuid4().hex
    assert signed_post(payload(message_id, "document", other_sender)).json() == {"accepted": 1}
    assert asyncio.run(process_one_event(settings))

    async def verify():
        async with AsyncSessionLocal() as session:
            job = (await session.execute(select(ProviderJob).where(ProviderJob.provider == "ocr"))).scalars().one()
            assert job.operation == "extract_media" and job.state == "pending"
            event = (await session.execute(select(ProviderEvent).where(
                ProviderEvent.resource_id == message_id))).scalars().one()
            assert event.payload["mime_type"] == "application/pdf"
            job.state = "done"
            await session.commit()
        with pytest.raises(MetaSendError):
            await send_approved_text(settings, other_sender, "Synthetic test reply")
    asyncio.run(verify())


def test_media_is_queued_for_free_cpu_ocr(monkeypatch):
    asyncio.run(init_db())
    sender = "923" + str(uuid4().int)[:9]
    settings = configure(monkeypatch, cpu_ocr=True, sender=sender)
    message_id = "wamid." + uuid4().hex
    assert signed_post(payload(message_id, "document", sender)).json() == {"accepted": 1}
    assert asyncio.run(process_one_event(settings))

    async def verify():
        async with AsyncSessionLocal() as session:
            job = (await session.execute(select(ProviderJob).where(
                ProviderJob.provider == "ocr", ProviderJob.state == "pending"))).scalars().one()
            assert job.operation == "extract_media"
            job.state = "done"
            await session.commit()
    asyncio.run(verify())


def test_management_rejection_is_audited_without_sending(monkeypatch):
    asyncio.run(init_db())
    sender = "923" + str(uuid4().int)[:9]
    settings = configure(monkeypatch, agents=True, sender=sender)
    message_id = "wamid." + uuid4().hex
    assert signed_post(payload(message_id, sender=sender)).json() == {"accepted": 1}
    assert asyncio.run(process_one_event(settings))

    async def fake_draft(_state, _settings):
        return {"draft": "Synthetic internal draft."}

    monkeypatch.setattr(agent_graph, "draft_with_model", fake_draft)
    assert asyncio.run(process_one_job(settings))

    async def approval_id():
        async with AsyncSessionLocal() as session:
            event = (await session.execute(select(ProviderEvent).where(
                ProviderEvent.resource_id == message_id))).scalars().one()
            run = (await session.execute(select(AgentRun).where(
                AgentRun.source_event_id == event.id))).scalars().one()
            row = (await session.execute(select(AgentApproval).where(
                AgentApproval.run_id == run.id))).scalars().one()
            return row.id, run.id

    approval, run_id = asyncio.run(approval_id())
    url = f"/api/agent-control/approvals/{approval}/decision"
    assert client.post(url, headers={"X-User-Id": "usr-test-staff-001"},
                       json={"approved": False}).status_code == 403
    response = client.post(url, headers={"X-User-Id": "usr-test-manager-001"},
                           json={"approved": False})
    assert response.status_code == 200 and response.json()["state"] == "rejected"
    assert client.post(url, headers={"X-User-Id": "usr-test-manager-001"},
                       json={"approved": False}).status_code == 409

    async def verify():
        async with AsyncSessionLocal() as session:
            run = await session.get(AgentRun, run_id)
            assert run.state == "rejected"
            audits = (await session.execute(select(AuditEvent).where(
                AuditEvent.operation == "decide_agent_draft",
                AuditEvent.entity_id == approval))).scalars().all()
            assert len(audits) == 1
            jobs = (await session.execute(select(ProviderJob).where(
                ProviderJob.provider == "meta", ProviderJob.operation == "send_approved_text",
                ProviderJob.job_key == f"meta-approved:{approval}"))).scalars().all()
            assert jobs == []
    asyncio.run(verify())


def test_baidu_ocr_rejects_unconfigured_and_invalid_pdf(monkeypatch):
    settings = configure(monkeypatch, ocr=True)
    with pytest.raises(baidu_ocr.OCRFailure, match="PDF signature"):
        asyncio.run(baidu_ocr.extract_text(settings, b"not a PDF", "application/pdf"))
    with pytest.raises(baidu_ocr.OCRFailure, match="Unsupported"):
        asyncio.run(baidu_ocr.extract_text(settings, b"data", "text/plain"))


def test_unlimited_ocr_calls_isolated_worker(monkeypatch):
    settings = configure(monkeypatch, ocr=True)
    requests = []

    class Response:
        def raise_for_status(self): pass
        def json(self): return {"text": "Synthetic page 1", "pages": [{"page": 1, "lines": ["Synthetic page 1"]}], "truncated": False}

    class Client:
        def __init__(self, **_kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *_args): pass
        async def post(self, url, **kwargs):
            requests.append((url, kwargs))
            return Response()

    monkeypatch.setattr(baidu_ocr.httpx, "AsyncClient", Client)
    result = asyncio.run(baidu_ocr.extract_text(settings, b"%PDF-synthetic", "application/pdf"))
    assert requests[0][0] == "https://ocr.example.test/extract"
    assert requests[0][1]["headers"] == {"Authorization": "Bearer synthetic-ocr-key"}
    assert requests[0][1]["json"]["max_pages"] == 5
    assert result["text"] == "Synthetic page 1"
    assert result["truncated"] is False


def test_direct_meta_outbound_is_recipient_bound(monkeypatch):
    configure(monkeypatch)
    monkeypatch.setenv("META_OUTBOUND_ENABLED", "true")
    monkeypatch.setenv("META_ACCESS_TOKEN", "synthetic-meta-token")
    monkeypatch.setenv("META_GRAPH_API_VERSION", "v23.0")
    settings = load_settings()
    calls = []

    class Response:
        def raise_for_status(self): pass
        def json(self): return {"messages": [{"id": "wamid.synthetic-send"}]}

    class Client:
        def __init__(self, **_kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *_args): pass
        async def post(self, url, **kwargs):
            calls.append((url, kwargs["json"]["to"]))
            return Response()

    monkeypatch.setattr(meta_client.httpx, "AsyncClient", Client)

    async def verify():
        with pytest.raises(MetaSendError):
            await send_approved_text(settings, "923000000000", "Wrong recipient")
        assert await send_approved_text(settings, SENDER, "Approved synthetic message") == "wamid.synthetic-send"
    asyncio.run(verify())
    assert calls == [(f"https://graph.facebook.com/v23.0/{PHONE}/messages", SENDER)]


def test_legal_draft_review_never_queues_outbound(monkeypatch):
    asyncio.run(init_db())
    settings = configure(monkeypatch, agents=True, sender="923" + str(uuid4().int)[:9])
    message_id = "wamid." + uuid4().hex
    body = payload(message_id, sender=settings.whatsapp_pilot_sender_wa_id)
    assert signed_post(body).status_code == 200
    assert asyncio.run(process_one_event(settings))

    async def fake_draft(state, _settings):
        return {"draft": "Internal refusal facts for lawyer review only."}

    monkeypatch.setattr(agent_graph, "draft_with_model", fake_draft)
    assert asyncio.run(process_one_job(settings))

    async def find_approval():
        async with AsyncSessionLocal() as session:
            event = (await session.execute(select(ProviderEvent).where(ProviderEvent.resource_id == message_id))).scalars().one()
            run = (await session.execute(select(AgentRun).where(AgentRun.source_event_id == event.id))).scalars().one()
            approval = (await session.execute(select(AgentApproval).where(AgentApproval.run_id == run.id))).scalars().one()
            assert approval.kind == "internal_review"
            return approval.id, run.id

    approval_id, run_id = asyncio.run(find_approval())
    response = client.post(f"/api/agent-control/approvals/{approval_id}/decision",
                           headers={"X-User-Id": "usr-test-manager-001"}, json={"approved": True})
    assert response.status_code == 200

    async def verify():
        async with AsyncSessionLocal() as session:
            assert (await session.get(AgentRun, run_id)).state == "reviewed"
            jobs = (await session.execute(select(ProviderJob).where(ProviderJob.job_key == f"meta-approved:{approval_id}"))).scalars().all()
            assert jobs == []
    asyncio.run(verify())
