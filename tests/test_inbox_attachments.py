import asyncio
import base64
import hashlib
import pytest
from uuid import uuid4
from sqlalchemy import select
from apps.api.db.init_db import init_db
from apps.api.db.session import AsyncSessionLocal
from apps.api.db.models import ConversationMessage, ProviderEvent, ProviderJob, EnquiryDocument, Conversation
from apps.api.modules.intake_service import process_one_event
from tests.test_agent_architecture import configure, payload, signed_post, client


@pytest.mark.parametrize("kind,mime,name", [("document", "application/pdf", "refusal.pdf"), ("image", "image/png", "letter.png")])
def test_attachment_original_and_internal_ocr_separation(monkeypatch,kind,mime,name):
    asyncio.run(init_db())
    monkeypatch.setenv('ALLOW_TEST_AUTH', 'true')
    sender = '923' + str(uuid4().int)[:9]
    settings = configure(monkeypatch, sender=sender)
    mid = 'wamid.' + uuid4().hex
    data = payload(mid, kind=kind, sender=sender)
    data['entry'][0]['changes'][0]['value']['messages'][0][kind].update(filename=name, caption='Please review my letter')
    assert signed_post(data).status_code == 200
    asyncio.run(process_one_event(settings, mid))
    original = b'%PDF-1.4 synthetic original file'
    async def setup():
        async with AsyncSessionLocal() as db:
            message = await db.scalar(select(ConversationMessage).where(ConversationMessage.provider_message_id == mid))
            message.body = 'PRIVATE OCR TEXT FOR BOT'; message.state = 'extracted'
            conversation = await db.get(Conversation, message.conversation_id)
            event = await db.scalar(select(ProviderEvent).where(ProviderEvent.resource_id == mid))
            event.payload = {**event.payload, 'body': 'PRIVATE OCR TEXT FOR BOT'}
            doc = EnquiryDocument(enquiry_id=conversation.enquiry_id, source_provider='whatsapp',source_id=mid,
                file_name=name,sha256=hashlib.sha256(original).hexdigest(),state='received')
            db.add(doc); await db.flush()
            db.add(ProviderJob(job_key=f'whatsapp-file:{doc.id}',provider='sharepoint',operation='file_whatsapp_document',
                enquiry_id=conversation.enquiry_id,payload={'content_base64':base64.b64encode(original).decode()}))
            await db.commit()
            return conversation.id, message.id, conversation.enquiry_id
    cid, msgid, eid = asyncio.run(setup())
    headers = {'X-User-ID':'usr-test-manager-001'}
    route = f'/api/agent-control/conversations/{cid}/messages'
    response = client.get(route,headers=headers)
    assert response.status_code == 200
    assert 'PRIVATE OCR' not in response.text
    message = next(x for x in response.json() if x['id']==msgid)
    assert message['body']=='Please review my letter'
    assert message['attachment']['filename']==name
    assert 'PRIVATE OCR' not in client.get('/api/agent-control/conversations',headers=headers).text
    assert 'PRIVATE OCR' not in client.get(f'/api/agent-control/enquiries/{eid}/conversation',headers=headers).text
    url = message['attachment']['url']
    assert client.get(url).status_code in {401,403}
    response = client.get(url,headers=headers)
    assert response.status_code==200 and response.content==original
    assert response.headers['content-type']==mime
    assert 'no-store' in response.headers['cache-control']
    assert client.get(url.replace(cid,str(uuid4())),headers=headers).status_code==404
    async def legacy():
        async with AsyncSessionLocal() as db:
            event = await db.scalar(select(ProviderEvent).where(ProviderEvent.resource_id==mid))
            event.payload = {k:v for k,v in event.payload.items() if k!='caption'}
            await db.commit()
    asyncio.run(legacy())
    assert next(x for x in client.get(route,headers=headers).json() if x['id']==msgid)['body'] is None
