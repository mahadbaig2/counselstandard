"""Tests for M1: workspace roles, suspension, settings, services, and templates."""

from fastapi.testclient import TestClient

from apps.api.core import workspace_identity
from apps.api.main import app

TEST_FIRM = {
    "name": "Fictional Oak", "jurisdiction": "GB", "currency": "GBP",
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


def test_workspace_roles_permissions_and_suspension(monkeypatch):
    _mock_neon(monkeypatch, "m1-roles")
    owner, admin, lawyer, reviewer, staff, outsider = map(
        _auth, ("m1-owner", "m1-admin", "m1-lawyer", "m1-reviewer", "m1-staff", "m1-outsider"),
    )

    with TestClient(app) as client:
        firm = client.post("/api/workspaces", headers=owner, json=TEST_FIRM).json()
        org_id = firm["organization_id"]
        root = f"/api/workspaces/{org_id}"
        accept = "/api/workspaces/invitations/accept"

        for email_name, role, headers in [
            ("m1-admin", "admin", admin),
            ("m1-lawyer", "lawyer", lawyer),
            ("m1-reviewer", "reviewer", reviewer),
            ("m1-staff", "staff", staff),
        ]:
            inv = client.post(root + "/invitations", headers=owner, json={
                "email": f"{email_name}@example.test", "role": role,
            })
            assert inv.status_code == 201, inv.text
            assert client.post(accept, headers=headers, json={"token": inv.json()["token"]}).status_code == 200

        team = client.get(root + "/team", headers=admin).json()
        by_name = {m["name"]: m for m in team["members"]}
        assert "firm:billing:manage" in by_name["m1-owner"]["permissions"]
        assert "firm:billing:manage" not in by_name["m1-admin"]["permissions"]
        assert "firm:settings:write" in by_name["m1-admin"]["permissions"]
        assert "firm:approvals:review" in by_name["m1-reviewer"]["permissions"]
        assert "firm:matters:write" in by_name["m1-lawyer"]["permissions"]

        # Follow-up review uses firm:approvals:review rather than firm:settings:write.
        contact = client.post(root + "/contacts", headers=staff, json={"full_name": "Fictional Client"}).json()
        enquiry = client.post(
            root + "/enquiries",
            headers={**staff, "Idempotency-Key": "m1-enq-001"},
            json={"contact_id": contact["id"], "original_request": "Need review"},
        ).json()
        draft = client.post(root + "/follow-up-drafts", headers=staff, json={
            "enquiry_id": enquiry["id"], "enquiry_version": enquiry["version"], "body": "Draft reply",
        }).json()
        assert client.patch(f"{root}/follow-up-drafts/{draft['id']}/review", headers=staff,
                            json={"decision": "approved"}).status_code == 403
        assert len(client.get(root + "/follow-up-drafts", headers=reviewer).json()) == 1
        assert client.patch(f"{root}/follow-up-drafts/{draft['id']}/review", headers=reviewer,
                            json={"decision": "approved"}).json()["decision"] == "approved"

        # Suspension: admin cannot suspend (403); outsider gets 404; owner suspends & unsuspends.
        assert client.patch(root + "/suspension", headers=admin, json={"suspended": True}).status_code == 403
        assert client.patch(root + "/suspension", headers=outsider, json={"suspended": True}).status_code == 404
        assert client.patch(root + "/suspension", headers=owner, json={"suspended": True}).json()["suspended"] is True
        assert client.get(root, headers=owner).status_code == 404
        assert client.get("/api/workspaces", headers=owner).json() == []
        assert client.patch(root + "/suspension", headers=owner, json={"suspended": False}).json()["suspended"] is False
        assert client.get(root, headers=owner).status_code == 200


def test_workspace_settings_services_and_templates_isolated(monkeypatch):
    _mock_neon(monkeypatch, "m1-config")
    owner_a, owner_b, staff_a = map(_auth, ("m1-owner-a", "m1-owner-b", "m1-staff-a"))

    with TestClient(app) as client:
        firm_a = client.post("/api/workspaces", headers=owner_a, json=TEST_FIRM).json()
        firm_b = client.post("/api/workspaces", headers=owner_b, json=TEST_FIRM).json()
        root_a = f"/api/workspaces/{firm_a['organization_id']}"
        root_b = f"/api/workspaces/{firm_b['organization_id']}"

        inv = client.post(root_a + "/invitations", headers=owner_a, json={
            "email": "m1-staff-a@example.test", "role": "staff",
        }).json()
        assert client.post("/api/workspaces/invitations/accept", headers=staff_a,
                           json={"token": inv["token"]}).status_code == 200

        staff_a_id = next(m["id"] for m in client.get(root_a + "/team", headers=owner_a).json()["members"]
                          if m["name"] == "m1-staff-a")
        other_owner_id = client.get(root_b + "/matter-assignees", headers=owner_b).json()[0]["id"]

        # Settings update with business hours, country, default_assignee, and version conflict.
        bad_hours = {
            **TEST_FIRM, "country": "GB", "settings_version": 1,
            "business_hours": {"mon": {"open": "18:00", "close": "09:00"}},
        }
        assert client.put(root_a + "/settings", headers=owner_a, json=bad_hours).status_code == 422
        assert client.put(root_a + "/settings", headers=owner_a, json={
            **TEST_FIRM, "country": "GB", "default_assignee": other_owner_id, "settings_version": 1,
        }).status_code == 422
        valid_update = {
            **TEST_FIRM, "name": "Fictional Oak LLP", "country": "GB",
            "default_assignee": staff_a_id,
            "business_hours": {"mon": {"open": "09:00", "close": "17:30"}, "sun": None},
            "settings_version": 1,
        }
        assert client.put(root_a + "/settings", headers=staff_a, json=valid_update).status_code == 403
        assert client.put(root_a + "/settings", headers=owner_b, json=valid_update).status_code == 404
        saved = client.put(root_a + "/settings", headers=owner_a, json=valid_update)
        assert saved.status_code == 200, saved.text
        assert saved.json()["settings_version"] == 2
        assert saved.json()["business_hours"]["mon"] == {"open": "09:00", "close": "17:30"}
        assert saved.json()["business_hours"]["sun"] is None
        assert client.put(root_a + "/settings", headers=owner_a, json=valid_update).status_code == 409

        # Services: unique code per firm, versioned updates, isolated across firms.
        svc_a = client.post(root_a + "/services", headers=owner_a, json={"code": "IMM-01", "name": "Visa Review"})
        assert svc_a.status_code == 201, svc_a.text
        assert client.post(root_a + "/services", headers=owner_a,
                           json={"code": "IMM-01", "name": "Duplicate"}).status_code == 409
        assert client.post(root_b + "/services", headers=owner_b,
                           json={"code": "IMM-01", "name": "Firm B Visa"}).status_code == 201
        assert client.patch(f"{root_b}/services/{svc_a.json()['id']}", headers=owner_b,
                            json={"name": "Hijack", "active": False, "version": 1}).status_code == 404
        upd_svc = client.patch(f"{root_a}/services/{svc_a.json()['id']}", headers=owner_a,
                               json={"name": "Visa Advice", "active": False, "version": 1})
        assert upd_svc.status_code == 200 and upd_svc.json()["version"] == 2
        assert client.patch(f"{root_a}/services/{svc_a.json()['id']}", headers=owner_a,
                            json={"name": "Stale", "active": True, "version": 1}).status_code == 409

        # Templates: draft -> approve -> revise -> approve, non-admin sees only current approved.
        t1 = client.post(root_a + "/templates", headers=owner_a, json={
            "name": "Ack", "channel": "whatsapp", "body": "Hello v1", "meta_template_name": "ack_v1",
        }).json()
        assert client.get(root_a + "/templates", headers=staff_a).json() == []
        assert client.patch(f"{root_a}/templates/{t1['id']}/approve", headers=owner_a).json()["approved_at"] is not None
        assert client.patch(f"{root_a}/templates/{t1['id']}/approve", headers=owner_a).status_code == 409
        t2 = client.post(root_a + "/templates", headers=owner_a, json={
            "name": "Ack", "channel": "whatsapp", "body": "Hello v2", "supersedes_id": t1["id"],
        })
        assert t2.status_code == 201 and t2.json()["version"] == 2
        # Duplicate revision of t1 is blocked.
        assert client.post(root_a + "/templates", headers=owner_a, json={
            "name": "Ack", "channel": "whatsapp", "body": "Dup", "supersedes_id": t1["id"],
        }).status_code == 409
        assert [row["version"] for row in client.get(root_a + "/templates", headers=staff_a).json()] == [1]
        assert client.patch(f"{root_a}/templates/{t2.json()['id']}/approve", headers=owner_a).status_code == 200
        assert [row["version"] for row in client.get(root_a + "/templates", headers=staff_a).json()] == [2]
        assert client.get(root_b + "/templates", headers=owner_b).json() == []


def test_legacy_pilot_routes_return_404_when_contained(monkeypatch):
    monkeypatch.setenv("FIRM_WORKSPACES_ENABLED", "false")
    monkeypatch.setenv("LEGACY_PILOT_ENABLED", "false")
    with TestClient(app) as client:
        assert client.get("/api/contacts").status_code == 404
        assert client.get("/mcp").status_code == 404
        assert client.get("/health").status_code == 200
