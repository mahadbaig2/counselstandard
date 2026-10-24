import asyncio
import base64
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from apps.api.db.init_db import init_db
from apps.api.db.models import Conversation, ConversationMessage, ProviderEvent, ProviderJob, Enquiry
from apps.api.db.session import AsyncSessionLocal
from apps.api.modules.inbox_service import queue_staff_reply
from apps.api.modules.conversation_intake import intake_reply
from apps.api.modules.knowledge_upload import preview_document
from apps.api.modules.intake_service import _run_job, process_one_event, NeedsReview, _claim_one
from tests.test_agent_architecture import configure, payload, signed_post, client


def test_explicit_intake_does_not_invent_or_confirm_facts():
    fields, reply = intake_reply("Name: Test Person; Country: UK", {})
    assert fields == {"name": "Test Person", "country": "UK"}
    assert "What would you like help with" in reply
    fields, reply = intake_reply("Service: refusal enquiry", {"name": "Test", "country": "UK"})
    assert "understand about this service" in reply
    assert intake_reply("Should I appeal? Name: Person", {}) == ({}, None)
    assert intake_reply("I heard something about visa eligibility", {}) == ({}, None)
    fields, reply = intake_reply("UK visa refusal", {})
    assert fields["service"] == "Visa refusal enquiry" and fields["country"] == "UK"
    assert "When did you receive" in reply
    fields, reply = intake_reply("My name is Fictional Person", fields)
    assert fields["name"] == "Fictional Person" and "When did you receive" in reply
    fields, reply = intake_reply("UK", {"name": "Test", "service": "Refusal"})
    assert fields == {"country": "UK"} and "understand about this service" in reply


def test_upload_preview_limits_and_invalid_inputs(monkeypatch):
    settings = configure(monkeypatch)
    assert asyncio.run(preview_document(settings, "faq.md", b"# Approved FAQ\nOffice hours")) == "# Approved FAQ\nOffice hours"
    for name, data in [("bad.docx", b"not zip"), ("empty.txt", b""), ("huge.txt", b"x" * 2_000_001), ("script.html", b"<script>bad</script>")]:
        with pytest.raises(ValueError):
            asyncio.run(preview_document(settings, name, data))


def test_staff_reply_ownership_window_idempotency_and_takeover(monkeypatch):
    asyncio.run(init_db())
    sender = "923" + str(uuid4().int)[:9]
    settings = configure(monkeypatch, sender=sender)
    settings.meta_outbound_enabled = True
    mid = "wamid." + uuid4().hex
    data = payload(mid, sender=sender)
    data["entry"][0]["changes"][0]["value"]["messages"][0]["timestamp"] = str(int(datetime.now(timezone.utc).timestamp()))
    assert signed_post(data).status_code == 200
    asyncio.run(process_one_event(settings, mid))
    user = SimpleNamespace(id="usr-test-kashif-001", name="Test manager")

    async def verify():
        async with AsyncSessionLocal() as db:
            conversation = await db.scalar(select(Conversation).where(Conversation.wa_id == sender))
            key = str(uuid4())
            with pytest.raises(HTTPException, match="Take over"):
                await queue_staff_reply(db, settings, user, conversation.id, "Hello", key)
            conversation.status = "human"
            conversation.assigned_user_id = user.id
            await db.commit()
            first = await queue_staff_reply(db, settings, user, conversation.id, "Hello", key)
            second = await queue_staff_reply(db, settings, user, conversation.id, "Hello", key)
            assert first == second
            with pytest.raises(HTTPException, match="another message"):
                await queue_staff_reply(db, settings, user, conversation.id, "Changed", key)
            job = await db.scalar(select(ProviderJob).where(ProviderJob.job_key == f"meta-staff:{conversation.id}:{key}"))
            conversation.status = "open"
            await db.commit()
            with pytest.raises(NeedsReview, match="ownership"):
                await _run_job(db, job, settings)
            conversation.status = "human"
            event = await db.scalar(select(ProviderEvent).where(ProviderEvent.resource_id == mid))
            event.payload = {**event.payload, "timestamp": str(int((datetime.now(timezone.utc) - timedelta(days=2)).timestamp()))}
            await db.commit()
            with pytest.raises(HTTPException, match="24-hour"):
                await queue_staff_reply(db, settings, user, conversation.id, "Expired", str(uuid4()))
            job.state = "done"
            await db.commit()
            return conversation.id
    cid = asyncio.run(verify())
    monkeypatch.setenv("ALLOW_TEST_AUTH", "true")
    headers = {"X-User-Id": user.id}
    rows = client.get("/api/agent-control/conversations", headers=headers).json()
    assert next(item for item in rows if item["id"] == cid)["unread_count"] == 1
    messages = client.get(f"/api/agent-control/conversations/{cid}/messages", headers=headers).json()
    inbound = next(item for item in messages if item["direction"] == "inbound")
    assert client.post(f"/api/agent-control/conversations/{cid}/read", headers=headers, json={"message_id": inbound["id"]}).status_code == 200
    rows = client.get("/api/agent-control/conversations", headers=headers).json()
    assert next(item for item in rows if item["id"] == cid)["unread_count"] == 0
    rows = client.get("/api/agent-control/conversations", headers={"X-User-Id": "usr-test-staff-001"}).json()
    assert next(item for item in rows if item["id"] == cid)["unread_count"] == 1


def test_outbound_lane_cannot_claim_a_model_or_ocr_job():
    asyncio.run(init_db())
    async def check():
        async with AsyncSessionLocal() as db:
            # Claiming jobs never calls external providers.
            enquiry_id = await db.scalar(select(Enquiry.id).limit(1))
            jobs = [ProviderJob(provider=p, operation="test", job_key=uuid4().hex, enquiry_id=enquiry_id, payload={}) for p in ("agent", "ocr", "meta")]
            db.add_all(jobs)
            await db.commit()
            claimed = await _claim_one(db, ProviderJob, provider_filter="meta")
            assert (await db.get(ProviderJob, claimed)).provider == "meta"
            for job in jobs:
                job.state = "done"
            await db.commit()
    asyncio.run(check())


def test_upload_requires_management(monkeypatch):
    asyncio.run(init_db())
    configure(monkeypatch)
    monkeypatch.setenv("ALLOW_TEST_AUTH", "true")
    body = {"name": "faq.txt", "data": base64.b64encode(b"Fictional FAQ").decode()}
    assert client.post("/api/agent-control/knowledge/preview-upload", json=body,
                       headers={"X-User-Id": "usr-test-staff-001"}).status_code == 403
    result = client.post("/api/agent-control/knowledge/preview-upload", json=body,
                         headers={"X-User-Id": "usr-test-kashif-001"})
    assert result.status_code == 200 and result.json()["state"] == "preview"


def test_pack_import_rejects_tampering_and_excludes_other_entities(tmp_path):
    import hashlib
    import json
    from scripts.import_knowledge_pack import validate_pack
    folder = tmp_path / "03-Import"
    folder.mkdir()
    card = {"entity": "SAK_PK", "audience": "customer", "state": "draft", "title": "Synthetic company",
            "source_path": "curated:sak-synthetic", "content": "Fictional test knowledge",
            "content_sha256": hashlib.sha256(b"Fictional test knowledge").hexdigest()}
    manifest = folder / "candidate-records.json"
    manifest.write_text(json.dumps([card, {**card, "entity": "CAB_UK"}, {**card, "audience": "internal"}]))
    selected, excluded = validate_pack(tmp_path)
    assert len(selected) == 1 and excluded == 2
    manifest.write_text(json.dumps([{**card, "content": "Changed after review"}]))
    with pytest.raises(ValueError, match="hash"):
        validate_pack(tmp_path)


def test_search_hints_never_include_internal_review_material():
    from apps.api.modules.vector_knowledge import embedding_inputs
    source = SimpleNamespace(title="Synthetic hours", review_metadata={"questions": ["When do you open?"],
        "review_notes": "PRIVATE REVIEW", "source_refs": ["INTERNAL URL"]})
    inputs = embedding_inputs(source, ["Customer answer only"])
    assert "When do you open?" in inputs[0]
    assert "PRIVATE REVIEW" not in inputs[0] and "INTERNAL URL" not in inputs[0]


def test_asana_intake_updates_preserve_staff_notes_and_project_scope(monkeypatch):
    from tests.test_asana_work import _settings, _enquiry, PROJECT, ASANA_OWNER
    from apps.api.modules import intake_service
    from apps.api.db.models import ProviderLink
    asyncio.run(init_db())
    settings = _settings(monkeypatch)
    enquiry, _ = _enquiry()
    updates = []
    task = {"name": "Test task", "memberships": [{"project": {"gid": PROJECT}, "section": {"gid": "section-new"}}], "assignee": {"gid": ASANA_OWNER}}
    class FakeAsana:
        def __init__(self, *args): self.composio = self
        async def get_task(self, gid): return task
        async def list_sections(self, project): return [{"gid": "section-new", "name": "01 New intake"}]
        async def execute(self, slug, arguments):
            updates.append(arguments)
            task.update({k:v for k,v in arguments["data"].items() if k != "assignee"})
    monkeypatch.setattr(intake_service, "AsanaClient", FakeAsana)
    async def verify():
        async with AsyncSessionLocal() as db:
            row = await db.get(Enquiry, enquiry["id"])
            row.extracted_summary = "Client-provided intake (unverified): synthetic summary"
            creator = ProviderJob(provider="asana", operation="create_work_task", job_key=uuid4().hex,
                enquiry_id=row.id, payload={"assignee_gid": ASANA_OWNER}, state="done")
            db.add(creator)
            await db.flush()
            task["notes"] = "Staff note must survive\n" + intake_service._work_marker(creator)
            db.add(ProviderLink(enquiry_id=row.id, provider="asana", resource_type="work_task",
                external_id=str(uuid4().int)[:15], snapshot={"work_request_id": creator.id}))
            await db.commit()
            job = ProviderJob(provider="asana", operation="sync_intake_summary", enquiry_id=row.id, payload={})
            await _run_job(db, job, settings)
            await _run_job(db, job, settings)
            assert task["notes"].count("[SAK OS intake summary]") == 1
            assert "Staff note must survive" in task["notes"]
            task["memberships"].append({"project": {"gid": "999999"}})
            with pytest.raises(NeedsReview, match="project"):
                await _run_job(db, job, settings)
            assert len(updates) == 2
    asyncio.run(verify())


def test_chat_retry_requires_confirmation_and_cannot_queue_twice(monkeypatch):
    from apps.api.modules.inbox_service import retry_message
    asyncio.run(init_db())
    sender = '923' + str(uuid4().int)[:9]
    settings = configure(monkeypatch, sender=sender)
    settings.meta_outbound_enabled = True
    mid = 'wamid.' + uuid4().hex
    data = payload(mid, sender=sender)
    data['entry'][0]['changes'][0]['value']['messages'][0]['timestamp'] = str(int(datetime.now(timezone.utc).timestamp()))
    assert signed_post(data).status_code == 200
    asyncio.run(process_one_event(settings, mid))
    user = SimpleNamespace(id='usr-test-kashif-001', name='Test manager')
    async def verify():
        async with AsyncSessionLocal() as db:
            c = await db.scalar(select(Conversation).where(Conversation.wa_id == sender))
            m = ConversationMessage(conversation_id=c.id, direction='outbound', kind='text', body='Hello', state='review')
            db.add(m); await db.flush()
            j = ProviderJob(job_key='retry-test:' + m.id, provider='meta', operation='send_approved_text', enquiry_id=c.enquiry_id, payload={'message_id': m.id, 'automatic': True}, state='review')
            db.add(j); await db.commit()
            with pytest.raises(HTTPException, match='Delivery is uncertain'):
                await retry_message(db, settings, user, c.id, m.id, False)
            result = await retry_message(db, settings, user, c.id, m.id, True)
            assert result['state'] == 'approved' and j.state == 'pending'
            with pytest.raises(HTTPException, match='cannot be retried'):
                await retry_message(db, settings, user, c.id, m.id, True)
            j.state = 'done'
            await db.commit()
    asyncio.run(verify())


def test_general_enquiries_do_not_require_approval(monkeypatch):
    from apps.api.modules.agent_graph import build_graph
    settings = configure(monkeypatch)
    async def verify():
        for message in ('Hello', 'I need info', 'I need more info about refusals'):
            result = await build_graph(settings).ainvoke({'text': message, 'automatic': True, 'passages': []})
            assert result['requires_approval'] is False
            assert result['draft']
        result = await build_graph(settings).ainvoke({'text': 'What is my appeal deadline?', 'automatic': True, 'passages': []})
        assert result['requires_approval'] is True
    asyncio.run(verify())


def test_meta_rejection_is_distinct_from_uncertain_transport(monkeypatch):
    import httpx
    from apps.api.modules import meta_client
    settings = configure(monkeypatch)
    settings.meta_outbound_enabled = True
    settings.meta_access_token = 'synthetic'
    settings.meta_graph_api_version = 'v23.0'
    class FakeClient:
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, **kwargs):
            return httpx.Response(401, request=httpx.Request('POST', url))
    monkeypatch.setattr(meta_client.httpx, 'AsyncClient', lambda **kwargs: FakeClient())
    with pytest.raises(meta_client.MetaRejectedError):
        asyncio.run(meta_client.send_approved_text(settings, settings.whatsapp_pilot_sender_wa_id, 'Hello'))
    async def timeout(self, url, **kwargs):
        raise httpx.ReadTimeout('uncertain')
    monkeypatch.setattr(FakeClient, 'post', timeout)
    with pytest.raises(meta_client.MetaSendError) as error:
        asyncio.run(meta_client.send_approved_text(settings, settings.whatsapp_pilot_sender_wa_id, 'Hello'))
    assert not error.value.rejected


def test_refusal_conversation_remembers_dates_and_answers_questions():
    from apps.api.modules.conversation_intake import introduce_name
    state = {}
    fields, body = intake_reply('My UK visa was refused', state)
    body, fields = introduce_name(body, state, fields)
    assert body.endswith('May I have your name?')
    assert 'When did you receive' in body and fields['country'] == 'UK'
    state.update(fields)
    fields, body = intake_reply('My name is Mahad; I received it yesterday', state)
    state.update(fields)
    assert state['name'] == 'Mahad' and state['refusal_date'] == 'yesterday'
    assert 'submit the application' in body
    fields, body = intake_reply('I applied on 12 September', state)
    state.update(fields)
    assert state['application_date'] == '12 september' and 'type of visa' in body
    fields, body = intake_reply('Visitor visa', state)
    state.update(fields)
    assert 'reason' in body and state['visa_type'] == 'Visitor visa'
    assert intake_reply('What are your fees?', state) == ({}, None)
    fields, body = intake_reply('They say my bank balance was insufficient', state)
    state.update(fields)
    assert 'full refusal letter' in body
    fields, body = intake_reply('Yes', state)
    state.update(fields)
    assert 'arranging a review' in body
    assert introduce_name(body, state, {})[0] == body
    assert intake_reply('What is my appeal deadline?', state) == ({}, None)


def test_service_overview_is_grounded_and_model_options_are_compatible(monkeypatch):
    from apps.api.modules.reply_policy import select_reply
    from apps.api.modules.model_options import chat_options
    settings = configure(monkeypatch)
    passage = {'source_path': 'website:sak-services-overview', 'source_id': 'source', 'content_sha256': 'hash', 'is_mock': False, 'content': 'Approved company services.'}
    result = asyncio.run(select_reply(settings, 'What services do you offer?', [], [passage]))
    assert result['body'].startswith(passage['content']) and not result['escalate']
    assert result['sources'][0]['source_id'] == 'source'
    settings.ai_model_name = 'gpt-5.5'; settings.ai_model_api_url = 'https://api.openai.com/v1/chat/completions'
    options = chat_options(settings, 650)
    assert 'max_tokens' not in options and 'temperature' not in options
    assert options['max_completion_tokens'] == 4096


def test_roman_urdu_refusal_and_contextual_fee_followup(monkeypatch):
    from apps.api.modules.conversation_intake import retrieval_question, conversation_progress
    from apps.api.modules.reply_policy import select_reply
    fields, body = intake_reply('Mera UK ka visa refuse hogya hai', {})
    assert fields['country'] == 'UK' and fields['service'] == 'Visa refusal enquiry'
    assert 'When did you receive' in body
    query = retrieval_question('How much do you charge', fields)
    assert 'UK Visa refusal' in query
    assert retrieval_question('How much for a student visa?', fields) == 'How much for a student visa?'
    source = {'source_path':'curated:sak-fees','content':'Fees depend on scope; confirmed after review.', 'source_id':'fees','content_sha256':'hash','is_mock':False}
    result = asyncio.run(select_reply(configure(monkeypatch), 'How much do you charge', [], [source], fields))
    assert not result['escalate'] and 'UK Visa refusal' in result['body']
    assert len(result['body'].split()) < 70 and 'When did you receive' in result['body']
    summary, next_action = conversation_progress({**fields,'asked_fees':'Yes'})
    assert 'Country: UK' in summary and 'Asked about fees: Yes' in summary
    assert '_awaiting' not in summary and 'fee' in next_action


def test_refusal_progress_is_saved_in_crm_and_visible_in_record(monkeypatch):
    asyncio.run(init_db())
    settings = configure(monkeypatch, agents=True, sender='923' + str(uuid4().int)[:9])
    settings.agent_auto_reply_enabled = True
    settings.meta_outbound_enabled = True
    message_id = 'wamid.' + uuid4().hex
    data = payload(message_id, sender=settings.whatsapp_pilot_sender_wa_id)
    data['entry'][0]['changes'][0]['value']['messages'][0]['text']['body'] = 'Mera UK ka visa refuse hogya hai'
    assert signed_post(data).status_code == 200
    asyncio.run(process_one_event(settings, message_id))
    async def check():
        async with AsyncSessionLocal() as db:
            event = await db.scalar(select(ProviderEvent).where(ProviderEvent.resource_id == message_id))
            job = await db.scalar(select(ProviderJob).where(ProviderJob.job_key == f'agent-inbound:{event.id}'))
            await _run_job(db, job, settings)
            conversation = await db.scalar(select(Conversation).where(Conversation.wa_id == settings.whatsapp_pilot_sender_wa_id))
            enquiry = await db.get(Enquiry, conversation.enquiry_id)
            assert enquiry.stage == 'contact_in_progress'
            assert 'Country: UK' in enquiry.extracted_summary and '_awaiting' not in enquiry.extracted_summary
            assert 'refusal decision' in enquiry.next_action and not enquiry.confirmed_facts
            for queued in (await db.scalars(select(ProviderJob).where(ProviderJob.enquiry_id == enquiry.id))).all(): queued.state = 'done'
            await db.commit()
            return enquiry.id
    eid = asyncio.run(check())
    monkeypatch.setenv('ALLOW_TEST_AUTH', 'true')
    response = client.get(f'/api/agent-control/enquiries/{eid}/conversation', headers={'X-User-Id':'usr-test-kashif-001'})
    assert response.status_code == 200
    assert {'label':'Country','value':'UK'} in response.json()['facts']
    assert response.json()['messages'][0]['body'] == 'Mera UK ka visa refuse hogya hai'
