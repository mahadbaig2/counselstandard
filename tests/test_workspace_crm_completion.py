"""Tests for M2: organisations, contact normalization/duplicates/merges, enquiry lifecycle/timeline, matter evidence."""

from fastapi.testclient import TestClient

from apps.api.core import workspace_identity
from apps.api.main import app

TEST_FIRM = {
    "name": "Fictional Birch", "jurisdiction": "GB", "currency": "GBP",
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


def test_crm_organisations_duplicates_merges_and_isolation(monkeypatch):
    _mock_neon(monkeypatch, "m2-contacts")
    owner_a, owner_b, reviewer_a, staff_a = map(_auth, ("m2-owner-a", "m2-owner-b", "m2-rev-a", "m2-staff-a"))

    with TestClient(app) as client:
        firm_a = client.post("/api/workspaces", headers=owner_a, json=TEST_FIRM).json()
        firm_b = client.post("/api/workspaces", headers=owner_b, json=TEST_FIRM).json()
        root_a = f"/api/workspaces/{firm_a['organization_id']}"
        root_b = f"/api/workspaces/{firm_b['organization_id']}"

        for name, role, headers in [("m2-rev-a", "reviewer", reviewer_a), ("m2-staff-a", "staff", staff_a)]:
            inv = client.post(root_a + "/invitations", headers=owner_a, json={"email": f"{name}@example.test", "role": role}).json()
            assert client.post("/api/workspaces/invitations/accept", headers=headers, json={"token": inv["token"]}).status_code == 200

        # Organisations CRUD & isolation
        org_a = client.post(root_a + "/organisations", headers=staff_a, json={"name": "Acme Corp", "registration_number": "12345"})
        assert org_a.status_code == 201, org_a.text
        org_a_data = org_a.json()
        assert client.get(root_b + "/organisations", headers=owner_b).json() == []
        assert client.patch(f"{root_b}/organisations/{org_a_data['id']}", headers=owner_b,
                            json={"name": "Hijack", "version": 1}).status_code == 404
        org_upd = client.patch(f"{root_a}/organisations/{org_a_data['id']}", headers=staff_a,
                               json={"name": "Acme Holdings", "registration_number": "12345", "version": 1})
        assert org_upd.status_code == 200 and org_upd.json()["version"] == 2
        assert client.patch(f"{root_a}/organisations/{org_a_data['id']}", headers=staff_a,
                            json={"name": "Stale", "version": 1}).status_code == 409

        # Contacts with normalized email/phone, consent, preferences, and same-firm duplicate detection.
        c1 = client.post(root_a + "/contacts", headers=staff_a, json={
            "full_name": "Jordan Lee", "email": "  Jordan@Example.Test ", "phone": "+44 7700 900111",
            "organisation_id": org_a_data["id"], "preferred_channel": "whatsapp", "consent_whatsapp": True,
        }).json()
        assert c1["normalized_email"] == "jordan@example.test"
        assert c1["normalized_phone"] == "+447700900111"
        c2 = client.post(root_a + "/contacts", headers=staff_a, json={
            "full_name": "J. Lee", "email": "jordan@example.test",
        }).json()
        # Firm B creates same email/phone contact; must never show in Firm A duplicates.
        cb = client.post(root_b + "/contacts", headers=owner_b, json={
            "full_name": "Jordan Foreign", "email": "jordan@example.test", "phone": "+447700900111",
        }).json()
        assert client.get(f"{root_b}/contacts/{cb['id']}/duplicates", headers=owner_b).json() == []

        dups = client.get(f"{root_a}/contacts/{c1['id']}/duplicates", headers=staff_a).json()
        assert [row["id"] for row in dups] == [c2["id"]]

        # Enquiry and document attached to c2 before merge.
        enq = client.post(root_a + "/enquiries", headers={**staff_a, "Idempotency-Key": "m2-merge-enq-1"},
                          json={"contact_id": c2["id"], "original_request": "Enquiry on duplicate"}).json()
        doc = client.post(root_a + "/documents", headers=staff_a, json={
            "filename": "id.txt", "original_base64": "SWQ=", "access_category": "firm",
            "record_type": "contact", "record_id": c2["id"],
        }).json()

        # Stale version merge proposal rejected; fresh proposal approved by reviewer.
        assert client.post(root_a + "/contacts/merge-proposals", headers=staff_a, json={
            "survivor_id": c1["id"], "merged_id": c2["id"], "survivor_version": 99, "merged_version": c2["version"],
        }).status_code == 409
        prop = client.post(root_a + "/contacts/merge-proposals", headers=staff_a, json={
            "survivor_id": c1["id"], "merged_id": c2["id"], "survivor_version": c1["version"], "merged_version": c2["version"],
        })
        assert prop.status_code == 201, prop.text
        prop_id = prop.json()["id"]
        assert client.patch(f"{root_a}/contacts/merge-proposals/{prop_id}/review", headers=staff_a,
                            json={"decision": "approved"}).status_code == 403
        assert client.patch(f"{root_b}/contacts/merge-proposals/{prop_id}/review", headers=owner_b,
                            json={"decision": "approved"}).status_code == 404
        reviewed = client.patch(f"{root_a}/contacts/merge-proposals/{prop_id}/review", headers=reviewer_a,
                                json={"decision": "approved"})
        assert reviewed.status_code == 200 and reviewed.json()["status"] == "approved"

        # Active contacts list excludes merged c2; enquiry & document re-pointed to c1.
        assert [row["id"] for row in client.get(root_a + "/contacts", headers=staff_a).json()] == [c1["id"]]
        assert client.get(f"{root_a}/enquiries/{enq['id']}", headers=staff_a).json()["contact_id"] == c1["id"]
        assert client.get(f"{root_a}/documents", headers=staff_a).json()[0]["contact_id"] == c1["id"]
        assert client.patch(f"{root_a}/contacts/{c2['id']}", headers=staff_a,
                            json={"full_name": "Edit merged", "version": 1}).status_code == 409


def test_crm_enquiries_transitions_timeline_and_lawyer_matter_visibility(monkeypatch):
    _mock_neon(monkeypatch, "m2-matters")
    owner, lawyer1, lawyer2, staff, outsider = map(
        _auth, ("m2-owner", "m2-lawyer-1", "m2-lawyer-2", "m2-staff", "m2-outsider"),
    )

    with TestClient(app) as client:
        firm = client.post("/api/workspaces", headers=owner, json=TEST_FIRM).json()
        other = client.post("/api/workspaces", headers=outsider, json=TEST_FIRM).json()
        root = f"/api/workspaces/{firm['organization_id']}"
        other_root = f"/api/workspaces/{other['organization_id']}"

        for name, role, headers in [
            ("m2-lawyer-1", "lawyer", lawyer1),
            ("m2-lawyer-2", "lawyer", lawyer2),
            ("m2-staff", "staff", staff),
        ]:
            inv = client.post(root + "/invitations", headers=owner, json={"email": f"{name}@example.test", "role": role}).json()
            assert client.post("/api/workspaces/invitations/accept", headers=headers, json={"token": inv["token"]}).status_code == 200

        team_by_name = {m["name"]: m["id"] for m in client.get(root + "/team", headers=owner).json()["members"]}
        svc = client.post(root + "/services", headers=owner, json={"code": "CIV-01", "name": "Civil Claim"}).json()
        contact = client.post(root + "/contacts", headers=staff, json={"full_name": "Sam Client"}).json()

        enq_payload = {
            "contact_id": contact["id"], "original_request": "Claim assessment",
            "service_id": svc["id"], "priority": "high", "blocker": "Awaiting contract", "awaiting_client": True,
        }
        enq = client.post(root + "/enquiries", headers={**staff, "Idempotency-Key": "m2-enq-replay-1"}, json=enq_payload)
        assert enq.status_code == 201, enq.text
        # Replayed key returns same enquiry without duplicate.
        assert client.post(root + "/enquiries", headers={**staff, "Idempotency-Key": "m2-enq-replay-1"},
                           json=enq_payload).json()["id"] == enq.json()["id"]
        assert len(client.get(root + "/enquiries?queue=awaiting_client", headers=staff).json()) == 1
        assert len(client.get(root + "/enquiries?queue=unattended", headers=staff).json()) == 1

        enq_id = enq.json()["id"]
        # Invalid jump new -> qualified is 422.
        assert client.patch(f"{root}/enquiries/{enq_id}", headers=staff,
                            json={"stage": "qualified", "version": 1}).status_code == 422

        # Valid progression new -> contacted -> qualified -> closed; first_response_at set on leaving new.
        c_upd = client.patch(f"{root}/enquiries/{enq_id}", headers=staff,
                             json={"stage": "contacted", "version": 1, "awaiting_client": False}).json()
        assert c_upd["first_response_at"] is not None
        # Concurrent edit conflict returns 409.
        assert client.patch(f"{root}/enquiries/{enq_id}", headers=staff,
                            json={"stage": "qualified", "version": 1}).status_code == 409

        q_upd = client.patch(f"{root}/enquiries/{enq_id}", headers=staff,
                             json={"stage": "qualified", "version": c_upd["version"]}).json()
        # Attach document + draft, convert to matter assigned to lawyer1.
        firm_doc = client.post(root + "/documents", headers=staff, json={
            "filename": "contract.txt", "original_base64": "Q29udHJhY3Q=", "access_category": "firm",
            "record_type": "enquiry", "record_id": enq_id,
        }).json()
        owner_doc = client.post(root + "/documents", headers=owner, json={
            "filename": "secret.txt", "original_base64": "U2VjcmV0", "access_category": "owner",
            "record_type": "enquiry", "record_id": enq_id,
        }).json()
        client.post(root + "/follow-up-drafts", headers=staff, json={
            "enquiry_id": enq_id, "enquiry_version": q_upd["version"], "body": "Initial follow-up",
        })

        matter = client.post(f"{root}/enquiries/{enq_id}/matter", headers=staff, json={
            "responsible_user_id": team_by_name["m2-lawyer-1"],
            "reference": "MAT-2026-01",
            "handoff_note": "Client ready for engagement check.",
            "enquiry_version": q_upd["version"],
        })
        assert matter.status_code == 201, matter.text
        matter_id = matter.json()["id"]
        assert matter.json()["handoff_note"] == "Client ready for engagement check."

        # Lawyer visibility: lawyer1 sees the matter; lawyer2 does not; owner sees all.
        assert len(client.get(root + "/matters", headers=lawyer1).json()) == 1
        assert client.get(root + "/matters", headers=lawyer2).json() == []
        assert client.get(f"{root}/matters/{matter_id}", headers=lawyer2).status_code == 404
        assert len(client.get(root + "/matters", headers=owner).json()) == 1

        # Link evidence: lawyer1 cannot link owner-only doc (404), can link firm doc (201).
        assert client.post(f"{root}/matters/{matter_id}/evidence", headers=lawyer1,
                           json={"document_id": owner_doc["id"]}).status_code == 404
        assert client.post(f"{root}/matters/{matter_id}/evidence", headers=lawyer1,
                           json={"document_id": firm_doc["id"]}).status_code == 201
        assert client.post(f"{other_root}/matters/{matter_id}/evidence", headers=outsider,
                           json={"document_id": firm_doc["id"]}).status_code == 404
        detail = client.get(f"{root}/matters/{matter_id}", headers=lawyer1).json()
        assert [row["id"] for row in detail["evidence"]] == [firm_doc["id"]]

        # Timeline shows firm doc & events to staff, hides owner-only doc.
        timeline = client.get(f"{root}/enquiries/{enq_id}/timeline", headers=staff).json()
        assert any(ev["action"] == "matter.created" for ev in timeline)
        assert not any(ev["record_id"] == owner_doc["id"] for ev in timeline)

        # Close and reopen: staff cannot reopen closed enquiry (403); owner can reopen to new.
        closed = client.patch(f"{root}/enquiries/{enq_id}", headers=staff,
                              json={"stage": "closed", "version": q_upd["version"]}).json()
        assert client.patch(f"{root}/enquiries/{enq_id}", headers=staff,
                            json={"stage": "new", "version": closed["version"]}).status_code == 403
        reopened = client.patch(f"{root}/enquiries/{enq_id}", headers=owner,
                                json={"stage": "new", "version": closed["version"]})
        assert reopened.status_code == 200 and reopened.json()["stage"] == "new"
