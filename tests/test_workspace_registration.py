from fastapi.testclient import TestClient

from apps.api.core import workspace_identity
from apps.api.main import app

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
        assert [row["id"] for row in client.get(root_a + "/contacts?query=same", headers=alice).json()] == [alice_id]
        assert [row["id"] for row in client.get(root_b + "/contacts?query=same", headers=bob).json()] == [bob_id]
        assert client.get(root_a + "/contacts", headers=bob).status_code == 404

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

    with TestClient(app) as client:
        assert client.get("/api/workspaces", headers=alice).json() == [first]
