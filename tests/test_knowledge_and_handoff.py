"""Synthetic approval and takeover controls for the agent pilot."""

import asyncio
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from apps.api.db.init_db import init_db
from apps.api.db.models import AgentApproval, AgentRun, Conversation, ProviderJob
from apps.api.db.session import AsyncSessionLocal
from apps.api.main import app
from apps.api.modules import knowledge_service
from apps.api.modules.provider_clients import ProviderError, SharePointClient
from apps.api.modules.intake_service import process_one_event
from tests.test_agent_architecture import configure, payload, signed_post

client = TestClient(app)
MANAGER = {"X-User-Id": "usr-test-manager-001"}
STAFF = {"X-User-Id": "usr-test-staff-001"}


def test_sharepoint_download_reference_is_not_treated_as_knowledge(monkeypatch):
    async def download(_client, _slug, _arguments):
        return {"content": "https://example.invalid/temporary-download"}

    monkeypatch.setattr("apps.api.modules.provider_clients.ComposioClient.execute", download)
    reader = SharePointClient("key", "account", "site", "")
    try:
        asyncio.run(reader.read_approved_text("/sites/site/Shared Documents/guide.md"))
    except ProviderError as exc:
        assert not exc.retryable
    else:
        raise AssertionError("A download URL must not become approved knowledge")


def test_sharepoint_knowledge_requires_management_approval(monkeypatch):
    asyncio.run(init_db())
    path = "/sites/Masterdraft/Shared Documents/Approved/" + uuid4().hex + ".md"
    monkeypatch.setenv("KNOWLEDGE_SHAREPOINT_PATHS", '["' + path + '"]')
    configure(monkeypatch)
    source = {"text": "Our approved consultation service includes an initial meeting."}

    class FakeSharePoint:
        def __init__(self, *_args): pass
        async def read_approved_text(self, requested):
            assert requested == path
            return source["text"]

    monkeypatch.setattr(knowledge_service, "SharePointClient", FakeSharePoint)
    url = "/api/agent-control/knowledge/sync"
    assert client.post(url, headers=STAFF, json={"path": path}).status_code == 403
    response = client.post(url, headers=MANAGER, json={"path": path})
    assert response.status_code == 200 and response.json()["state"] == "draft"
    knowledge_id = response.json()["id"]

    async def relevant():
        async with AsyncSessionLocal() as session:
            return await knowledge_service.relevant_approved_text(session, "consultation meeting")

    assert asyncio.run(relevant()) == []
    decision = client.post(f"/api/agent-control/knowledge/{knowledge_id}/decision",
                           headers=MANAGER, json={"approved": True})
    assert decision.status_code == 200 and decision.json()["state"] == "approved"
    assert path in asyncio.run(relevant())[0]

    source["text"] = "Revised approved service terms require another review."
    response = client.post(url, headers=MANAGER, json={"path": path})
    assert response.status_code == 200 and response.json()["state"] == "draft"
    assert asyncio.run(relevant()) == []


def test_human_takeover_pauses_agent_jobs(monkeypatch):
    asyncio.run(init_db())
    sender = "923" + str(uuid4().int)[:9]
    settings = configure(monkeypatch, agents=True, sender=sender)
    first_id = "wamid." + uuid4().hex
    assert signed_post(payload(first_id, sender=sender)).json() == {"accepted": 1}
    assert asyncio.run(process_one_event(settings))

    async def identify():
        async with AsyncSessionLocal() as session:
            conversation = (await session.execute(select(Conversation).where(
                Conversation.wa_id == sender))).scalars().one()
            jobs = (await session.execute(select(ProviderJob).where(
                ProviderJob.enquiry_id == conversation.enquiry_id,
                ProviderJob.provider == "agent"))).scalars().all()
            for job in jobs:
                job.state = "done"
            run = AgentRun(source_event_id="synthetic-" + uuid4().hex,
                           conversation_id=conversation.id, enquiry_id=conversation.enquiry_id,
                           specialist="reception", state="awaiting_approval")
            session.add(run)
            await session.flush()
            session.add(AgentApproval(run_id=run.id, conversation_id=conversation.id,
                                      kind="external_message", draft="Superseded draft", state="pending"))
            await session.commit()
            return conversation.id, conversation.enquiry_id

    conversation_id, enquiry_id = asyncio.run(identify())
    url = f"/api/agent-control/conversations/{conversation_id}/handoff"
    assert client.post(url, headers=MANAGER).json()["status"] == "human"
    assert all(item["conversation_id"] != conversation_id for item in
               client.get("/api/agent-control/approvals", headers=MANAGER).json())
    second_id = "wamid." + uuid4().hex
    assert signed_post(payload(second_id, sender=sender)).json() == {"accepted": 1}
    assert asyncio.run(process_one_event(settings))

    async def no_agent_job():
        async with AsyncSessionLocal() as session:
            jobs = (await session.execute(select(ProviderJob).where(
                ProviderJob.enquiry_id == enquiry_id, ProviderJob.provider == "agent",
                ProviderJob.state == "pending"))).scalars().all()
            assert jobs == []

    asyncio.run(no_agent_job())
    assert client.post(f"/api/agent-control/conversations/{conversation_id}/release",
                       headers=MANAGER).json()["status"] == "open"
