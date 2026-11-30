import asyncio
import json
from uuid import uuid4
import pytest
from fastapi import HTTPException
from sqlalchemy import select, func
from apps.api.core.config import load_settings
from apps.api.db.init_db import init_db
from apps.api.db.session import AsyncSessionLocal
from apps.api.db.models import ProviderJob, Enquiry, ProviderEvent, ConversationMessage
from apps.api.modules.intake_service import import_whatsapp_message
from apps.api.modules.website_intake import WebsiteSubmission, receive
from apps.api.modules.refusal_assessment import is_refusal_letter


@pytest.mark.parametrize("source_site", ["wordpress", "nextjs"])
@pytest.mark.parametrize("greeting_enabled", [True, False])
@pytest.mark.parametrize("service_code,sender,public", [
    ("SD-002", "923000000099", False), ("GENERAL", "923000000098", False),
    ("SD-001", "923000000097", False), ("SD-003", "923000000096", True)])
def test_atomic_handoff_preserves_service_and_deduplicates(monkeypatch, service_code, sender, public, source_site, greeting_enabled):
    from unittest.mock import AsyncMock
    from apps.api.modules import website_intake
    open_window = service_code == "SD-001" and source_site == "wordpress"
    monkeypatch.setattr(website_intake, "reply_window_open", AsyncMock(return_value=open_window))
    sender += str(int(greeting_enabled)) + str(int(source_site == "wordpress"))
    monkeypatch.setenv("WEBSITE_GREETING_ENABLED", str(greeting_enabled).lower())
    for k,v in {
        "PROVIDER_SYNC_ENABLED":"true","ASANA_WORK_ENABLED":"true",
        "COMPOSIO_API_KEY":"synthetic","COMPOSIO_ASANA_ACCOUNT_ID":"synthetic",
        "COMPOSIO_SHAREPOINT_ACCOUNT_ID":"synthetic",
        "ASANA_INTAKE_OWNER_ID":"usr-test-staff-001",
        "ASANA_INTAKE_PROJECT_GID":"1234567890000000",
        "ASANA_WORK_ASSIGNEE_MAP":json.dumps({"usr-test-staff-001":"1234567890000002"}),
        "WHATSAPP_PILOT_PHONE_NUMBER_ID":"1234567",
        "WHATSAPP_PILOT_SENDER_WA_ID":"923000000095" if public else sender,
        "WHATSAPP_PUBLIC_INTAKE_ENABLED":str(public).lower(),
        "AGENT_CONTROL_ENABLED":"true",
        "INTAKE_FIRST_CONTACT_MINUTES":"10",
        "WEBSITE_GREETING_TEMPLATE":"test_greeting","WEBSITE_GREETING_BODY":"Website acknowledgement",
    }.items():
        monkeypatch.setenv(k,v)
    async def run():
        await init_db()
        settings=load_settings()
        data=WebsiteSubmission(request_id=uuid4(),name="Synthetic Website",
            email=f"{service_code.lower()}@example.test",phone="+"+sender,location="Test city",
            service_code=service_code,message="Synthetic website enquiry for testing",
            source_path="/uk-refusals/",whatsapp_consent=True, source_site=source_site)
        async with AsyncSessionLocal() as db:
            result=await receive(db,data,settings)
            assert result["service_code"]==service_code
            assert result["whatsapp_status"] == ("queued" if greeting_enabled or open_window else "awaiting_template")
            greeting = await db.scalar(select(ProviderJob).where(ProviderJob.job_key == f"website-greeting:{data.request_id}"))
            assert greeting.state == ("pending" if greeting_enabled or open_window else "review")
            greeting_message = await db.get(ConversationMessage, greeting.payload["message_id"])
            assert greeting_message.kind == ("text" if open_window else "template")
            assert await receive(db,data,settings)==result
            assert await db.scalar(select(func.count()).select_from(ProviderJob).where(
                ProviderJob.enquiry_id==result["enquiry_id"]))==2
            with pytest.raises(HTTPException) as changed:
                await receive(db,data.model_copy(update={"service_code":"ST-028"}),settings)
            assert changed.value.status_code==409
            record=await db.get(Enquiry,result["enquiry_id"])
            assert record.service_id=="website-"+service_code
            assert ("WordPress website" if source_site == "wordpress" else "Next.js website") in record.next_action
            from apps.api.db.models import Conversation
            if service_code == "SD-002":
                seeded = await db.scalar(select(Conversation).where(Conversation.enquiry_id == record.id))
                assert seeded.intake_data["visa_type"] == "visitor"
                assert not seeded.intake_data.get("_campaign_verified")
            assert record.is_test is not public
            assert result["reference"].startswith("WEB-" if public else "TEST-WEB-")
            event=ProviderEvent(provider="meta",event_key=str(uuid4()),resource_id="wamid."+str(uuid4()),
                project_id="1234567",payload={"from":sender,"type":"text","body":"Thank you, please explain the service."})
            db.add(event)
            await db.commit()
            assert await import_whatsapp_message(db,event,settings)==record.id
            assert await import_whatsapp_message(db,event,settings)==record.id
            assert await db.scalar(select(func.count()).select_from(ConversationMessage).where(
                ConversationMessage.provider_message_id==event.resource_id))==1
            event.state = "done"
            second = ProviderEvent(provider="meta", event_key=str(uuid4()),
                resource_id="wamid."+str(uuid4()), project_id="1234567",
                payload={"from": sender, "type": "text", "body": "I received it yesterday"})
            db.add(second)
            await db.commit()
            assert await import_whatsapp_message(db, second, settings) == record.id
            assert await import_whatsapp_message(db, second, settings) == record.id
            assert await db.scalar(select(func.count()).select_from(ConversationMessage).where(
                ConversationMessage.provider_message_id == second.resource_id)) == 1
            second.state = "done"
            followup=await receive(db,data.model_copy(update={"request_id":uuid4()}),settings)
            assert followup["enquiry_id"] != record.id
            assert followup["whatsapp_status"] == "association_review"
            assert (await db.scalar(select(Conversation).where(Conversation.enquiry_id==record.id))) is not None
            for queued in (await db.scalars(select(ProviderJob).where(
                    ProviderJob.enquiry_id == result["enquiry_id"]))).all():
                queued.state = "done"
            await db.commit()
            from apps.api.modules.enquiry_archive import archive_test_enquiries
            from apps.api.modules.crm_service import count_enquiries
            from apps.api.db.models import Conversation
            if public:
                with pytest.raises(ValueError):
                    await archive_test_enquiries(db, [record.id], actor_id="usr-test-staff-001", actor_name="Test staff")
            else:
                before = await count_enquiries(db)
                old_thread = await db.scalar(select(Conversation).where(Conversation.enquiry_id == record.id))
                await archive_test_enquiries(db, [record.id], actor_id="usr-test-staff-001", actor_name="Test staff")
                await db.commit()
                assert await count_enquiries(db) == before - 1
                assert await db.get(Enquiry, record.id) is not None
                assert old_thread.status == "archived"
                fresh = await receive(db, data.model_copy(update={"request_id": uuid4()}), settings)
                assert fresh["enquiry_id"] != record.id
                assert await receive(db, data, settings) == result  # Replay never resurrects the old enquiry.
                assert await db.scalar(select(func.count()).select_from(ConversationMessage).where(
                    ConversationMessage.conversation_id == old_thread.id)) == 3
                for queued in (await db.scalars(select(ProviderJob).where(
                        ProviderJob.enquiry_id == fresh["enquiry_id"]))).all():
                    queued.state = "done"
                await db.commit()
    asyncio.run(run())


def test_document_detection_does_not_enrol_unrelated_documents():
    assert is_refusal_letter("Home Office UK visa application refused")
    assert not is_refusal_letter("Invoice for marketing services")
    assert not is_refusal_letter("My visa was refused")  # No UK letter identification.


def test_website_catalogue_supports_general_and_non_refusal_services():
    from apps.api.modules.website_intake import SERVICES
    assert len(SERVICES) == 90
    assert SERVICES["GENERAL"] == "General enquiry"
    assert SERVICES["SD-001"] == "UK Visit Visa Super Done"
    assert SERVICES["SD-002"] == "UK Visit Visa Refusal Super Done"


def test_public_greeting_requires_launch_permission_and_exact_template(monkeypatch):
    from apps.api.modules import meta_client
    from unittest.mock import AsyncMock
    sender = AsyncMock(return_value="wamid.synthetic")
    monkeypatch.setattr(meta_client, "_send_message", sender)
    settings = load_settings().model_copy(update={
        "website_intake_enabled": True, "meta_outbound_enabled": True,
        "meta_access_token": "synthetic", "meta_graph_api_version": "v23.0",
        "whatsapp_pilot_phone_number_id": "1234567",
        "whatsapp_public_intake_enabled": False,
        "website_greeting_template": "counsel_website_enquiry", "website_greeting_language": "en_US",
    })
    async def run():
        with pytest.raises(meta_client.MetaRejectedError):
            await meta_client.send_approved_template(settings, "923000000088", "counsel_website_enquiry", "en_US")
        public = settings.model_copy(update={"whatsapp_public_intake_enabled": True})
        with pytest.raises(meta_client.MetaRejectedError):
            await meta_client.send_approved_template(public, "923000000088", "unapproved_other", "en_US")
        assert await meta_client.send_approved_template(public, "923000000088", "counsel_website_enquiry", "en_US") == "wamid.synthetic"
        sender.assert_awaited_once()
    asyncio.run(run())


@pytest.mark.parametrize("window_open", [True, False])
def test_website_freeform_rechecks_window_without_template_approval(monkeypatch, window_open):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from apps.api.modules import website_intake, meta_client
    from apps.api.modules.intake_service import NeedsReview
    monkeypatch.setenv("WEBSITE_GREETING_ENABLED", "false")
    monkeypatch.setattr(website_intake, "reply_window_open", AsyncMock(return_value=window_open))
    text_send = AsyncMock(return_value="wamid.window-test")
    template_send = AsyncMock()
    monkeypatch.setattr(meta_client, "send_approved_text", text_send)
    monkeypatch.setattr(meta_client, "send_approved_template", template_send)
    settings = SimpleNamespace(website_intake_enabled=True, website_greeting_template="pending",
                               website_greeting_language="en_US", website_greeting_body="Enquiry received")
    message = SimpleNamespace(conversation_id="thread", provider_message_id=None, state="approved",
                              kind="template", body=settings.website_greeting_body)
    conversation = SimpleNamespace(enquiry_id="enquiry", status="open", wa_id="923000000099")
    db = SimpleNamespace(get=AsyncMock(side_effect=[message, conversation]), commit=AsyncMock())
    job = SimpleNamespace(payload={"message_id":"message", "template":"pending", "language":"en_US"})
    async def run():
        if window_open:
            await website_intake.send_greeting(db, job, SimpleNamespace(id="enquiry"), settings)
            assert message.kind == "text" and message.state == "sent"
            text_send.assert_awaited_once()
        else:
            with pytest.raises(NeedsReview, match="No open reply window"):
                await website_intake.send_greeting(db, job, SimpleNamespace(id="enquiry"), settings)
            text_send.assert_not_awaited()
            assert message.state == "approved"
        template_send.assert_not_awaited()
    asyncio.run(run())


@pytest.mark.parametrize("age_hours,same_sender,same_business,expected", [
    (1, True, True, True), (25, True, True, False),
    (1, False, True, False), (1, True, False, False), (-2, True, True, False)])
def test_reply_window_across_archived_cases_is_recipient_scoped(age_hours, same_sender, same_business, expected):
    from datetime import datetime, timedelta, timezone
    from apps.api.db.models import Conversation
    from apps.api.modules.inbox_service import reply_window_open
    async def run():
        await init_db()
        async with AsyncSessionLocal() as db:
            suffix = str(uuid4())
            current = Conversation(phone_number_id=suffix, wa_id=suffix)
            old = Conversation(phone_number_id=suffix if same_business else "other-"+suffix,
                               wa_id=suffix if same_sender else "other-"+suffix,
                               archived_at=datetime.now(timezone.utc), status="archived")
            db.add_all([current, old])
            await db.flush()
            event_id = "wamid."+suffix
            db.add(ConversationMessage(conversation_id=old.id, direction="inbound", provider_message_id=event_id))
            db.add(ProviderEvent(provider="whatsapp", event_key=suffix, resource_id=event_id,
                                 payload={"timestamp":str((datetime.now(timezone.utc)-timedelta(hours=age_hours)).timestamp())}))
            await db.flush()
            assert await reply_window_open(db, current, recipient_scope=True) is expected
            assert await reply_window_open(db, current) is False
            await db.rollback()
    asyncio.run(run())
