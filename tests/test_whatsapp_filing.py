import asyncio
import hashlib
from uuid import uuid4

import pytest
from sqlalchemy import select
from apps.api.db.init_db import init_db
from apps.api.db.models import Enquiry, EnquiryDocument, ProviderJob, ProviderLink
from apps.api.db.session import AsyncSessionLocal
from apps.api.modules import whatsapp_filing as filing
from apps.api.modules.intake_service import _run_job
from apps.api.modules.provider_clients import ProviderError
from tests.test_agent_architecture import configure

@pytest.mark.parametrize('existing,mismatch', [(False, False), (True, False), (True, True)])
def test_document_filing_recovery_and_integrity(monkeypatch, existing, mismatch):
    settings = configure(monkeypatch)
    settings.sharepoint_whatsapp_sync_enabled = True
    settings.sharepoint_site_name = 'Masterdraft'
    settings.sharepoint_campaign_test_path = 'Shared Documents/003-Mahad/Counsel Standard Campaign Testing'
    settings.sharepoint_campaign_test_parent_id = 'parent'
    settings.sharepoint_campaign_test_folder_id = 'folder'
    content = b'%PDF synthetic integration fixture'
    writes = []
    class Client:
        def __init__(self, *args): self.site_name = 'Masterdraft'
        async def find_child(self, drive, parent, name):
            if parent == 'parent': return {'id': 'folder', 'folder': {}, 'webUrl': 'https://example.test/folder'}
            return {'id': 'file', 'webUrl': 'https://example.test/file'} if existing or writes else None
        async def upload_new_file(self, *args, **kwargs):
            assert kwargs == {"check_existing": False}
            if existing:
                raise ProviderError("Existing file")
            writes.append(args)
            return {'id': 'file', 'webUrl': 'https://example.test/file'}
    async def retrieve(*args): return b'wrong content' if mismatch else content
    monkeypatch.setattr(filing, 'SharePointClient', Client)
    monkeypatch.setattr(filing, 'retrieve', retrieve)
    async def scenario():
        await init_db()
        async with AsyncSessionLocal() as session:
            enquiry = await session.scalar(select(Enquiry).where(Enquiry.is_test.is_(True)))
            doc = EnquiryDocument(enquiry_id=enquiry.id, source_provider='whatsapp', source_id=uuid4().hex,
                file_name='Synthetic original.pdf', sha256=hashlib.sha256(content).hexdigest())
            session.add(doc)
            await session.flush()
            filing.enqueue_document(session, settings, doc, content, 'application/pdf')
            await session.commit()
            job = await session.scalar(select(ProviderJob).where(ProviderJob.job_key == f'whatsapp-file:{doc.id}'))
            if mismatch:
                with pytest.raises(ProviderError, match='differs'):
                    await _run_job(session, job, settings)
                assert doc.state != 'synced'
                job.state = 'review'
                await session.commit()
                return
            await _run_job(session, job, settings)
            assert doc.state == 'synced' and doc.sharepoint_web_url
            assert doc.sharepoint_item_id == (None if existing else 'file')
            assert 'content_base64' not in job.payload
            assert await session.scalar(select(ProviderJob).where(ProviderJob.job_key == f'asana-file:{doc.id}'))
            assert await session.scalar(select(ProviderLink).where(ProviderLink.enquiry_id == enquiry.id,
                ProviderLink.resource_type == 'whatsapp_folder'))
            await _run_job(session, job, settings)
            assert len(writes) == (0 if existing else 1)
            job.state = "done"
            update = await session.scalar(select(ProviderJob).where(ProviderJob.job_key == f"asana-file:{doc.id}"))
            update.state = "done"
            await session.commit()
    asyncio.run(scenario())

def test_signed_whatsapp_upload_queues_original_before_ocr_failure(monkeypatch):
    from apps.api.modules import meta_client, document_ocr
    from apps.api.modules.baidu_ocr import OCRFailure
    from apps.api.modules.intake_service import process_one_event
    from apps.api.db.models import ConversationMessage, ProviderEvent
    from tests.test_agent_architecture import payload, signed_post
    sender = '923' + str(uuid4().int)[:9]
    settings = configure(monkeypatch, cpu_ocr=True, sender=sender)
    settings.sharepoint_whatsapp_sync_enabled = True
    message_id = 'wamid.' + uuid4().hex
    content = b'%PDF synthetic original'
    async def download(*args): return content
    extraction_attempts = []

    async def extract(*args):
        extraction_attempts.append(args)
        raise OCRFailure('Synthetic unreadable scan')
    monkeypatch.setattr(meta_client, 'download_media', download)
    monkeypatch.setattr(document_ocr, 'extract_text', extract)
    asyncio.run(init_db())
    assert signed_post(payload(message_id, kind='document', sender=sender)).status_code == 200
    asyncio.run(process_one_event(settings, message_id))
    async def scenario():
        async with AsyncSessionLocal() as session:
            event = await session.scalar(select(ProviderEvent).where(ProviderEvent.resource_id == message_id))
            jobs = (await session.scalars(select(ProviderJob).where(ProviderJob.operation == 'extract_media'))).all()
            job = next(row for row in jobs if row.payload.get('event_id') == event.id)
            await _run_job(session, job, settings)
            message = await session.scalar(select(ConversationMessage).where(
                ConversationMessage.provider_message_id == message_id))
            assert message.state == "unreadable"
            await _run_job(session, job, settings)
            assert len(extraction_attempts) == 1
            docs = (await session.scalars(select(EnquiryDocument).where(EnquiryDocument.source_id == message_id))).all()
            assert len(docs) == 1
            filing_job = await session.scalar(select(ProviderJob).where(ProviderJob.job_key == f'whatsapp-file:{docs[0].id}'))
            assert filing_job and filing_job.payload['content_base64']
            await session.delete(job)
            await session.delete(filing_job)
            await session.commit()
    asyncio.run(scenario())
