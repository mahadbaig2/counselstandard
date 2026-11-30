"""Real-lead routing remains opt-in and does not weaken takeover or reply windows."""
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4
import pytest
from sqlalchemy import select
from apps.api.core.config import load_settings
from apps.api.db.init_db import init_db
from apps.api.db.models import Conversation, Enquiry, ProviderJob
from apps.api.db.session import AsyncSessionLocal
from apps.api.modules.intake_service import process_one_event, request_asana_work, _run_job
from apps.api.modules.inbox_service import queue_staff_reply
from apps.api.modules import meta_client
from tests.test_agent_architecture import configure, payload, signed_post


def test_hosted_public_intake_requires_firm_onboarding():
    with pytest.raises(ValueError, match='firm-specific WhatsApp'):
        load_settings({'ENVIRONMENT':'staging','SECRET_KEY':'x'*32,'MCP_AUTH_TOKEN':'y'*32,
            'WHATSAPP_PUBLIC_INTAKE_ENABLED':'true','AGENT_CONTROL_ENABLED':'true',
            'WHATSAPP_PILOT_PHONE_NUMBER_ID':'1234567890000001'})


def test_public_lead_history_staff_reply_and_asana_queue(monkeypatch):
    asyncio.run(init_db())
    configure(monkeypatch)
    sender = '923' + str(uuid4().int)[:9]
    message_id = 'wamid.' + uuid4().hex
    data = payload(message_id, sender=sender)
    data['entry'][0]['changes'][0]['value']['messages'][0]['timestamp'] = str(int(datetime.now(timezone.utc).timestamp()))
    assert signed_post(data).json()['accepted'] == 0
    monkeypatch.setenv('WHATSAPP_PUBLIC_INTAKE_ENABLED','true')
    settings = load_settings()
    assert signed_post(data).json()['accepted'] == 1
    assert signed_post(data).json()['accepted'] == 0
    asyncio.run(process_one_event(settings, message_id))
    next_id = 'wamid.' + uuid4().hex
    assert signed_post(payload(next_id, sender=sender)).json()['accepted'] == 1
    asyncio.run(process_one_event(settings, next_id))
    sends = []
    async def send(*args): sends.append(args);return 'wamid.public-test'
    monkeypatch.setattr(meta_client,'send_approved_text',send)
    async def verify():
        async with AsyncSessionLocal() as db:
            conversations = (await db.scalars(select(Conversation).where(Conversation.wa_id == sender))).all()
            assert len(conversations) == 1
            conv = conversations[0]
            enquiry = await db.get(Enquiry,conv.enquiry_id)
            assert not conv.is_test and not enquiry.is_test and enquiry.display_id.startswith('ENQ-WA-')
            assert not conv.intake_data.get('campaign')
            settings.asana_work_enabled = True
            settings.asana_intake_project_gid = '1234567890000000'
            settings.asana_work_assignee_map = '{"usr-test-staff-001":"123456"}'
            result = await request_asana_work(db,enquiry.id,settings,'system:test','Test','test',str(uuid4()),enquiry.version)
            work = await db.get(ProviderJob,result['id'])
            assert work.operation == 'create_work_task'
            work.state = 'done'
            user = SimpleNamespace(id='usr-test-manager-001',name='Test manager')
            conv.status = 'human'; conv.assigned_user_id = user.id
            settings.meta_outbound_enabled = True
            await db.commit()
            await queue_staff_reply(db,settings,user,conv.id,'Synthetic staff reply',str(uuid4()))
            job = await db.scalar(select(ProviderJob).where(ProviderJob.enquiry_id==enquiry.id,ProviderJob.operation=='send_approved_text'))
            await _run_job(db,job,settings)
            assert len(sends) == 1
            job.state = 'done';await db.commit()
    asyncio.run(verify())
