"""OAuth security and stateless MCP transport, using signed fictional tokens."""
import asyncio
import json
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from apps.api.main import app
from apps.api.core import oauth
from apps.api.db.init_db import init_db

client = TestClient(app)
private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(autouse=True)
def configured(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://fictional.supabase.co")
    monkeypatch.setenv("MCP_PUBLIC_URL", "https://counsel.example/mcp")
    monkeypatch.setenv("SUPABASE_STAFF_MAPPING", json.dumps({"staff-auth-id": "usr-test-staff-001", "restricted-auth-id": "usr-test-restricted-001"}))
    monkeypatch.setenv("MCP_OAUTH_CLIENTS", json.dumps({"chatgpt-client": "chatgpt_mcp"}))
    monkeypatch.setattr(oauth, "jwks_client", lambda url: SimpleNamespace(get_signing_key_from_jwt=lambda token: SimpleNamespace(key=private_key.public_key())))
    asyncio.run(init_db())


def token(**changes):
    claims = {"iss": "https://fictional.supabase.co/auth/v1", "aud": "https://counsel.example/mcp",
              "sub": "staff-auth-id", "role": "authenticated", "exp": int(time.time()) + 300,
              "iat": int(time.time()), "session_id": "fictional-session", "client_id": "chatgpt-client"}
    claims.update(changes)
    return jwt.encode(claims, private_key, algorithm="RS256")


def rpc(method="tools/list", params=None, access=None, **headers):
    return client.post("/mcp", headers={"Authorization": "Bearer " + (access or token()), **headers},
                       json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})


def test_discovery_and_auth_challenge():
    data = client.get("/.well-known/oauth-protected-resource/mcp").json()
    assert data["resource"] == "https://counsel.example/mcp"
    assert data["authorization_servers"] == ["https://fictional.supabase.co/auth/v1"]
    assert client.get("/.well-known/oauth-protected-resource").json() == data
    denied = client.get("/mcp")
    assert denied.status_code == 401
    assert 'resource_metadata="https://counsel.example/.well-known/oauth-protected-resource/mcp"' in denied.headers["www-authenticate"]


@pytest.mark.parametrize("changes", [{"aud": "another-api"}, {"iss": "https://attacker.example"}, {"exp": 1}, {"session_id": ""}, {"is_anonymous": True}])
def test_invalid_identity_denied(changes):
    assert rpc(access=token(**changes)).status_code == 401


def test_forged_signature_and_unapproved_clients_denied():
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    forged = jwt.encode(jwt.decode(token(), options={"verify_signature": False}), other, algorithm="RS256")
    assert rpc(access=forged).status_code == 401
    assert rpc(access=token(client_id="unknown")).status_code == 403
    assert rpc(access=token(sub="unknown")).status_code == 403


def test_restricted_catalog_and_write_denial():
    access = token(sub="restricted-auth-id")
    names = {tool["name"] for tool in rpc(access=access).json()["result"]["tools"]}
    assert names == {"counsel_get_capabilities", "counsel_get_enquiry", "counsel_list_enquiries", "counsel_get_enquiry_audit", "counsel_list_services", "counsel_get_asana_work"}
    denied = rpc("tools/call", {"name": "counsel_create_enquiry", "arguments": {"contact_name": "Fictional", "original_request": "Test"}}, access)
    assert denied.json()["result"]["isError"] is True


def test_staff_actor_and_client_provenance():
    created = rpc("tools/call", {"name": "counsel_create_enquiry", "arguments": {"contact_name": "Fictional OAuth Client", "original_request": "Fictional OAuth acceptance test"}}, **{"X-Client-Surface": "spoofed_mcp"})
    enquiry = json.loads(created.json()["result"]["content"][0]["text"])
    history = client.get(f'/api/enquiries/{enquiry["id"]}/audit', headers={"X-User-Id": "usr-test-staff-001"})
    assert history.status_code == 200
    events = history.json()
    assert any(e["actor_id"] == "usr-test-staff-001" and e["client_surface"] == "chatgpt_mcp" for e in events)


def test_stateless_transport_and_schema():
    init = rpc("initialize", {"protocolVersion": "2025-11-25"})
    assert init.json()["result"]["protocolVersion"] == "2025-11-25"
    assert "error" not in init.json()
    assert rpc("ping").json()["result"] == {}
    notify = client.post("/mcp", headers={"Authorization": "Bearer " + token()}, json={"jsonrpc": "2.0", "method": "notifications/initialized"})
    assert notify.status_code == 202 and not notify.content
    assert client.get("/mcp", headers={"Authorization": "Bearer " + token()}).status_code == 405
    assert rpc(**{"Origin": "https://attacker.example"}).status_code == 403
    assert rpc(**{"MCP-Protocol-Version": "invalid"}).status_code == 400
    invalid = rpc("tools/call", {"name": "counsel_set_next_action", "arguments": {"expected_version": "bad"}})
    assert invalid.json()["error"]["code"] == -32602


def test_shared_token_denied_outside_tests(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "staging")
    response = rpc(access="counsel_test_mcp_bearer_token_99999")
    assert response.status_code == 401


def test_consent_signin_requires_mapped_staff():
    normal = token(aud="authenticated", client_id=None)
    assert client.get("/api/auth/staff", headers={"Authorization": "Bearer " + normal}).status_code == 200
    assert rpc(access=normal).status_code == 401


def test_config_never_exposes_privileged_key(monkeypatch):
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_secret_forbidden")
    assert client.get("/api/auth/config").status_code == 503
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_fictional")
    assert client.get("/api/auth/config").json()["publishableKey"] == "sb_publishable_fictional"


def test_firm_context_requires_current_membership():
    from apps.api.db.models import FirmMembership, Organization
    from apps.api.db.session import AsyncSessionLocal

    first_firm = "org-fictional-firm-001"
    second_firm = "org-fictional-birch"
    staff_id = "usr-test-staff-001"

    async def create_second_firm():
        async with AsyncSessionLocal() as session:
            session.add(Organization(id=second_firm, name="Birch Legal", is_test=True))
            session.add(FirmMembership(
                organization_id=second_firm,
                user_id=staff_id,
                role_id="role-restricted-guest",
            ))
            await session.commit()

    async def revoke_second_membership():
        async with AsyncSessionLocal() as session:
            await session.delete(await session.get(FirmMembership, (staff_id, second_firm)))
            await session.commit()

    def context(firm_id, subject="staff-auth-id"):
        access = token(sub=subject, aud="authenticated", client_id=None)
        return client.get(f"/api/firms/{firm_id}/context", headers={"Authorization": f"Bearer {access}"})

    asyncio.run(create_second_firm())
    second_path = f"/api/firms/{second_firm}/context"
    assert client.get(second_path).status_code == 401
    assert context(first_firm).json()["role_id"] == "role-intake"
    selected = context(second_firm)
    assert selected.status_code == 200
    assert selected.json() == {
        "organization_id": second_firm,
        "name": "Birch Legal",
        "role_id": "role-restricted-guest",
    }
    assert selected.headers["Cache-Control"] == "no-store"
    denied = context(second_firm, "restricted-auth-id")
    missing = context("org-does-not-exist", "restricted-auth-id")
    assert denied.status_code == missing.status_code == 404
    assert denied.json() == missing.json()
    restricted_access = token(sub="restricted-auth-id", aud="authenticated", client_id=None)
    visible = client.get("/api/firms", headers={"Authorization": f"Bearer {restricted_access}"})
    assert visible.status_code == 200
    assert [firm["organization_id"] for firm in visible.json()] == [first_firm]

    asyncio.run(revoke_second_membership())
    asyncio.run(init_db())
    assert context(second_firm).status_code == 404
    assert context(first_firm).status_code == 200


def test_unconfigured_auth_has_no_pilot_defaults(monkeypatch):
    from apps.api.modules.staff_service import web_origin

    for name in ("MCP_PUBLIC_URL", "SUPABASE_URL", "APP_PUBLIC_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "sb_publishable_fictional")
    denied = client.get("/mcp")
    assert denied.status_code == 401
    assert denied.headers["WWW-Authenticate"] == "Bearer"
    assert client.get("/.well-known/oauth-protected-resource/mcp").status_code == 503
    assert client.get("/api/auth/config").status_code == 503
    with pytest.raises(oauth.HTTPException) as error:
        web_origin()
    assert error.value.status_code == 503


def test_mcp_origin_uses_explicit_hosts(monkeypatch):
    monkeypatch.setenv("APP_PUBLIC_URL", "https://workspace.example.test")
    assert rpc(**{"Origin": "https://workspace.example.test"}).status_code == 200
    assert rpc(**{"Origin": "https://counsel.example"}).status_code == 200
    assert rpc(**{"Origin": "https://counsel-standard.vercel.app"}).status_code == 403


def test_neon_staff_sessions_require_a_separate_auth_database(monkeypatch):
    monkeypatch.delenv("SUPABASE_AUTH_DATABASE_URL", raising=False)
    crm_database = SimpleNamespace(bind=SimpleNamespace(url=SimpleNamespace(host="ep-firm.neon.tech")))
    with pytest.raises(ValueError, match="separate staff session database"):
        asyncio.run(oauth.active_supabase_session(crm_database, "session", "staff"))


def test_staff_session_checks_the_configured_auth_database(monkeypatch):
    monkeypatch.setenv("SUPABASE_AUTH_DATABASE_URL", "postgresql://auth.example.test/postgres")

    class AuthConnection:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *error):
            return None

        async def scalar(self, statement, params):
            assert "auth.sessions" in str(statement)
            assert params == {"sid": "session", "uid": "staff"}
            return True

    def auth_engine(database_url):
        assert database_url == "postgresql://auth.example.test/postgres"
        return SimpleNamespace(connect=AuthConnection)

    monkeypatch.setattr(oauth, "auth_database_engine", auth_engine)
    assert asyncio.run(oauth.active_supabase_session(None, "session", "staff"))
