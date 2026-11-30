"""Tests for M4: durable jobs, connection/grant revocation checks, intake failure alerts, secrets, and email notifications."""

import asyncio
from datetime import timedelta

from cryptography.fernet import Fernet
from fastapi import HTTPException
from fastapi.testclient import TestClient

from apps.api.core import secrets as secret_box, workspace_identity
from apps.api.db.models import utcnow
from apps.api.db.session import AsyncSessionLocal
from apps.api.db.workspace_crm import WorkspaceProviderConnection, WorkspaceResourceGrant
from apps.api.main import app
from apps.api.modules import workspace_jobs

TEST_FIRM = {
    "name": "Fictional Pine", "jurisdiction": "GB", "currency": "GBP",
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


def test_provider_encryption_requires_key_outside_test(monkeypatch):
    monkeypatch.delenv("PROVIDER_ENCRYPTION_KEY", raising=False)
    monkeypatch.setenv("ENVIRONMENT", "staging")
    try:
        secret_box.encrypt_secret("top-secret-token")
        assert False, "Expected HTTPException 503"
    except HTTPException as exc:
        assert exc.status_code == 503

    key = Fernet.generate_key().decode("ascii")
    monkeypatch.setenv("PROVIDER_ENCRYPTION_KEY", key)
    blob = secret_box.encrypt_secret("top-secret-token")
    assert b"top-secret-token" not in blob
    assert secret_box.decrypt_secret(blob) == "top-secret-token"


def test_durable_jobs_backoff_dead_letter_revocation_and_replay(monkeypatch):
    _mock_neon(monkeypatch, "m4-jobs")
    owner_a, owner_b, staff_a = map(_auth, ("m4-owner-a", "m4-owner-b", "m4-staff-a"))

    with TestClient(app) as client:
        firm_a = client.post("/api/workspaces", headers=owner_a, json=TEST_FIRM).json()
        firm_b = client.post("/api/workspaces", headers=owner_b, json=TEST_FIRM).json()
        org_a = firm_a["organization_id"]
        root_a = f"/api/workspaces/{org_a}"
        root_b = f"/api/workspaces/{firm_b['organization_id']}"

        inv = client.post(root_a + "/invitations", headers=owner_a, json={"email": "m4-staff-a@example.test", "role": "staff"}).json()
        assert client.post("/api/workspaces/invitations/accept", headers=staff_a, json={"token": inv["token"]}).status_code == 200

        async def seed_jobs():
            async with AsyncSessionLocal() as session:
                conn_dis = WorkspaceProviderConnection(
                    organization_id=org_a, provider="composio_asana", status="disconnected",
                    external_account_id="acc-dis",
                )
                conn_ok = WorkspaceProviderConnection(
                    organization_id=org_a, provider="composio_sharepoint", status="connected",
                    external_account_id="acc-ok",
                )
                session.add_all([conn_dis, conn_ok])
                await session.flush()
                grant_rev = WorkspaceResourceGrant(
                    organization_id=org_a, connection_id=conn_ok.id, resource_type="folder",
                    external_id="fld-1", display_name="Revoked Folder", revoked_at=utcnow(),
                )
                session.add(grant_rev)
                await session.flush()

                j_fail = await workspace_jobs.enqueue(
                    session, org_a, "test.flaky", {"step": 1}, "k-flaky", max_attempts=2,
                )
                j_dup = await workspace_jobs.enqueue(
                    session, org_a, "test.flaky", {"step": 1}, "k-flaky", max_attempts=2,
                )
                assert j_dup.id == j_fail.id
                j_dis = await workspace_jobs.enqueue(
                    session, org_a, "test.ok", {}, "k-dis", connection_id=conn_dis.id,
                )
                j_rev = await workspace_jobs.enqueue(
                    session, org_a, "test.ok", {}, "k-rev", connection_id=conn_ok.id, grant_id=grant_rev.id,
                )
                await session.commit()
                return j_fail.id, j_dis.id, j_rev.id

        fail_id, dis_id, rev_id = asyncio.run(seed_jobs())

        async def flaky_fail(session, job):
            raise RuntimeError("transient provider 502")

        async def ok_handler(session, job):
            raise AssertionError("Blocked jobs must never execute")

        handlers = {"test.flaky": flaky_fail, "test.ok": ok_handler}
        asyncio.run(run_jobs_once(handlers))

        jobs_map = {j["id"]: j for j in client.get(root_a + "/jobs", headers=owner_a).json()}
        assert jobs_map[dis_id]["state"] == "blocked"
        assert jobs_map[rev_id]["state"] == "blocked"
        assert jobs_map[fail_id]["state"] == "failed"
        assert jobs_map[fail_id]["attempts"] == 1

        # Advance time beyond backoff to trigger second failure -> dead.
        asyncio.run(run_jobs_once(handlers, offset_seconds=120))
        jobs_map = {j["id"]: j for j in client.get(root_a + "/jobs?state=dead", headers=owner_a).json()}
        assert fail_id in jobs_map and jobs_map[fail_id]["state"] == "dead"

        # Staff cannot inspect or replay jobs; Firm B gets 404.
        assert client.get(root_a + "/jobs", headers=staff_a).status_code == 403
        assert client.get(root_b + "/jobs", headers=owner_b).json() == []
        assert client.post(f"{root_b}/jobs/{fail_id}/replay", headers=owner_b).status_code == 404

        # Replay dead job and succeed.
        replayed = client.post(f"{root_a}/jobs/{fail_id}/replay", headers=owner_a)
        assert replayed.status_code == 200 and replayed.json()["state"] == "pending"

        async def flaky_succeed(session, job):
            return "succeeded"

        asyncio.run(run_jobs_once({"test.flaky": flaky_succeed, "test.ok": ok_handler}))
        jobs_map = {j["id"]: j for j in client.get(root_a + "/jobs", headers=owner_a).json()}
        assert jobs_map[fail_id]["state"] == "succeeded"


async def run_jobs_once(handlers, offset_seconds: int = 0):
    async with AsyncSessionLocal() as session:
        await workspace_jobs.run_due_jobs(session, now=utcnow() + timedelta(seconds=offset_seconds), handlers=handlers)


def test_intake_failure_alerts_and_email_notification_jobs(monkeypatch):
    _mock_neon(monkeypatch, "m4-intake-email")
    owner = _auth("m4-web-owner")
    sent_emails = []

    async def fake_send_email(**kwargs):
        sent_emails.append(kwargs)
        return {"id": "msg-1"}

    monkeypatch.setattr(workspace_jobs, "send_email", fake_send_email)

    with TestClient(app) as client:
        firm = client.post("/api/workspaces", headers=owner, json=TEST_FIRM).json()
        root = f"/api/workspaces/{firm['organization_id']}"
        assert client.patch(root + "/notifications/preferences", headers=owner,
                            json={"email_notifications": True}).json()["email_notifications"] is True

        rotated = client.post(root + "/website-intake/rotate", headers=owner,
                              json={"consent_text": "I consent.", "expected_version": 0}).json()
        token = {"X-Intake-Token": rotated["token"]}

        # Invalid non-honeypot payload records intake_failed without confidential body.
        bad = client.post(root + "/website-intake/submissions", headers=token, json={
            "submission_id": "sub-bad-001", "full_name": "Visitor", "email": "not-an-email",
            "original_request": "CONFIDENTIAL BODY SHOULD NOT BE IN ALERT",
            "source_url": "https://example.test/form", "consent_version": 1, "consent": True,
        })
        assert bad.status_code == 422

        # Stale consent version records intake_failed too.
        stale = client.post(root + "/website-intake/submissions", headers=token, json={
            "submission_id": "sub-stale-002", "full_name": "Visitor", "email": "v@example.test",
            "original_request": "Sensitive text",
            "source_url": "https://example.test/form", "consent_version": 99, "consent": True,
        })
        assert stale.status_code == 409

        alerts = client.get(root + "/alerts", headers=owner).json()
        failed_alerts = [a for a in alerts if a["kind"] == "intake_failed"]
        assert len(failed_alerts) == 2
        assert all("CONFIDENTIAL" not in (a["detail"] or "") for a in failed_alerts)
        assert client.patch(f"{root}/alerts/{failed_alerts[0]['id']}/read", headers=owner).json() == {"read": True}

        # Valid submission enqueues email.notify job.
        ok = client.post(root + "/website-intake/submissions", headers=token, json={
            "submission_id": "sub-valid-003", "full_name": "Visitor", "email": "v@example.test",
            "original_request": "Hello firm", "source_url": "https://example.test/form",
            "consent_version": 1, "consent": True,
        })
        assert ok.status_code == 202

        # Without email config -> job becomes blocked.
        monkeypatch.delenv("EMAIL_API_URL", raising=False)
        monkeypatch.delenv("EMAIL_API_KEY", raising=False)
        monkeypatch.delenv("EMAIL_FROM", raising=False)
        asyncio.run(run_jobs_once(None))
        blocked = client.get(root + "/jobs?state=blocked", headers=owner).json()
        assert len(blocked) == 1 and "not configured" in (blocked[0]["last_error"] or "")

        # With email config -> replay and send succeeds.
        monkeypatch.setenv("EMAIL_API_URL", "https://api.resend.example.test/emails")
        monkeypatch.setenv("EMAIL_API_KEY", "test-key")
        monkeypatch.setenv("EMAIL_FROM", "alerts@counselstandard.example.test")
        assert client.post(f"{root}/jobs/{blocked[0]['id']}/replay", headers=owner).status_code == 200
        asyncio.run(run_jobs_once(None))
        assert len(sent_emails) == 1
        assert sent_emails[0]["to_email"] == "m4-web-owner@example.test"
        assert len(client.get(root + "/jobs?state=succeeded", headers=owner).json()) == 1
