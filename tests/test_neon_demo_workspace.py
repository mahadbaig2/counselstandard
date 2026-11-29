import time
from types import SimpleNamespace

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi.testclient import TestClient

from apps.api.core import demo_workspace
from apps.api.main import app


def test_neon_demo_uses_separate_workspace_per_verified_account(monkeypatch, tmp_path):
    origin = "https://auth.example.neon.tech"
    monkeypatch.setenv("ENVIRONMENT", "staging")
    monkeypatch.setenv("NEON_DEMO_AUTH_URL", origin + "/neondb/auth")
    monkeypatch.setattr(demo_workspace, "directory", SimpleNamespace(name=str(tmp_path)))
    key = Ed25519PrivateKey.generate()
    monkeypatch.setattr(demo_workspace, "jwks_client", lambda _: SimpleNamespace(
        get_signing_key_from_jwt=lambda _: SimpleNamespace(key=key.public_key()),
    ))

    def headers(subject, verified=True):
        token = jwt.encode(
            {"sub": subject, "iss": origin, "exp": int(time.time()) + 60, "emailVerified": verified},
            key, algorithm="EdDSA",
        )
        return {"Authorization": "NeonDemo " + token}

    with TestClient(app) as client:
        first = headers("test-alpha")
        other = headers("test-beta")
        assert client.get("/api/enquiries", headers=headers("unverified", False)).status_code == 403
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
