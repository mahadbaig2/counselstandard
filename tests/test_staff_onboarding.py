import asyncio
import json
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from apps.api.core import oauth
from apps.api.db.models import AuditEvent, Role, StaffAccount, User
from apps.api.db.session import AsyncSessionLocal
from apps.api.modules import staff_service
from test_oauth_mcp import client, configured, token

MANAGER = {"X-User-Id": "usr-test-manager-001"}
INTAKE = {"X-User-Id": "usr-test-staff-001"}


class FakeProvider:
    def __init__(self):
        self.users = set()
        self.fail_once = False

    async def ensure_user(self, account, user):
        self.users.add(account.auth_user_id)
        if self.fail_once:
            self.fail_once = False
            raise HTTPException(503, "Provider response lost. Retry setup.")

    async def invitation(self, account):
        return {"delivery": "link_ready", "activation_url": "https://fictional.supabase.co/activate"}


@pytest.fixture(autouse=True)
def staff_setup(configured, monkeypatch):
    fake = FakeProvider()
    monkeypatch.setattr(staff_service, "provider", fake)
    asyncio.run(staff_service.bootstrap_bindings())
    return fake


def add_user(**changes):
    marker = uuid4().hex
    data = {"name": "Fictional New Staff", "email": marker + "@example.test", "role_id": "role-intake", **changes}
    headers = {**MANAGER, "Idempotency-Key": marker}
    return client.post("/api/admin/users", headers=headers, json=data), data, headers


def test_hosted_api_rejects_persona_spoofing_and_missing_auth(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "staging")
    for path in ["/api/me", "/api/users", "/api/services", "/api/contacts", "/api/enquiries", "/api/profile", "/api/admin/users"]:
        assert client.get(path, headers=MANAGER).status_code == 401
        assert client.get(path).status_code == 401
    signed = {"Authorization": "Bearer " + token(aud="authenticated", client_id=None)}
    assert client.get("/api/me", headers={**signed, **MANAGER}).json()["id"] == "usr-test-staff-001"
    assert client.get("/api/admin/users", headers=signed).status_code == 403


def test_only_management_can_provision_or_change_roles():
    for path in ["/api/admin/users", "/api/admin/roles"]:
        assert client.get(path, headers=INTAKE).status_code == 403
    response, payload, headers = add_user()
    assert response.status_code == 201
    assert response.headers["cache-control"] == "no-store"
    assert client.post("/api/admin/users", headers={**headers, **INTAKE}, json=payload).status_code == 403
    assert client.post(f'/api/admin/users/{response.json()["user_id"]}/invite', headers=INTAKE).status_code == 403


def test_duplicate_submission_and_uncertain_provider_outcome(staff_setup):
    staff_setup.fail_once = True
    first, payload, headers = add_user()
    assert first.json()["delivery"] == "failed"
    user_id = first.json()["user_id"]
    repeated = client.post("/api/admin/users", headers=headers, json=payload)
    assert repeated.json()["user_id"] == user_id
    assert repeated.json()["activation_url"]
    assert len(staff_setup.users) == 1
    retry = client.post(f"/api/admin/users/{user_id}/invite", headers=MANAGER)
    assert retry.json()["delivery"] == "link_ready"
    assert len(staff_setup.users) == 1
    assert client.post("/api/admin/users", headers=headers, json={**payload, "role_id": "role-management"}).status_code == 409
    assert client.post("/api/admin/users", headers={**headers, "Idempotency-Key": uuid4().hex}, json=payload).status_code == 409


def test_database_binding_onboarding_role_changes_and_suspension_apply_to_web_and_mcp():
    response, _, _ = add_user()
    user_id = response.json()["user_id"]
    async def auth_id():
        async with AsyncSessionLocal() as session:
            return (await session.get(StaffAccount, user_id)).auth_user_id
    sub = asyncio.run(auth_id())
    web = {"Authorization": "Bearer " + token(sub=sub, aud="authenticated", client_id=None)}
    mcp = {"Authorization": "Bearer " + token(sub=sub)}
    assert client.get("/api/profile", headers=web).json()["onboarding_complete"] is False
    assert client.get("/api/enquiries", headers=web).status_code == 403
    assert client.post("/mcp", headers=mcp, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).status_code == 403
    completed = client.patch("/api/profile", headers=web, json={"name": "Fictional Onboarded", "timezone": "Asia/Karachi"})
    assert completed.status_code == 200
    assert completed.json()["onboarding_complete"] is True
    assert client.post(f"/api/admin/users/{user_id}/invite", headers=MANAGER).status_code == 409
    reset = client.post(f"/api/admin/users/{user_id}/password-reset", headers=MANAGER)
    assert reset.json()["delivery"] == "link_ready"
    assert client.post(f"/api/admin/users/{user_id}/password-reset", headers=INTAKE).status_code == 403
    assert client.get("/api/enquiries", headers=web).status_code == 200
    version = completed.json()["version"]
    url = f"/api/admin/users/{user_id}"
    update = {"role_id": "role-restricted-guest", "is_active": True, "expected_version": version}
    assert client.patch(url, headers=MANAGER, json=update).status_code == 200
    assert client.patch(url, headers=MANAGER, json=update).status_code == 409
    assert client.get("/api/contacts", headers=web).status_code == 403
    catalog = client.post("/mcp", headers=mcp, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).json()
    assert "counsel_create_enquiry" not in [t["name"] for t in catalog["result"]["tools"]]
    assert client.patch(url, headers=MANAGER, json={**update, "is_active": False, "expected_version": version + 1}).status_code == 200
    assert client.get("/api/profile", headers=web).status_code == 401
    assert client.post(f"/api/admin/users/{user_id}/password-reset", headers=MANAGER).status_code == 409
    assert client.post("/mcp", headers=mcp, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).status_code == 401
    async def evidence():
        async with AsyncSessionLocal() as session:
            events = (await session.scalars(select(AuditEvent).where(AuditEvent.entity_id == user_id))).all()
            assert {"staff_added", "staff_profile_updated", "staff_access_updated"} <= {e.operation for e in events}
            assert "activation_url" not in json.dumps([e.after_state for e in events])
    asyncio.run(evidence())


def test_profile_cannot_change_own_role_and_invalid_role_is_rejected():
    assert add_user(role_id="made-up-role")[0].status_code == 400
    response = client.patch("/api/profile", headers=INTAKE, json={"name": "Fictional Intake", "timezone": "Asia/Karachi", "role_id": "role-management"})
    assert response.json()["role_id"] == "role-intake"
    assert client.patch("/api/profile", headers=INTAKE, json={"name": "A", "timezone": "fake-zone"}).status_code == 422


def test_management_access_and_active_provisioning_are_protected():
    from datetime import timedelta
    from apps.api.db.models import utcnow
    response, _, _ = add_user(role_id="role-management")
    user_id = response.json()["user_id"]
    async def prepare():
        async with AsyncSessionLocal() as session:
            account = await session.get(StaffAccount, user_id)
            account.onboarded_at = utcnow()
            account.provisioning_until = utcnow() + timedelta(minutes=1)
            sub = account.auth_user_id
            version = account.version
            await session.commit()
            return sub, version
    sub, version = asyncio.run(prepare())
    signed = {"Authorization": "Bearer " + token(sub=sub, aud="authenticated", client_id=None)}
    removal = {"role_id": "role-intake", "is_active": True, "expected_version": version}
    assert client.patch(f"/api/admin/users/{user_id}", headers=signed, json=removal).status_code == 400
    assert client.patch(f"/api/admin/users/{user_id}", headers=MANAGER, json=removal).status_code == 400
    assert client.post(f"/api/admin/users/{user_id}/password-reset", headers=MANAGER).status_code == 409
