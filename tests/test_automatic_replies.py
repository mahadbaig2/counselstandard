import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import select

from apps.api.db.init_db import init_db
from apps.api.db.session import AsyncSessionLocal
from apps.api.db.models import AgentApproval, AgentRun, Conversation, ConversationMessage, ProviderEvent, ProviderJob
from apps.api.modules.reply_policy import quick_reply, validate_choice, select_reply, HANDOFF
from apps.api.modules.vector_knowledge import chunks
from apps.api.modules.intake_service import process_one_event, _run_job, NeedsReview
from tests.test_agent_architecture import configure, payload, signed_post


def test_routine_refusal_question_does_not_require_model_or_approval():
    assert "Which country" in quick_reply("I need more info about refusals")
    assert quick_reply("I need more info about refusals. Should I appeal?") is None


def test_answers_require_exact_current_evidence():
    passage = {"id": "one", "source_id": "source", "content_sha256": "digest", "is_mock": True,
               "content": "Mock office hours are Monday to Friday, 9am to 5pm."}
    result = validate_choice({"action": "answer", "quotes": [{"id": "one", "text": passage["content"]}]}, [passage])
    assert result["body"].startswith("[TEST ONLY")
    assert not result["escalate"]
    for quote in [{"id": "wrong", "text": passage["content"]}, {"id": "one", "text": "Guaranteed appeal success."}]:
        with pytest.raises(ValueError):
            validate_choice({"action": "answer", "quotes": [quote]}, [passage])
    assert validate_choice({"action": "escalate"}, [])["escalate"]


def test_chunks_include_later_pages_with_overlap():
    content = "A" * 4000 + "Last page company information."
    parts = chunks(content)
    assert len(parts) > 1 and "Last page" in parts[-1]
    assert parts[0][-200:] == parts[1][:200]


def test_legal_deadline_escalates_without_model(monkeypatch):
    settings = configure(monkeypatch, agents=True)
    assert asyncio.run(select_reply(settings, "What is my appeal deadline?", [], []))["body"] == HANDOFF


@pytest.mark.parametrize("question,escalation", [("I need more info about refusals", False), ("What is my appeal deadline?", True)])
def test_auto_queue_idempotency_and_takeover(monkeypatch, question, escalation):
    asyncio.run(init_db())
    sender = "923" + str(uuid4().int)[:9]
    settings = configure(monkeypatch, agents=True, sender=sender)
    settings.agent_auto_reply_enabled = True
    settings.meta_outbound_enabled = True
    message_id = "wamid." + uuid4().hex
    body = payload(message_id, sender=sender)
    body["entry"][0]["changes"][0]["value"]["messages"][0]["text"]["body"] = question
    assert signed_post(body).json() == {"accepted": 1}
    assert asyncio.run(process_one_event(settings, message_id))

    async def check():
        async with AsyncSessionLocal() as db:
            event = await db.scalar(select(ProviderEvent).where(ProviderEvent.resource_id == message_id))
            job = await db.scalar(select(ProviderJob).where(ProviderJob.job_key == f"agent-inbound:{event.id}"))
            await _run_job(db, job, settings)
            await _run_job(db, job, settings)
            run = await db.scalar(select(AgentRun).where(AgentRun.source_event_id == event.id))
            approval = await db.scalar(select(AgentApproval).where(AgentApproval.run_id == run.id))
            assert bool(approval) == escalation
            if approval:
                assert approval.kind == "internal_review"
            sends = (await db.execute(select(ProviderJob).where(ProviderJob.job_key == f"meta-auto:{event.id}"))).scalars().all()
            assert len(sends) == 1
            message = await db.get(ConversationMessage, sends[0].payload["message_id"])
            assert message.state == "approved"
            conversation = await db.get(Conversation, run.conversation_id)
            conversation.status = "human"
            await db.commit()
            with pytest.raises(NeedsReview, match="takeover"):
                await _run_job(db, sends[0], settings)
            job.state = sends[0].state = "done"
            await db.commit()
    asyncio.run(check())
