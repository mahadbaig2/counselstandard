"""Exercise workspace settings with overlapping membership roles."""
import asyncio
from uuid import uuid4

from sqlalchemy import select

from apps.api.db.models import FirmMembership, FirmSettingsAudit, Organization, Role, utcnow
from apps.api.db.session import AsyncSessionLocal
from test_oauth_mcp import client, configured, token


def test_settings_use_firm_role_version_and_suspension(configured):
    owner_firm, viewer_firm = (f"firm-{uuid4().hex}" for _ in range(2))
    writer_role = f"role-{uuid4().hex}"
    user_id = "usr-test-staff-001"

    async def prepare():
        async with AsyncSessionLocal() as session:
            session.add_all([
                Organization(id=owner_firm, name="Fictional Cedar"),
                Organization(id=viewer_firm, name="Fictional Ash"),
                Role(id=writer_role, name="Workspace owner", permissions=["firm:settings:write"]),
            ])
            session.add_all([
                FirmMembership(user_id=user_id, organization_id=owner_firm, role_id=writer_role),
                FirmMembership(user_id=user_id, organization_id=viewer_firm, role_id="role-restricted-guest"),
            ])
            await session.commit()

    async def suspend_and_check_history():
        async with AsyncSessionLocal() as session:
            audit = (await session.scalars(select(FirmSettingsAudit).where(
                FirmSettingsAudit.organization_id == owner_firm,
            ))).one()
            assert audit.actor_id == user_id
            assert audit.before_state["name"] == "Fictional Cedar"
            assert audit.after_state["settings_version"] == 2
            firm = await session.get(Organization, owner_firm)
            firm.suspended_at = utcnow()
            await session.commit()

    asyncio.run(prepare())
    headers = {"Authorization": "Bearer " + token(aud="authenticated", client_id=None)}
    owner_path = f"/api/firms/{owner_firm}/settings"
    viewer_path = f"/api/firms/{viewer_firm}/settings"
    data = {
        "name": "Updated Cedar", "jurisdiction": "GB", "currency": "GBP",
        "timezone": "Europe/London", "locale": "en-GB", "settings_version": 1,
    }
    outsider = {"Authorization": "Bearer " + token(sub="restricted-auth-id", aud="authenticated", client_id=None)}
    assert client.get(owner_path, headers=outsider).status_code == 404
    assert client.put(owner_path, headers=outsider, json=data).status_code == 404
    assert client.get(owner_path, headers=headers).json()["settings_version"] == 1
    assert client.get(viewer_path, headers=headers).status_code == 200
    assert client.put(viewer_path, headers=headers, json=data).status_code == 403
    assert client.put(owner_path, headers=headers, json={**data, "timezone": "Invalid/Zone"}).status_code == 422
    result = client.put(owner_path, headers=headers, json=data)
    assert result.status_code == 200, result.text
    assert result.json()["settings_version"] == 2
    assert client.put(owner_path, headers=headers, json=data).status_code == 409

    asyncio.run(suspend_and_check_history())
    assert client.get(owner_path, headers=headers).status_code == 404
    assert client.get(f"/api/firms/{owner_firm}/context", headers=headers).status_code == 404
    assert owner_firm not in {firm["organization_id"] for firm in client.get("/api/firms", headers=headers).json()}
    assert client.get(viewer_path, headers=headers).status_code == 200
