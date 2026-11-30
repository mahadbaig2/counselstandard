"""Tests for M8: overview metrics, invoiced pilot entitlements, suspended read-only, and support grants."""

from fastapi.testclient import TestClient

from apps.api.core import workspace_identity
from apps.api.main import app

TEST_FIRM = {
    "name": "Fictional Larch", "jurisdiction": "GB", "currency": "GBP",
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


def test_entitlements_suspended_readonly_and_support_grants(monkeypatch):
    _mock_neon(monkeypatch, "m8-ops")
    monkeypatch.setenv("OPERATOR_API_TOKEN", "op-secret-token-1")
    monkeypatch.setenv("SUPPORT_EMAIL", "ops@counselstandard.test")

    owner, staff = _auth("m8-owner"), _auth("m8-staff")
    op_headers = {"Authorization": "Bearer op-secret-token-1"}

    with TestClient(app) as client:
        firm = client.post("/api/workspaces", headers=owner, json=TEST_FIRM).json()
        org_id = firm["organization_id"]
        root = f"/api/workspaces/{org_id}"

        # Operator auth checks
        assert client.put(f"/api/operator/workspaces/{org_id}/subscription",
                          headers={"Authorization": "Bearer wrong"}, json={"plan": "pilot"}).status_code == 401

        # Set seat limit = 1 -> invitation accept blocked with 402
        sub = client.put(f"/api/operator/workspaces/{org_id}/subscription", headers=op_headers, json={
            "plan": "pilot", "status": "active", "seats": 1, "whatsapp_numbers": 0,
            "ai_monthly_budget": 50, "invoice_reference": "INV-2026-01",
        })
        assert sub.status_code == 200 and sub.json()["invoice_reference"] == "INV-2026-01"

        inv = client.post(root + "/invitations", headers=owner,
                          json={"email": "m8-staff@example.test", "role": "staff"}).json()
        assert client.post("/api/workspaces/invitations/accept", headers=staff,
                           json={"token": inv["token"]}).status_code == 402

        # WhatsApp number limit = 0 -> connect blocked with 402
        monkeypatch.setenv("META_APP_ID", "app-1")
        monkeypatch.setenv("META_APP_SECRET", "sec-1")
        assert client.post(root + "/whatsapp/connect", headers=owner, json={
            "code": "c", "waba_id": "w", "phone_number_id": "90001",
        }).status_code == 402

        # Billing summary includes support email & usage
        billing = client.get(root + "/billing", headers=owner).json()
        assert billing["used_seats"] == 1 and billing["seats"] == 1
        assert billing["support_email"] == "ops@counselstandard.test"

        # Seed a contact and enquiry, transition to contacted to verify overview metrics
        c = client.post(root + "/contacts", headers=owner, json={"full_name": "Metric Client"}).json()
        e = client.post(root + "/enquiries", headers={**owner, "Idempotency-Key": "m8-enq-1"},
                        json={"contact_id": c["id"], "original_request": "Check metrics"}).json()
        client.patch(f"{root}/enquiries/{e['id']}", headers=owner, json={"stage": "contacted", "version": 1})
        ov = client.get(root + "/overview", headers=owner).json()
        assert ov["median_first_response_seconds"] is not None
        assert "unanswered_conversations" in ov and "provider_health" in ov and "job_backlog" in ov

        # Operator diagnostics without content grant -> no content
        diag1 = client.get(f"/api/operator/workspaces/{org_id}/diagnostics",
                           headers={**op_headers, "X-Support-User-Id": "sup-1"}).json()
        assert diag1["content_access_granted"] is False
        assert "recent_enquiries" not in diag1

        # Grant content support access -> diagnostics includes recent enquiries; revoke -> stops access
        grant = client.post(root + "/support-grants", headers=owner, json={
            "support_user_id": "sup-1", "scope": "content", "ttl_hours": 12,
        })
        assert grant.status_code == 201
        diag2 = client.get(f"/api/operator/workspaces/{org_id}/diagnostics",
                           headers={**op_headers, "X-Support-User-Id": "sup-1"}).json()
        assert diag2["content_access_granted"] is True and len(diag2["recent_enquiries"]) == 1
        assert client.delete(f"{root}/support-grants/{grant.json()['id']}", headers=owner).status_code == 200
        diag3 = client.get(f"/api/operator/workspaces/{org_id}/diagnostics",
                           headers={**op_headers, "X-Support-User-Id": "sup-1"}).json()
        assert diag3["content_access_granted"] is False

        # Suspend subscription -> reads still 200, writes return 403
        assert client.put(f"/api/operator/workspaces/{org_id}/subscription", headers=op_headers, json={
            "plan": "pilot", "status": "suspended", "seats": 5, "whatsapp_numbers": 1, "ai_monthly_budget": 50,
        }).status_code == 200
        assert client.get(root + "/contacts", headers=owner).status_code == 200
        assert client.post(root + "/contacts", headers=owner, json={"full_name": "Blocked"}).status_code == 403
