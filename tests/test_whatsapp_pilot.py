"""Signed Meta webhook and synthetic WhatsApp intake pilot contracts."""

import asyncio
import hashlib
import hmac
import json
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from apps.api.db.init_db import init_db
from apps.api.db.models import Enquiry, ProviderEvent, ProviderLink
from apps.api.db.session import AsyncSessionLocal
from apps.api.main import app
from apps.api.modules.intake_service import process_one_event
from apps.api.core.config import load_settings


ROUTE = "/api/integrations/meta/whatsapp/webhook"
SECRET = "test-meta-app-secret"
PHONE_ID = "788545871008094"
SENDER = "923181212059"
client = TestClient(app)


def configure(monkeypatch):
    monkeypatch.setenv("PROVIDER_SYNC_ENABLED", "true")
    monkeypatch.setenv("COMPOSIO_API_KEY", "fake-key")
    monkeypatch.setenv("COMPOSIO_ASANA_ACCOUNT_ID", "fake-asana")
    monkeypatch.setenv("COMPOSIO_SHAREPOINT_ACCOUNT_ID", "fake-sharepoint")
    monkeypatch.setenv("META_WEBHOOK_APP_SECRET", SECRET)
    monkeypatch.setenv("META_WEBHOOK_VERIFY_TOKEN", "test-verify-token")
    monkeypatch.setenv("WHATSAPP_PILOT_PHONE_NUMBER_ID", PHONE_ID)
    monkeypatch.setenv("WHATSAPP_PILOT_SENDER_WA_ID", SENDER)
    monkeypatch.setenv("ASANA_INTAKE_OWNER_ID", "usr-test-staff-001")
    monkeypatch.setenv("INTAKE_FIRST_CONTACT_MINUTES", "10")
    return load_settings()


def payload(message_id: str, sender: str = SENDER, phone_id: str = PHONE_ID):
    return {"object": "whatsapp_business_account", "entry": [{"id": "waba-test", "changes": [{
        "field": "messages", "value": {"messaging_product": "whatsapp",
        "metadata": {"phone_number_id": phone_id},
        "contacts": [{"wa_id": sender, "profile": {"name": "Pilot Contact"}}],
        "messages": [{"id": message_id, "from": sender, "timestamp": "1792130000",
                      "type": "text", "text": {"body": "Synthetic consultation request"}}],
    }}]}]}


def post_signed(body: bytes):
    signature = hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
    return client.post(ROUTE, content=body,
                       headers={"X-Hub-Signature-256": f"sha256={signature}"})


def test_meta_challenge_signature_scope_and_duplicate(monkeypatch):
    asyncio.run(init_db())
    configure(monkeypatch)
    assert client.get(ROUTE, params={"hub.mode": "subscribe", "hub.verify_token": "bad",
                                      "hub.challenge": "123"}).status_code == 403
    verified = client.get(ROUTE, params={"hub.mode": "subscribe",
                                         "hub.verify_token": "test-verify-token", "hub.challenge": "123"})
    assert verified.status_code == 200 and verified.text == "123"

    message_id = f"wamid.{uuid.uuid4().hex}"
    body = json.dumps(payload(message_id)).encode()
    assert client.post(ROUTE, content=body).status_code == 401
    assert client.post(ROUTE, content=body,
                       headers={"X-Hub-Signature-256": "sha256=bad"}).status_code == 401
    assert post_signed(body).json() == {"accepted": 1}
    assert post_signed(body).json() == {"accepted": 0}
    assert post_signed(json.dumps(payload(f"wamid.{uuid.uuid4().hex}", sender="923000000000")).encode()).json() == {"accepted": 0}
    assert post_signed(json.dumps(payload(f"wamid.{uuid.uuid4().hex}", phone_id="other-phone")).encode()).json() == {"accepted": 0}
    assert post_signed(b'{"object":"whatsapp_business_account","entry":[{"changes":null}]}').json() == {"accepted": 0}
    assert client.post(ROUTE, content=b"x" * 65537,
                       headers={"X-Hub-Signature-256": "sha256=bad"}).status_code == 413

    async def verify():
        async with AsyncSessionLocal() as session:
            event = (await session.execute(select(ProviderEvent).where(
                ProviderEvent.provider == "whatsapp", ProviderEvent.resource_id == message_id))).scalars().one()
            assert event.payload["body"] == "Synthetic consultation request"
            event.state = "done"
            await session.commit()
    asyncio.run(verify())


def test_inbound_pilot_creates_one_enquiry_and_reviews_repeat_contact(monkeypatch):
    asyncio.run(init_db())
    settings = configure(monkeypatch)
    first_id = f"wamid.{uuid.uuid4().hex}"
    assert post_signed(json.dumps(payload(first_id)).encode()).json() == {"accepted": 1}
    assert asyncio.run(process_one_event(settings))

    async def verify_first():
        async with AsyncSessionLocal() as session:
            link = (await session.execute(select(ProviderLink).where(
                ProviderLink.provider == "whatsapp", ProviderLink.external_id == first_id))).scalars().one()
            enquiry = await session.get(Enquiry, link.enquiry_id)
            assert enquiry.is_test and enquiry.source_channel == "whatsapp"
            assert enquiry.original_request == "Synthetic consultation request"
            assert enquiry.owner_id == "usr-test-staff-001"
            assert enquiry.next_action_due is not None
    asyncio.run(verify_first())

    second_id = f"wamid.{uuid.uuid4().hex}"
    assert post_signed(json.dumps(payload(second_id)).encode()).json() == {"accepted": 1}
    assert asyncio.run(process_one_event(settings))

    async def verify_review():
        async with AsyncSessionLocal() as session:
            second = (await session.execute(select(ProviderEvent).where(
                ProviderEvent.provider == "whatsapp", ProviderEvent.resource_id == second_id))).scalars().one()
            assert second.state == "review"
            assert (await session.execute(select(Enquiry).where(
                Enquiry.source_channel == "whatsapp"))).scalars().all()
    asyncio.run(verify_review())


def test_additional_pilot_sender_is_accepted_but_other_numbers_are_not(monkeypatch):
    asyncio.run(init_db())
    configure(monkeypatch)
    monkeypatch.setenv("WHATSAPP_PILOT_ADDITIONAL_SENDERS", "923406096993")
    ids = []
    for sender in (SENDER, "923406096993"):
        message_id = f"wamid.{uuid.uuid4().hex}"
        ids.append(message_id)
        body = json.dumps(payload(message_id, sender=sender)).encode()
        assert post_signed(body).json() == {"accepted": 1}
    body = json.dumps(payload(f"wamid.{uuid.uuid4().hex}", sender="923000000000")).encode()
    assert post_signed(body).json() == {"accepted": 0}

    async def finish_events():
        async with AsyncSessionLocal() as session:
            events = (await session.execute(select(ProviderEvent).where(ProviderEvent.resource_id.in_(ids)))).scalars().all()
            for event in events:
                event.state = "done"
            await session.commit()
    asyncio.run(finish_events())
