"""Tests for M5: tenant-scoped WhatsApp onboarding, webhook routing, inbox, send policy, timeout, and disconnect."""

import asyncio
import hashlib
import hmac
import json
from datetime import timedelta

import httpx
from fastapi.testclient import TestClient

from apps.api.core import workspace_identity
from apps.api.db.models import utcnow
from apps.api.db.session import AsyncSessionLocal
from apps.api.db.workspace_crm import WorkspaceConversation
from apps.api.main import app
from apps.api.modules import workspace_jobs
from apps.api.modules.providers import meta as meta_provider

TEST_FIRM = {
    "name": "Fictional Elm", "jurisdiction": "GB", "currency": "GBP",
    "locale": "en-GB", "timezone": "Europe/London", "preview_acknowledgement": "fictional-preview-v1",
}


def _mock_neon(monkeypatch, suffix):
    monkeypatch.setenv("FIRM_WORKSPACES_ENABLED", "true")
    monkeypatch.setenv("NEON_WORKSPACE_AUTH_URL", f"https://auth.fake.neon.tech/{suffix}/auth")

    async def neon_session(url, cookie):
        name = cookie.split("=", 1)[1]
        return {"user": {"id": name, "name": name, "email": f"{name}@example.test", "emailVerified": True}}

    monkeypatch.setattr(workspace_identity, "neon_session", neon_session)


def _auth(name):
    return {"Authorization": "NeonWorkspaceSession", "Cookie": "__Secure-neon-auth.session_token=" + name}


def _sign(secret: str, payload: dict) -> tuple[bytes, dict[str, str]]:
    raw = json.dumps(payload).encode("utf-8")
    sig = "sha256=" + hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    return raw, {"X-Hub-Signature-256": sig, "Content-Type": "application/json"}


async def _run_jobs():
    async with AsyncSessionLocal() as session:
        await workspace_jobs.run_due_jobs(session, now=utcnow())


def test_two_firm_whatsapp_routing_inbox_timeout_and_disconnect(monkeypatch):
    _mock_neon(monkeypatch, "m5-wa")
    monkeypatch.setenv("META_APP_ID", "meta-app-1")
    monkeypatch.setenv("META_APP_SECRET", "meta-secret-1")
    monkeypatch.setenv("META_WEBHOOK_VERIFY_TOKEN", "verify-tok-1")

    async def fake_exchange(code, **kwargs):
        return {"access_token": f"tok-{code}"}

    async def fake_fetch_phone(waba_id, phone_number_id, token, **kwargs):
        return {"id": phone_number_id, "display_phone_number": "+447700900000"}

    async def fake_subscribe(waba_id, token, **kwargs):
        return {"success": True}

    sent_calls = []
    send_mode = {"mode": "ok"}

    async def fake_send(phone_number_id, token, payload, idempotency_hint, **kwargs):
        sent_calls.append((phone_number_id, token, payload, idempotency_hint))
        if send_mode["mode"] == "timeout":
            raise httpx.ReadTimeout("Meta timed out")
        return {"messages": [{"id": f"wamid.out.{len(sent_calls)}"}]}

    monkeypatch.setattr(meta_provider, "exchange_embedded_signup_code", fake_exchange)
    monkeypatch.setattr(meta_provider, "fetch_phone_number", fake_fetch_phone)
    monkeypatch.setattr(meta_provider, "subscribe_app", fake_subscribe)
    monkeypatch.setattr(meta_provider, "send_message", fake_send)

    owner_a, owner_b = _auth("m5-owner-a"), _auth("m5-owner-b")

    with TestClient(app) as client:
        firm_a = client.post("/api/workspaces", headers=owner_a, json=TEST_FIRM).json()
        firm_b = client.post("/api/workspaces", headers=owner_b, json=TEST_FIRM).json()
        root_a = f"/api/workspaces/{firm_a['organization_id']}"
        root_b = f"/api/workspaces/{firm_b['organization_id']}"

        # Webhook verification handshake
        assert client.get("/api/webhooks/meta/workspace?hub.mode=subscribe&hub.verify_token=bad&hub.challenge=123").status_code == 403
        ok_chal = client.get("/api/webhooks/meta/workspace?hub.mode=subscribe&hub.verify_token=verify-tok-1&hub.challenge=abc")
        assert ok_chal.status_code == 200 and ok_chal.text == "abc"

        # Connect Firm A (10001) and Firm B (20002); Firm B cannot steal 10001.
        assert client.get(root_a + "/whatsapp/status", headers=owner_a).json()["status"] == "not_started"
        c_a = client.post(root_a + "/whatsapp/connect", headers=owner_a, json={
            "code": "code-a", "waba_id": "waba-a", "phone_number_id": "10001",
        })
        assert c_a.status_code == 200 and c_a.json()["status"] == "connected"
        assert client.post(root_b + "/whatsapp/connect", headers=owner_b, json={
            "code": "code-b", "waba_id": "waba-b", "phone_number_id": "10001",
        }).status_code == 409
        c_b = client.post(root_b + "/whatsapp/connect", headers=owner_b, json={
            "code": "code-b", "waba_id": "waba-b", "phone_number_id": "20002",
        })
        assert c_b.status_code == 200 and c_b.json()["status"] == "connected"

        # Spoofed signature -> 401
        webhook_payload = {
            "entry": [{
                "changes": [
                    {"value": {
                        "metadata": {"phone_number_id": "10001"},
                        "contacts": [{"wa_id": "447700900111", "profile": {"name": "Alice WA"}}],
                        "messages": [{"id": "wamid.in.a1", "from": "447700900111", "type": "text", "text": {"body": "Hello Firm A"}}],
                    }},
                    {"value": {
                        "metadata": {"phone_number_id": "20002"},
                        "contacts": [{"wa_id": "447700900111", "profile": {"name": "Alice WA B"}}],
                        "messages": [{"id": "wamid.in.b1", "from": "447700900111", "type": "text", "text": {"body": "Hello Firm B"}}],
                    }},
                    {"value": {
                        "metadata": {"phone_number_id": "99999"},
                        "messages": [{"id": "wamid.in.unknown", "from": "447700900999", "type": "text", "text": {"body": "Drop me"}}],
                    }},
                ],
            }],
        }
        raw, signed_headers = _sign("meta-secret-1", webhook_payload)
        assert client.post("/api/webhooks/meta/workspace", content=raw,
                           headers={"X-Hub-Signature-256": "sha256=deadbeef"}).status_code == 401

        wh = client.post("/api/webhooks/meta/workspace", content=raw, headers=signed_headers)
        assert wh.status_code == 200 and wh.json() == {"received": 2, "dropped": 1}
        # Replay same webhook -> 0 new events.
        wh_replay = client.post("/api/webhooks/meta/workspace", content=raw, headers=signed_headers)
        assert wh_replay.status_code == 200 and wh_replay.json()["received"] == 0

        asyncio.run(_run_jobs())

        convs_a = client.get(root_a + "/conversations", headers=owner_a).json()
        convs_b = client.get(root_b + "/conversations", headers=owner_b).json()
        assert len(convs_a) == 1 and len(convs_b) == 1
        assert convs_a[0]["id"] != convs_b[0]["id"]
        assert client.get(f"{root_b}/conversations/{convs_a[0]['id']}", headers=owner_b).status_code == 404

        thread_a = client.get(f"{root_a}/conversations/{convs_a[0]['id']}", headers=owner_a).json()
        assert [m["body"] for m in thread_a["messages"]] == ["Hello Firm A"]

        # Add note, mark read, concurrent send version conflict -> 409, valid send -> queued -> sent.
        assert client.post(f"{root_a}/conversations/{convs_a[0]['id']}/notes", headers=owner_a,
                           json={"body": "Internal review note"}).status_code == 201
        assert client.post(f"{root_a}/conversations/{convs_a[0]['id']}/messages", headers=owner_a,
                           json={"version": 99, "body": "Stale"}).status_code == 409

        # Timeout on send -> message becomes unknown, NOT retried; reconcile -> failed.
        send_mode["mode"] = "timeout"
        queued = client.post(f"{root_a}/conversations/{convs_a[0]['id']}/messages",
                             headers={**owner_a, "Idempotency-Key": "send-timeout-1"},
                             json={"version": thread_a["version"], "body": "Reply 1"})
        assert queued.status_code == 202 and queued.json()["status"] == "queued"
        asyncio.run(_run_jobs())
        after_timeout = client.get(f"{root_a}/conversations/{convs_a[0]['id']}", headers=owner_a).json()
        unknown_msg = next(m for m in after_timeout["messages"] if m["id"] == queued.json()["id"])
        assert unknown_msg["status"] == "unknown"
        assert len(sent_calls) == 1
        # Running jobs again does NOT resend unknown message.
        asyncio.run(_run_jobs())
        assert len(sent_calls) == 1
        reconciled = client.post(
            f"{root_a}/conversations/{convs_a[0]['id']}/messages/{unknown_msg['id']}/reconcile",
            headers=owner_a,
        )
        assert reconciled.status_code == 200 and reconciled.json()["status"] == "failed"

        # Normal send succeeds, and status webhook updates to delivered.
        send_mode["mode"] = "ok"
        sent = client.post(f"{root_a}/conversations/{convs_a[0]['id']}/messages",
                           headers={**owner_a, "Idempotency-Key": "send-ok-2"},
                           json={"version": after_timeout["version"], "body": "Reply 2"}).json()
        asyncio.run(_run_jobs())
        after_ok = client.get(f"{root_a}/conversations/{convs_a[0]['id']}", headers=owner_a).json()
        out_msg = next(m for m in after_ok["messages"] if m["id"] == sent["id"])
        assert out_msg["status"] == "sent" and out_msg["provider_message_id"]

        st_raw, st_headers = _sign("meta-secret-1", {
            "entry": [{"changes": [{"value": {
                "metadata": {"phone_number_id": "10001"},
                "statuses": [{"id": out_msg["provider_message_id"], "status": "delivered", "timestamp": "1700000000"}],
            }}]}],
        })
        assert client.post("/api/webhooks/meta/workspace", content=st_raw, headers=st_headers).status_code == 200
        asyncio.run(_run_jobs())
        after_dlv = client.get(f"{root_a}/conversations/{convs_a[0]['id']}", headers=owner_a).json()
        assert next(m for m in after_dlv["messages"] if m["id"] == sent["id"])["status"] == "delivered"

        # Closed 24h window rejects free text, accepts approved template.
        async def expire_window():
            async with AsyncSessionLocal() as session:
                conv = await session.get(WorkspaceConversation, convs_a[0]["id"])
                conv.last_inbound_at = utcnow() - timedelta(hours=25)
                await session.commit()

        asyncio.run(expire_window())
        assert client.post(f"{root_a}/conversations/{convs_a[0]['id']}/messages", headers=owner_a,
                           json={"version": after_dlv["version"], "body": "Late free text"}).status_code == 422

        tpl = client.post(root_a + "/templates", headers=owner_a, json={
            "name": "Reopen", "channel": "whatsapp", "body": "Please reply", "meta_template_name": "reopen_v1",
        }).json()
        client.patch(f"{root_a}/templates/{tpl['id']}/approve", headers=owner_a)
        tpl_send = client.post(f"{root_a}/conversations/{convs_a[0]['id']}/messages",
                               headers={**owner_a, "Idempotency-Key": "send-tpl-3"},
                               json={"version": after_dlv["version"], "template_id": tpl["id"]})
        assert tpl_send.status_code == 202

        # Disconnect blocks queued sends and drops future webhooks.
        assert client.post(root_a + "/whatsapp/disconnect", headers=owner_a).json()["status"] == "disconnected"
        blocked_jobs = client.get(root_a + "/jobs?state=blocked", headers=owner_a).json()
        assert len(blocked_jobs) >= 1
        assert client.post("/api/webhooks/meta/workspace", content=st_raw, headers=st_headers).json()["dropped"] == 1
