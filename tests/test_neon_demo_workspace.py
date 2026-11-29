from types import SimpleNamespace

from fastapi.testclient import TestClient

from apps.api.core import demo_workspace
from apps.api.main import app


def test_neon_demo_uses_separate_workspace_per_verified_account(monkeypatch, tmp_path):
    origin = "https://auth.example.neon.tech"
    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.setenv("NEON_DEMO_AUTH_URL", origin + "/neondb/auth")
    monkeypatch.setattr(demo_workspace, "directory", SimpleNamespace(name=str(tmp_path)))

    async def auth_session(url, cookie):
        assert url == origin + "/neondb/auth"
        assert cookie.startswith("__Secure-neon-auth.session_token=")
        subject = cookie.split("=", 1)[1]
        return {"user": {"id": subject, "emailVerified": subject != "unverified"}}

    monkeypatch.setattr(demo_workspace, "neon_session", auth_session)

    def headers(subject):
        return {"Authorization": "NeonDemoSession", "Cookie": "__Secure-neon-auth.session_token=" + subject}

    with TestClient(app) as client:
        first = headers("test-alpha")
        other = headers("test-beta")
        assert client.get("/api/enquiries", headers={"Authorization": "NeonDemoSession"}).status_code == 401
        assert client.get("/api/enquiries", headers=headers("unverified")).status_code == 403
        assert client.get("/api/agent-control/conversations", headers=first).json()[0]["is_test"]
        created = client.post("/api/enquiries", headers=first, json={
            "contact_name": "Fictional isolated enquiry",
            "original_request": "Demo request",
        })
        assert created.status_code == 201, created.text
        record_id = created.json()["id"]
        assert client.get(f"/api/enquiries/{record_id}", headers=first).status_code == 200
        assert client.get(f"/api/enquiries/{record_id}", headers=other).status_code == 404
        assert client.post("/api/agent-control/conversations/example/reply", headers=first, json={}).status_code == 403
        assert client.get("/api/admin/users", headers=first).status_code == 403
