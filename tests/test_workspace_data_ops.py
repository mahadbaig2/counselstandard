"""Tests for M3: firm JSON export, supervised CSV contact import, and closure requests."""

import json

from fastapi.testclient import TestClient

from apps.api.core import workspace_identity
from apps.api.main import app

TEST_FIRM = {
    "name": "Fictional Maple", "jurisdiction": "GB", "currency": "GBP",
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


def test_export_csv_import_and_closure_isolated(monkeypatch):
    _mock_neon(monkeypatch, "m3-data-ops")
    owner_a, owner_b, admin_a, staff_a = map(_auth, ("m3-owner-a", "m3-owner-b", "m3-admin-a", "m3-staff-a"))

    with TestClient(app) as client:
        firm_a = client.post("/api/workspaces", headers=owner_a, json=TEST_FIRM).json()
        firm_b = client.post("/api/workspaces", headers=owner_b, json=TEST_FIRM).json()
        root_a = f"/api/workspaces/{firm_a['organization_id']}"
        root_b = f"/api/workspaces/{firm_b['organization_id']}"

        for name, role, headers in [("m3-admin-a", "admin", admin_a), ("m3-staff-a", "staff", staff_a)]:
            inv = client.post(root_a + "/invitations", headers=owner_a, json={"email": f"{name}@example.test", "role": role}).json()
            assert client.post("/api/workspaces/invitations/accept", headers=headers, json={"token": inv["token"]}).status_code == 200

        # Seed existing contact in Firm A and Firm B with the same email.
        c_a = client.post(root_a + "/contacts", headers=staff_a, json={
            "full_name": "Existing Client", "email": "existing@example.test", "phone": "+447700900222",
        }).json()
        client.post(root_b + "/contacts", headers=owner_b, json={
            "full_name": "Foreign Client", "email": "existing@example.test", "phone": "+447700900222",
        })
        enq = client.post(root_a + "/enquiries", headers={**staff_a, "Idempotency-Key": "m3-enq-1"},
                          json={"contact_id": c_a["id"], "original_request": "Export test"}).json()
        client.post(root_a + "/documents", headers=staff_a, json={
            "filename": "note.txt", "original_base64": "SGVsbG8=", "access_category": "firm",
            "record_type": "enquiry", "record_id": enq["id"],
        })

        # CSV dry-run: staff gets 403; admin sees new, duplicate_candidate, and invalid rows.
        csv_text = (
            "full_name,email,phone,organisation\n"
            "New Person,new@example.test,+44 7700 900333,Cedar Ltd\n"
            "Dup Person,existing@example.test,,\n"
            ",bad-email,,\n"
        )
        assert client.post(root_a + "/imports/contacts:dry-run", headers=staff_a, json={"csv_text": csv_text}).status_code == 403
        dry = client.post(root_a + "/imports/contacts:dry-run", headers=admin_a, json={"csv_text": csv_text})
        assert dry.status_code == 200, dry.text
        rows = dry.json()["rows"]
        assert [r["status"] for r in rows] == ["new", "duplicate_candidate", "invalid"]
        assert rows[1]["duplicate_contact_ids"] == [c_a["id"]]

        # Commit only row 0 and invalid row 2: row 0 inserts (and creates Cedar Ltd), row 2 fails cleanly, row 1 skipped.
        commit = client.post(root_a + "/imports/contacts:commit", headers=admin_a, json={
            "csv_text": csv_text, "confirmed_rows": [0, 2],
        })
        assert commit.status_code == 201, commit.text
        assert commit.json()["inserted_count"] == 1
        assert commit.json()["skipped_count"] == 1
        assert len(commit.json()["failed_rows"]) == 1
        assert len(client.get(root_a + "/organisations", headers=admin_a).json()) == 1
        assert client.get(root_b + "/organisations", headers=owner_b).json() == []

        # Export: staff gets 403; owner creates and downloads; Firm B gets 404; document bytes excluded.
        assert client.post(root_a + "/exports", headers=staff_a).status_code == 403
        exp = client.post(root_a + "/exports", headers=owner_a)
        assert exp.status_code == 201, exp.text
        exp_id = exp.json()["id"]
        assert client.get(f"{root_b}/exports/{exp_id}", headers=owner_b).status_code == 404
        dl = client.get(f"{root_a}/exports/{exp_id}", headers=owner_a)
        assert dl.status_code == 200
        assert dl.headers["content-disposition"].startswith("attachment;")
        payload = json.loads(dl.content)
        assert payload["organization_id"] == firm_a["organization_id"]
        assert len(payload["contacts"]) == 2
        assert len(payload["enquiries"]) == 1
        assert len(payload["documents"]) == 1
        assert "original" not in payload["documents"][0]
        assert len(payload["audit"]) >= 3

        # Closure request: admin gets 403, owner creates and lists, Firm B gets 404.
        assert client.post(root_a + "/closure-request", headers=admin_a, json={"reason": "Done"}).status_code == 403
        cl = client.post(root_a + "/closure-request", headers=owner_a, json={"reason": "End of pilot"})
        assert cl.status_code == 201 and cl.json()["status"] == "requested"
        assert len(client.get(root_a + "/closure-request", headers=owner_a).json()) == 1
        assert client.get(root_b + "/closure-request", headers=owner_b).json() == []
