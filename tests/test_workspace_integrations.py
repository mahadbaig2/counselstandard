"""Tests for M6: per-firm Composio Asana & SharePoint, resource grants, isolation, and reconciliation."""

import asyncio
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from apps.api.core import workspace_identity
from apps.api.db.models import utcnow
from apps.api.db.session import AsyncSessionLocal
from apps.api.main import app
from apps.api.modules import workspace_jobs
from apps.api.modules.providers import composio as composio_provider

TEST_FIRM = {
    "name": "Fictional Spruce", "jurisdiction": "GB", "currency": "GBP",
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


async def _run_jobs():
    async with AsyncSessionLocal() as session:
        await workspace_jobs.run_due_jobs(session, now=utcnow())


def test_workspace_stack_never_reads_global_pilot_env_vars():
    forbidden = ("COMPOSIO_ASANA_ACCOUNT_ID", "COMPOSIO_SHAREPOINT_ACCOUNT_ID", "SHAREPOINT_PILOT_")
    root = Path(__file__).resolve().parents[1]
    targets = [
        *root.glob("apps/api/routers/workspace_*.py"),
        *root.glob("apps/api/modules/providers/*.py"),
    ]
    for file_path in targets:
        text = file_path.read_text(encoding="utf-8")
        for marker in forbidden:
            assert marker not in text, f"{marker} found in {file_path}"


def test_composio_per_firm_grants_isolation_reconcile_and_revocation(monkeypatch):
    _mock_neon(monkeypatch, "m6-comp")
    monkeypatch.setenv("COMPOSIO_API_KEY", "comp-key-1")
    monkeypatch.setenv("COMPOSIO_ASANA_AUTH_CONFIG_ID", "ac-asana")
    monkeypatch.setenv("COMPOSIO_SHAREPOINT_AUTH_CONFIG_ID", "ac-sp")

    owner_a, owner_b = _auth("m6-owner-a"), _auth("m6-owner-b")

    with TestClient(app) as client:
        firm_a = client.post("/api/workspaces", headers=owner_a, json=TEST_FIRM).json()
        firm_b = client.post("/api/workspaces", headers=owner_b, json=TEST_FIRM).json()
        org_a = firm_a["organization_id"]
        root_a = f"/api/workspaces/{org_a}"
        root_b = f"/api/workspaces/{firm_b['organization_id']}"

        async def fake_link(*, api_key, user_id, auth_config_id, callback_url):
            return {"id": f"ca-{user_id}-{auth_config_id}", "redirect_url": f"https://composio.example/{auth_config_id}"}

        async def fake_get_account(*, api_key, connected_account_id):
            if connected_account_id == "ca-foreign":
                return {"id": connected_account_id, "user_id": firm_b["organization_id"], "status": "ACTIVE"}
            return {"id": connected_account_id, "user_id": org_a, "status": "ACTIVE", "scopes": ["tasks:write"]}

        tool_calls = []
        mode = {"asana": "ok", "sp": "ok", "deny_grant": False}

        async def fake_execute(*, api_key, slug, connected_account_id, user_id, arguments):
            tool_calls.append((slug, connected_account_id, user_id, arguments))
            if mode["deny_grant"] and slug in ("ASANA_GET_A_PROJECT", "SHARE_POINT_GET_ITEM"):
                raise RuntimeError("Forbidden resource")
            if slug == "ASANA_GET_A_PROJECT":
                return {"gid": arguments["project_gid"], "name": "Intake Project"}
            if slug == "SHARE_POINT_GET_ITEM":
                return {"id": arguments["item_id"], "name": "Intake Folder"}
            if slug == "ASANA_CREATE_A_TASK":
                if mode["asana"] == "timeout":
                    raise httpx.ReadTimeout("Asana timed out")
                return {"gid": "task-999", "permalink_url": "https://app.asana.com/0/1/999"}
            if slug == "ASANA_GET_TASKS_FROM_A_PROJECT":
                return [{"gid": "task-recovered", "notes": "note\n\n[cs:asana:key-timeout-1]", "permalink_url": "https://app.asana.com/0/1/rec"}]
            if slug == "SHARE_POINT_UPLOAD_FILE":
                if mode["sp"] == "timeout":
                    raise httpx.ReadTimeout("SharePoint timed out")
                return {"id": "sp-item-1", "webUrl": "https://sp.example/doc"}
            return []

        async def fake_delete(*, api_key, connected_account_id):
            return {"deleted": True}

        monkeypatch.setattr(composio_provider, "create_connection_link", fake_link)
        monkeypatch.setattr(composio_provider, "get_connected_account", fake_get_account)
        monkeypatch.setattr(composio_provider, "execute_tool", fake_execute)
        monkeypatch.setattr(composio_provider, "delete_connected_account", fake_delete)

        # Start & verify Asana and SharePoint for Firm A; foreign account rejected with 403.
        assert client.post(root_a + "/integrations/asana/connect", headers=owner_a,
                           json={"callback_url": "https://app.example/cb"}).json()["status"] == "authorization_pending"
        assert client.post(root_a + "/integrations/asana/verify", headers=owner_a,
                           json={"connected_account_id": "ca-foreign"}).status_code == 403
        assert client.post(root_a + "/integrations/asana/verify", headers=owner_a,
                           json={"connected_account_id": "ca-asana-a"}).json()["status"] == "connected"
        assert client.post(root_a + "/integrations/sharepoint/verify", headers=owner_a,
                           json={"connected_account_id": "ca-sp-a"}).json()["status"] == "connected"

        # Unverified resource grant is rejected (422).
        mode["deny_grant"] = True
        assert client.post(root_a + "/integrations/asana/grants", headers=owner_a,
                           json={"resource_type": "project", "external_id": "proj-bad", "display_name": "Bad"}).status_code == 422
        mode["deny_grant"] = False

        asana_grant = client.post(root_a + "/integrations/asana/grants", headers=owner_a,
                                  json={"resource_type": "project", "external_id": "proj-1", "display_name": "Intake"}).json()
        sp_grant = client.post(root_a + "/integrations/sharepoint/grants", headers=owner_a,
                               json={"resource_type": "folder", "external_id": "fld-1", "display_name": "Client Docs"}).json()

        # Firm B cannot use Firm A's grant.
        contact_b = client.post(root_b + "/contacts", headers=owner_b, json={"full_name": "B Contact"}).json()
        enq_b = client.post(root_b + "/enquiries", headers={**owner_b, "Idempotency-Key": "m6-enq-b1"},
                            json={"contact_id": contact_b["id"], "original_request": "Help B"}).json()
        assert client.post(root_b + "/integrations/asana/tasks", headers=owner_b, json={
            "enquiry_id": enq_b["id"], "grant_id": asana_grant["id"], "title": "Steal", "idempotency_key": "steal-key-1",
        }).status_code == 409

        # Firm A queues Asana task with timeout -> reconciles via marker to task-recovered.
        contact_a = client.post(root_a + "/contacts", headers=owner_a, json={"full_name": "A Contact"}).json()
        enq_a = client.post(root_a + "/enquiries", headers={**owner_a, "Idempotency-Key": "m6-enq-a1"},
                            json={"contact_id": contact_a["id"], "original_request": "Help A"}).json()
        mode["asana"] = "timeout"
        q_task = client.post(root_a + "/integrations/asana/tasks", headers=owner_a, json={
            "enquiry_id": enq_a["id"], "grant_id": asana_grant["id"], "title": "Follow up A", "idempotency_key": "key-timeout-1",
        })
        assert q_task.status_code == 202
        asyncio.run(_run_jobs())
        assert any(call[0] == "ASANA_GET_TASKS_FROM_A_PROJECT" for call in tool_calls)
        assert client.get(root_a + "/jobs?state=succeeded", headers=owner_a).json() != []

        # SharePoint upload timeout -> quarantined (unknown), not silently duplicated.
        doc_a = client.post(root_a + "/documents", headers=owner_a, json={
            "filename": "brief.txt", "original_base64": "QnJpZWY=", "access_category": "firm",
        }).json()
        mode["sp"] = "timeout"
        assert client.post(root_a + "/integrations/sharepoint/file-document", headers=owner_a, json={
            "document_id": doc_a["id"], "grant_id": sp_grant["id"],
        }).status_code == 202
        asyncio.run(_run_jobs())
        assert len(client.get(root_a + "/jobs?state=unknown", headers=owner_a).json()) == 1

        # Disconnect Asana -> revokes grants and blocks queued jobs.
        q2 = client.post(root_a + "/integrations/asana/tasks", headers=owner_a, json={
            "enquiry_id": enq_a["id"], "grant_id": asana_grant["id"], "title": "Blocked task", "idempotency_key": "key-block-2",
        })
        assert q2.status_code == 202
        assert client.post(root_a + "/integrations/asana/disconnect", headers=owner_a).json()["status"] == "disconnected"
        assert len(client.get(root_a + "/jobs?state=blocked", headers=owner_a).json()) == 1
