from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from apps.api.core import workspace_identity
from apps.api.main import app
from apps.api.routers import workspace_ai

TEST_FIRM = {
    "name": "Fictional Cedar", "jurisdiction": "GB", "currency": "GBP",
    "locale": "en-GB", "timezone": "Europe/London", "preview_acknowledgement": "fictional-preview-v1",
}


def test_neon_workspace_registration_is_persistent_and_isolated(monkeypatch):
    monkeypatch.setenv("FIRM_WORKSPACES_ENABLED", "true")
    monkeypatch.setenv("NEON_WORKSPACE_AUTH_URL", "https://auth.fake.neon.tech/test/auth")

    async def neon_session(url, cookie):
        assert url == "https://auth.fake.neon.tech/test/auth"
        value = cookie.split("=", 1)[1]
        return {"user": {"id": value, "name": "Fictional Owner", "emailVerified": value != "unverified"}}

    monkeypatch.setattr(workspace_identity, "neon_session", neon_session)

    def auth(value):
        return {"Authorization": "NeonWorkspaceSession", "Cookie": "__Secure-neon-auth.session_token=" + value}

    with TestClient(app) as client:
        assert client.get("/api/workspaces").status_code == 401
        assert client.post("/api/workspaces", headers=auth("unverified"), json=TEST_FIRM).status_code == 403
        alice, bob = auth("fictional-owner-a"), auth("fictional-owner-b")
        assert client.get("/api/workspaces", headers=alice).json() == []
        one = client.post("/api/workspaces", headers=alice, json=TEST_FIRM)
        two = client.post("/api/workspaces", headers=bob, json=TEST_FIRM)
        assert one.status_code == two.status_code == 200, (one.text, two.text)
        first, second = one.json(), two.json()
        assert first["organization_id"] != second["organization_id"]
        assert client.post("/api/workspaces", headers=alice, json=TEST_FIRM).json() == first
        assert client.get("/api/workspaces", headers=alice).json() == [first]
        assert client.get("/api/workspaces/" + first["organization_id"], headers=alice).json() == first
        assert client.get("/api/workspaces/" + first["organization_id"], headers=bob).status_code == 404
        assert client.get("/api/contacts", headers=alice).status_code == 403
        root_a, root_b = ("/api/workspaces/" + item["organization_id"] for item in (first, second))
        contact_payload = {"full_name": "Same Fictional Person", "email": "same@example.test", "phone": "+441234567890"}
        contact_a = client.post(root_a + "/contacts", headers=alice, json=contact_payload)
        contact_b = client.post(root_b + "/contacts", headers=bob, json=contact_payload)
        assert contact_a.status_code == contact_b.status_code == 201
        alice_id, bob_id = contact_a.json()["id"], contact_b.json()["id"]
        assert alice_id != bob_id
        document = {"filename": "evidence.txt", "original_base64": "RmFrZQ==", "access_category": "firm",
                    "record_type": "contact", "record_id": bob_id}
        assert client.post(root_a + "/documents", headers=alice, json=document).status_code == 404
        assert client.post(root_b + "/documents", headers=bob, json=document).json()["contact_id"] == bob_id
        assert [row["id"] for row in client.get(root_a + "/contacts?query=same", headers=alice).json()] == [alice_id]
        assert [row["id"] for row in client.get(root_b + "/contacts?query=same", headers=bob).json()] == [bob_id]
        assert client.get(root_a + "/contacts", headers=bob).status_code == 404

        edit = {"full_name": "Updated fictional contact", "version": 1, "phone": None}
        assert client.patch(root_a + "/contacts/" + alice_id, headers=bob, json=edit).status_code == 404
        updated_contact = client.patch(root_a + "/contacts/" + alice_id, headers=alice, json=edit)
        assert updated_contact.status_code == 200, updated_contact.text
        assert updated_contact.json()["version"] == 2 and updated_contact.json()["phone"] is None
        assert updated_contact.json()["email"] == contact_payload["email"]
        assert client.patch(root_a + "/contacts/" + alice_id, headers=alice, json=edit).status_code == 409

        request = {"contact_id": alice_id, "original_request": "Fictional consultation", "next_action": "Arrange a call"}
        retry_key = "fictional-request-01"
        alice_retry, bob_retry = ({**headers, "Idempotency-Key": retry_key} for headers in (alice, bob))
        assert client.post(root_b + "/enquiries", headers=bob_retry, json=request).status_code == 404
        enquiry = client.post(root_a + "/enquiries", headers=alice_retry, json=request)
        assert enquiry.status_code == 201, enquiry.text
        initial = enquiry.json()
        assert client.post(root_a + "/enquiries", headers=alice_retry, json=request).json() == initial
        assert client.post(root_a + "/enquiries", headers=alice_retry,
                           json={**request, "original_request": "Different request"}).status_code == 409
        assert client.post(root_b + "/enquiries", headers=bob_retry, json={**request, "contact_id": bob_id}).status_code == 201
        assert client.get(root_a + "/enquiries", headers=alice).json() == [initial]

        update = {"stage": "contacted", "version": 1, "next_action": "Confirm meeting"}
        assert client.patch(root_b + "/enquiries/" + initial["id"], headers=bob, json=update).status_code == 404
        assert client.patch(root_a + "/enquiries/" + initial["id"], headers=alice, json=update).json()["version"] == 2
        assert client.patch(root_a + "/enquiries/" + initial["id"], headers=alice, json=update).status_code == 409

        drafts = root_a + "/follow-up-drafts"
        draft_data = {"enquiry_id": initial["id"], "enquiry_version": 2, "body": "Fictional follow-up text."}
        saved_draft = client.post(drafts, headers=alice, json=draft_data)
        assert saved_draft.status_code == 201, saved_draft.text
        review_path = drafts + "/" + saved_draft.json()["id"] + "/review"
        assert client.patch(review_path, headers=bob, json={"decision": "approved"}).status_code == 404
        assert client.get(root_b + "/follow-up-drafts", headers=bob).json() == []

        conversion = root_a + "/enquiries/" + initial["id"] + "/matter"
        assignee = client.get(root_a + "/matter-assignees", headers=alice).json()[0]["id"]
        other_assignee = client.get(root_b + "/matter-assignees", headers=bob).json()[0]["id"]
        draft = {"responsible_user_id": assignee, "reference": "TEST-MATTER-1", "enquiry_version": 2}
        assert client.post(conversion, headers=alice, json=draft).status_code == 409
        assert client.patch(root_a + "/enquiries/" + initial["id"], headers=alice,
                            json={"stage": "qualified", "version": 2}).status_code == 200
        assert client.post(conversion, headers=alice, json=draft).status_code == 409
        assert client.patch(review_path, headers=alice, json={"decision": "approved"}).status_code == 409
        assert client.patch(review_path, headers=alice, json={"decision": "rejected"}).json()["decision"] == "rejected"
        fresh = client.post(drafts, headers=alice, json={**draft_data, "enquiry_version": 3}).json()
        approved = client.patch(drafts + "/" + fresh["id"] + "/review", headers=alice, json={"decision": "approved"}).json()
        assert approved["decision"] == "approved" and approved["body"] == draft_data["body"]
        draft["enquiry_version"] = 3
        assert client.post(conversion, headers=alice, json={**draft, "responsible_user_id": other_assignee}).status_code == 422
        assert client.post(conversion, headers=bob, json=draft).status_code == 404
        converted = client.post(conversion, headers=alice, json=draft)
        assert converted.status_code == 201, converted.text
        assert converted.json()["status"] == "pending_review"
        assert client.post(conversion, headers=alice, json=draft).json() == converted.json()
        assert client.post(conversion, headers=alice, json={**draft, "reference": "DIFFERENT"}).status_code == 409
        assert client.get(root_a + "/matters", headers=alice).json() == [converted.json()]
        assert client.get(root_b + "/matters", headers=bob).json() == []
        matter_path = "/matters/" + converted.json()["id"]
        assert client.patch(root_b + matter_path, headers=bob, json={"status": "open"}).status_code == 404
        assert client.patch(root_a + matter_path, headers=alice, json={"status": "closed"}).status_code == 409
        assert client.patch(root_a + matter_path, headers=alice, json={"status": "open"}).json()["status"] == "open"
        assert client.patch(root_a + matter_path, headers=alice, json={"status": "closed"}).json()["status"] == "closed"

    with TestClient(app) as client:
        assert client.get("/api/workspaces", headers=alice).json() == [first]


def test_workspace_invitations_bind_to_verified_email_and_revoke_access(monkeypatch):
    monkeypatch.setenv("FIRM_WORKSPACES_ENABLED", "true")
    monkeypatch.setenv("NEON_WORKSPACE_AUTH_URL", "https://auth.fake.neon.tech/team/auth")

    async def neon_session(url, cookie):
        name = cookie.split("=", 1)[1]
        return {"user": {"id": name, "name": name, "email": f"{name}@example.test", "emailVerified": True}}

    monkeypatch.setattr(workspace_identity, "neon_session", neon_session)

    def auth(name):
        return {"Authorization": "NeonWorkspaceSession", "Cookie": "__Secure-neon-auth.session_token=" + name}

    owner, viewer, outsider = map(auth, ("team-owner", "team-viewer", "team-outsider"))
    with TestClient(app) as client:
        firm = client.post("/api/workspaces", headers=owner, json=TEST_FIRM).json()
        root = "/api/workspaces/" + firm["organization_id"]
        accept = "/api/workspaces/invitations/accept"
        payload = {"email": "TEAM-VIEWER@example.test", "role": "viewer"}
        issued = client.post(root + "/invitations", headers=owner, json=payload)
        assert issued.status_code == 201, issued.text
        token = {"token": issued.json()["token"]}
        duplicate = client.post(root + "/invitations", headers=owner, json=payload).json()
        assert client.post(accept, headers=outsider, json=token).status_code == 404
        assert client.post(accept, headers=viewer, json=token).json() == {"organization_id": firm["organization_id"]}
        assert client.post(accept, headers=viewer, json=token).status_code == 404
        assert client.get(root + "/capabilities", headers=viewer).json() == ["firm:contacts:read", "firm:enquiries:read"]
        documents = root + "/documents"
        original = {"filename": "evidence.txt", "original_base64": "RnJvbSBhIGZpY3Rpb25hbCBjbGllbnQu",
                    "access_category": "owner"}
        assert client.post(documents, headers=viewer, json=original).status_code == 403
        assert client.post(documents, headers=owner, json={**original, "original_base64": "%%%"}).status_code == 422
        private = client.post(documents, headers=owner, json=original)
        assert private.status_code == 201, private.text
        path = documents + "/" + private.json()["id"] + "/original"
        assert client.get(documents, headers=viewer).json() == []
        assert client.get(path, headers=viewer).status_code == 404
        assert client.get(path, headers=outsider).status_code == 404
        downloaded = client.get(path, headers=owner)
        assert downloaded.content == b"From a fictional client."
        assert downloaded.headers["content-disposition"].startswith("attachment;")
        shared = client.post(documents, headers=owner, json={**original, "access_category": "firm"}).json()
        assert [row["id"] for row in client.get(documents, headers=viewer).json()] == [shared["id"]]
        assert client.get(documents + "/" + shared["id"] + "/original", headers=viewer).content == downloaded.content
        knowledge = root + "/knowledge"
        entry = {"title": "Fictional intake policy", "category": "policy", "source_reference": "Handbook v1",
                 "body": "Review all fictional submissions."}
        assert client.post(knowledge, headers=viewer, json=entry).status_code == 403
        assert client.get(knowledge, headers=outsider).status_code == 404
        drafted = client.post(knowledge, headers=owner, json=entry)
        assert drafted.status_code == 201, drafted.text
        first = drafted.json()
        assert client.get(knowledge, headers=viewer).json() == []
        today = datetime.now(timezone.utc).date()
        dates = {"effective_on": today.isoformat(), "review_due_on": (today + timedelta(days=30)).isoformat()}
        approve = knowledge + "/" + first["id"] + "/approve"
        assert client.patch(approve, headers=viewer, json=dates).status_code == 403
        assert client.patch(approve, headers=owner, json=dates).json()["state"] == "approved"
        revision = client.post(knowledge, headers=owner, json={**entry, "supersedes_id": first["id"], "body": "Revised text."})
        assert revision.status_code == 201, revision.text
        assert revision.json()["version"] == 2
        assert [row["version"] for row in client.get(knowledge, headers=viewer).json()] == [1]
        assert client.get(knowledge + "?query=Revised", headers=owner).json() == []
        assert client.get(knowledge + "?query=Handbook", headers=outsider).status_code == 404
        assert client.patch(knowledge + "/" + revision.json()["id"] + "/approve", headers=owner, json=dates).status_code == 200
        assert [row["version"] for row in client.get(knowledge, headers=viewer).json()] == [2]
        assert client.get(knowledge + "?query=Review%20all", headers=viewer).json() == []
        matches = client.get(knowledge + "?query=revised", headers=viewer).json()
        assert [(row["source_reference"], row["version"], row["needs_review"]) for row in matches] == [("Handbook v1", 2, False)]
        assert client.get(knowledge + "?query=%25", headers=viewer).json() == []
        monkeypatch.setenv("AI_MODEL_API_URL", "https://model.example.test/chat")
        monkeypatch.setenv("AI_MODEL_API_KEY", "fixture-only")
        monkeypatch.setenv("AI_MODEL_NAME", "fictional-model")
        model_calls = []

        async def fake_model(state, settings):
            model_calls.append(state)
            return {"draft": "Fictional reply for review."}

        monkeypatch.setattr(workspace_ai, "draft_with_model", fake_model)
        contact = client.post(root + "/contacts", headers=owner, json={"full_name": "Fictional contact"}).json()
        enquiry = client.post(root + "/enquiries", headers={**owner, "Idempotency-Key": "ai-fixture-1"},
                              json={"contact_id": contact["id"], "original_request": "Fictional request"}).json()
        ai = root + "/ai"
        request = {"enquiry_id": enquiry["id"], "enquiry_version": enquiry["version"], "knowledge_query": "revised"}
        assert client.post(ai + "/follow-up", headers=owner, json=request).status_code == 403
        assert client.patch(ai, headers=viewer, json={"enabled": True}).status_code == 403
        assert client.patch(ai, headers=owner, json={"enabled": True}).json() == {"enabled": True}
        assert client.post(ai + "/follow-up", headers=viewer, json=request).status_code == 403
        assert client.post(ai + "/follow-up", headers=owner,
                           json={**request, "knowledge_query": "Review all"}).status_code == 422
        suggestion = client.post(ai + "/follow-up", headers=owner, json=request)
        assert suggestion.status_code == 200, suggestion.text
        assert suggestion.json()["sources"][0]["version"] == 2
        assert model_calls[0]["knowledge"] == ["[1] Fictional intake policy: Revised text."]
        assert client.get(root + "/follow-up-drafts", headers=owner).json() == []
        monkeypatch.setattr(workspace_ai, "DAILY_LIMIT", 1)
        assert client.post(ai + "/follow-up", headers=owner, json=request).status_code == 429

        assert client.get(root + "/alerts", headers=viewer).status_code == 403
        assert client.get(root + "/contacts", headers=viewer).json() == [contact]
        assert client.post(root + "/contacts", headers=viewer, json={"full_name": "Fictional"}).status_code == 403
        assert client.post(root + "/invitations", headers=viewer, json=payload).status_code == 403
        team = client.get(root + "/team", headers=owner).json()
        assert "token" not in str(team)
        member = next(row for row in team["members"] if row["name"] == "team-viewer")
        assert client.patch(root + "/team/" + member["id"] + "/revoke", headers=owner).status_code == 200
        assert client.get(root + "/contacts", headers=viewer).status_code == 404
        assert client.post(accept, headers=viewer, json={"token": duplicate["token"]}).status_code == 404
        pending = client.post(root + "/invitations", headers=owner, json=payload).json()
        assert client.patch(root + "/invitations/" + pending["id"] + "/revoke", headers=owner).status_code == 200
        assert client.post(accept, headers=viewer, json={"token": pending["token"]}).status_code == 404


def test_website_intake_routes_to_one_firm_and_rejects_token_replay_after_rotation(monkeypatch):
    monkeypatch.setenv("FIRM_WORKSPACES_ENABLED", "true")
    monkeypatch.setenv("NEON_WORKSPACE_AUTH_URL", "https://auth.fake.neon.tech/website/auth")

    async def neon_session(url, cookie):
        name = cookie.split("=", 1)[1]
        return {"user": {"id": name, "name": name, "emailVerified": True}}

    monkeypatch.setattr(workspace_identity, "neon_session", neon_session)

    def auth(name):
        return {"Authorization": "NeonWorkspaceSession", "Cookie": "__Secure-neon-auth.session_token=" + name}

    owner, other = auth("website-owner"), auth("website-other")
    with TestClient(app) as client:
        roots = ["/api/workspaces/" + client.post("/api/workspaces", headers=headers, json=TEST_FIRM).json()["organization_id"]
                 for headers in (owner, other)]
        root, other_root = roots
        settings = root + "/website-intake"
        config = {"consent_text": "I agree to send this fictional example.", "expected_version": 0}
        assert client.post(settings + "/rotate", headers=other, json=config).status_code == 404
        rotated = client.post(settings + "/rotate", headers=owner, json=config)
        assert rotated.status_code == 200, rotated.text
        token = {"X-Intake-Token": rotated.json()["token"]}
        assert "token" not in client.get(settings, headers=owner).json()
        submission = {
            "submission_id": "fictional-001", "full_name": "Fictional Visitor", "email": "client@example.test",
            "original_request": "Fictional request for help", "source_url": "https://example.test/contact?tracking=remove",
            "consent_version": 1, "consent": True,
        }
        assert client.post(other_root + "/website-intake/submissions", headers=token, json=submission).status_code == 404
        assert client.post(settings + "/submissions", headers=token, json={**submission, "website": "bot"}).status_code == 422
        accepted = client.post(settings + "/submissions", headers=token, json=submission)
        assert accepted.status_code == 202, accepted.text
        assert client.post(settings + "/submissions", headers=token, json=submission).json() == accepted.json()
        assert client.post(settings + "/submissions", headers=token,
                           json={**submission, "original_request": "changed"}).status_code == 409
        enquiries = client.get(root + "/enquiries", headers=owner).json()
        assert len(enquiries) == 1
        assert enquiries[0]["website_source_url"] == "https://example.test/contact"
        assert enquiries[0]["website_consent_text"] == config["consent_text"]
        assert len(client.get(root + "/contacts", headers=owner).json()) == 1
        assert client.get(other_root + "/enquiries", headers=other).json() == []
        assert client.get(root + "/overview", headers=owner).json()["new_website_enquiries"] == 1
        assert client.get(other_root + "/overview", headers=other).json()["new_website_enquiries"] == 0
        assert client.get(root + "/overview", headers=other).status_code == 404
        enquiry = enquiries[0]
        enquiry_path = root + "/enquiries/" + enquiry["id"]
        assignee = client.get(root + "/matter-assignees", headers=owner).json()[0]["id"]
        foreign_assignee = client.get(other_root + "/matter-assignees", headers=other).json()[0]["id"]
        assignment = {"stage": "new", "version": enquiry["version"], "assigned_user_id": assignee,
                      "due_at": "2000-01-01T12:00:00+05:00"}
        assert client.patch(enquiry_path, headers=owner,
                            json={**assignment, "assigned_user_id": foreign_assignee}).status_code == 422
        assigned = client.patch(enquiry_path, headers=owner, json=assignment)
        assert assigned.status_code == 200, assigned.text
        assert assigned.json()["due_at"] == "2000-01-01T07:00:00Z"
        assert client.patch(enquiry_path, headers=owner, json=assignment).status_code == 409
        assert client.get(root + "/enquiries?queue=mine", headers=owner).json() == [assigned.json()]
        assert client.get(root + "/enquiries?queue=overdue", headers=owner).json() == [assigned.json()]
        assert client.get(root + "/enquiries?queue=unassigned", headers=owner).json() == []
        overview = client.get(root + "/overview", headers=owner).json()
        assert overview["unassigned_enquiries"] == 0 and overview["overdue_enquiries"] == 1

        alerts = client.get(root + "/alerts", headers=owner).json()
        assert {alert["kind"] for alert in alerts} == {"website_received", "enquiry_assigned"}
        assert len(alerts) == 2
        website_alert = next(alert for alert in alerts if alert["kind"] == "website_received")
        read = root + "/alerts/" + website_alert["id"] + "/read"
        assert client.get(root + "/alerts", headers=other).status_code == 404
        assert client.patch(read, headers=other).status_code == 404
        assert client.get(enquiry_path, headers=owner).json() == assigned.json()
        assert client.get(enquiry_path, headers=other).status_code == 404
        assert client.patch(read, headers=owner).json() == {"read": True}
        assert client.patch(read, headers=owner).json() == {"read": True}
        assert [alert["kind"] for alert in client.get(root + "/alerts", headers=owner).json()] == ["enquiry_assigned"]
        next_token = client.post(settings + "/rotate", headers=owner,
                                 json={**config, "expected_version": 1, "assigned_user_id": assignee}).json()["token"]
        assert client.post(settings + "/submissions", headers=token, json=submission).status_code == 404
        assert client.post(settings + "/submissions", headers={"X-Intake-Token": next_token},
                           json={**submission, "submission_id": "fictional-002"}).status_code == 409
        assert client.post(settings + "/submissions", headers={"X-Intake-Token": next_token},
                           json={**submission, "submission_id": "fictional-002", "consent_version": 2}).status_code == 202
        mine = client.get(root + "/enquiries?queue=mine", headers=owner).json()
        assert {row["website_submission_id"] for row in mine} == {"fictional-001", "fictional-002"}
        assert client.patch(settings + "/disable", headers=owner).json()["enabled"] is False
        assert client.post(settings + "/submissions", headers={"X-Intake-Token": next_token}, json=submission).status_code == 404
