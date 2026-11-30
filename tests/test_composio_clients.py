"""Contract checks for the project-scoped Composio transport; no live writes."""

import asyncio
import base64
import json

import httpx
import pytest

from apps.api.modules import provider_clients


def _transport(monkeypatch, handler):
    original = httpx.AsyncClient
    monkeypatch.setattr(provider_clients.httpx, "AsyncClient",
                        lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs))


def test_composio_execute_uses_project_key_and_specific_account(monkeypatch):
    def handle(request):
        assert request.headers["x-api-key"] == "project-key"
        if request.method == "GET":
            assert request.url.path.endswith("/connected_accounts/asana-account")
            return httpx.Response(200, json={
                "id": "asana-account", "status": "ACTIVE", "user_id": "crm-user",
                "toolkit": {"slug": "asana"},
            })
        assert request.url.path.endswith("/ASANA_GET_A_TASK")
        assert json.loads(request.content) == {
            "connected_account_id": "asana-account",
            "entity_id": "crm-user",
            "version": "20261008_00",
            "arguments": {"task_gid": "123"},
        }
        return httpx.Response(200, json={"successful": True, "data": {"data": {"gid": "123"}}})

    _transport(monkeypatch, handle)
    result = asyncio.run(provider_clients.ComposioClient("project-key", "asana-account")
                         .execute("ASANA_GET_A_TASK", {"task_gid": "123"}))
    assert result == {"data": {"gid": "123"}}


def test_composio_rejects_account_for_wrong_toolkit(monkeypatch):
    def handle(request):
        assert request.method == "GET"
        return httpx.Response(200, json={
            "id": "asana-account", "status": "ACTIVE", "user_id": "crm-user",
            "toolkit": {"slug": "share_point"},
        })

    _transport(monkeypatch, handle)
    with pytest.raises(provider_clients.ProviderError) as error:
        asyncio.run(provider_clients.ComposioClient("project-key", "asana-account")
                    .execute("ASANA_GET_A_TASK", {"task_gid": "123"}))
    assert not error.value.retryable


def test_composio_auth_failure_is_blocked_without_leaking_response(monkeypatch):
    _transport(monkeypatch, lambda request: httpx.Response(
        401, json={"message": "secret-provider-details"}))
    with pytest.raises(provider_clients.ProviderError) as error:
        asyncio.run(provider_clients.ComposioClient("bad-key", "asana-account")
                    .execute("ASANA_GET_A_TASK", {"task_gid": "123"}))
    assert not error.value.retryable
    assert "secret-provider-details" not in str(error.value)


def test_asana_task_and_sharepoint_folder_shapes(monkeypatch):
    calls = []

    async def fake_execute(self, slug, arguments):
        calls.append((slug, arguments))
        if slug == "ASANA_GET_A_TASK":
            return {"data": {"gid": "123", "name": "Synthetic"}}
        if slug == "SHARE_POINT_LIST_DRIVE_CHILDREN":
            return {"value": [{"id": "folder-1", "name": "TEST-ENQ-123",
                               "webUrl": "https://example.test/folder", "folder": {}}]}
        raise AssertionError("No provider write expected")

    monkeypatch.setattr(provider_clients.ComposioClient, "execute", fake_execute)

    async def run():
        task = await provider_clients.AsanaClient("key", "asana").get_task("123")
        folder = await provider_clients.SharePointClient(
            "key", "sharepoint", "Masterdraft", "/Shared Documents/Pilot"
        ).ensure_folder("drive", "parent", "TEST-ENQ-123")
        assert task["name"] == "Synthetic"
        assert folder["id"] == "folder-1"

    asyncio.run(run())
    assert [slug for slug, _ in calls] == ["ASANA_GET_A_TASK", "SHARE_POINT_LIST_DRIVE_CHILDREN"]


def test_asana_work_create_uses_only_approved_project_and_recovers_by_marker(monkeypatch):
    calls = []
    marker = "Counsel Standard work request: synthetic-id"
    remote = {"gid": "123456", "notes": marker,
              "assignee": {"gid": "654321"},
              "memberships": [{"project": {"gid": "test-project"}}]}

    async def fake_execute(self, slug, arguments):
        calls.append((slug, arguments))
        if slug == "ASANA_GET_TASKS_FROM_A_PROJECT":
            return {"data": [{"gid": "123456", "notes": marker}]}
        if slug == "ASANA_CREATE_A_TASK":
            return {"data": {"gid": "123456"}}
        if slug == "ASANA_GET_A_TASK":
            return {"data": remote}
        raise AssertionError(slug)

    monkeypatch.setattr(provider_clients.ComposioClient, "execute", fake_execute)

    async def run():
        client = provider_clients.AsanaClient("key", "asana")
        assert "assignee" in client.TASK_FIELDS
        assert (await client.find_work_task("test-project", marker))["gid"] == "123456"
        created = await client.create_work_task("test-project", "TEST-Work", marker,
                                                "654321", "2026-10-21T10:00:00Z")
        assert created["gid"] == "123456"
    asyncio.run(run())
    assert calls[0][1]["project_gid"] == "test-project"
    assert calls[2][1]["data"] == {"name": "TEST-Work", "notes": marker,
                                   "assignee": "654321", "due_at": "2026-10-21T10:00:00Z",
                                   "projects": ["test-project"]}


def test_asana_reference_write_is_limited_to_verified_test_form(monkeypatch):
    calls = []
    signature = "https://form.asana.com/?k=test-intake"
    task = {"gid": "123", "name": "TEST-NEW synthetic", "created_by": None,
            "notes": "This task was submitted through TEST - Lead intake v1\n" + signature,
            "memberships": [{"project": {"gid": "test-project"}}]}

    async def fake_execute(self, slug, arguments):
        calls.append((slug, arguments))
        if slug == "ASANA_GET_A_TASK":
            return {"data": task}
        if slug == "ASANA_UPDATE_A_TASK":
            return {"data": {"gid": "123"}}
        raise AssertionError(slug)

    monkeypatch.setattr(provider_clients.ComposioClient, "execute", fake_execute)
    client = provider_clients.AsanaClient("key", "asana")
    asyncio.run(client.append_test_crm_reference("123", "test-project", signature, "TEST-ENQ-123"))
    assert calls[-1][0] == "ASANA_UPDATE_A_TASK"
    assert calls[-1][1]["data"]["notes"].endswith("Counsel Standard CRM reference: TEST-ENQ-123")
    task["memberships"] = [{"project": {"gid": "another-project"}}]
    with pytest.raises(provider_clients.ProviderError):
        asyncio.run(client.append_test_crm_reference("123", "test-project", signature, "TEST-ENQ-123"))
    assert [slug for slug, _ in calls].count("ASANA_UPDATE_A_TASK") == 1
    task["memberships"] = [{"project": {"gid": "test-project"}}]
    task["notes"] = "This task was submitted through TEST - Lead qualification v1\n" + signature
    with pytest.raises(provider_clients.ProviderError):
        asyncio.run(client.append_test_crm_reference("123", "test-project", signature, "TEST-ENQ-123"))
    asyncio.run(client.append_test_crm_reference(
        "123", "test-project", signature, "TEST-ENQ-123", "TEST - Lead qualification v1"))
    assert [slug for slug, _ in calls].count("ASANA_UPDATE_A_TASK") == 2


def test_sharepoint_upload_uses_composio_and_fails_on_name_conflict(monkeypatch):
    calls = []

    async def fake_execute(self, slug, arguments):
        calls.append((slug, arguments))
        if slug == "SHARE_POINT_LIST_DRIVE_CHILDREN":
            return {"value": []}
        if slug == "SHARE_POINT_UPLOAD_LARGE_FILE":
            assert base64.b64decode(arguments["content_base64"]) == b"synthetic"
            assert arguments["conflict_behavior"] == "fail"
            return {"id": "file-1", "webUrl": "https://example.test/file"}
        raise AssertionError(slug)

    monkeypatch.setattr(provider_clients.ComposioClient, "execute", fake_execute)
    client = provider_clients.SharePointClient("key", "sharepoint", "Masterdraft",
                                               "/Shared Documents/Pilot")
    item = asyncio.run(client.upload_new_file("drive", "folder", "synthetic.txt", b"synthetic"))
    assert item["id"] == "file-1"
    assert [slug for slug, _ in calls] == [
        "SHARE_POINT_LIST_DRIVE_CHILDREN", "SHARE_POINT_UPLOAD_LARGE_FILE",
    ]


def test_sharepoint_create_rejects_non_pilot_destination(monkeypatch):
    calls = []

    async def fake_execute(self, slug, arguments):
        calls.append(slug)
        if slug == "SHARE_POINT_LIST_DRIVE_CHILDREN":
            return {"value": []}
        raise AssertionError("SharePoint write should not be attempted")

    monkeypatch.setattr(provider_clients.ComposioClient, "execute", fake_execute)
    client = provider_clients.SharePointClient(
        "key", "sharepoint", "Masterdraft", "/Shared Documents/Other")
    with pytest.raises(provider_clients.ProviderError):
        asyncio.run(client.ensure_folder("drive", "parent", "TEST-ENQ-ASANA-123"))
    assert calls == ["SHARE_POINT_LIST_DRIVE_CHILDREN"]
