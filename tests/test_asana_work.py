"""Outbound synthetic work is scoped, idempotent and recoverable."""

import asyncio
import json
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select

from apps.api.core.config import load_settings
from apps.api.db.init_db import init_db
from apps.api.db.models import AuditEvent, Enquiry, ProviderJob, ProviderLink
from apps.api.db.session import AsyncSessionLocal
from apps.api.main import app
from apps.api.modules import intake_service
from apps.api.modules.provider_clients import ProviderError


PROJECT = "1234567890000000"
CRM_OWNER = "usr-test-staff-001"
ASANA_OWNER = "1234567890000002"
client = TestClient(app)


def _settings(monkeypatch):
    monkeypatch.setenv("PROVIDER_SYNC_ENABLED", "true")
    monkeypatch.setenv("SHAREPOINT_SYNC_ENABLED", "false")
    monkeypatch.setenv("COMPOSIO_API_KEY", "synthetic-key")
    monkeypatch.setenv("COMPOSIO_ASANA_ACCOUNT_ID", "synthetic-asana")
    monkeypatch.setenv("COMPOSIO_SHAREPOINT_ACCOUNT_ID", "synthetic-sharepoint")
    monkeypatch.setenv("ASANA_INTAKE_PROJECT_GID", PROJECT)
    monkeypatch.setenv("ASANA_WORK_ENABLED", "true")
    monkeypatch.setenv("ASANA_WORK_ASSIGNEE_MAP", json.dumps({CRM_OWNER: ASANA_OWNER}))
    return load_settings()


def _enquiry():
    headers = {"X-User-Id": CRM_OWNER}
    created = client.post("/api/enquiries", headers=headers, json={
        "contact_name": "Fictional Work " + uuid.uuid4().hex[:8],
        "contact_email": f"work-{uuid.uuid4().hex}@example.test",
        "original_request": "Synthetic outbound work test", "next_action": "Call this fictional lead",
        "next_action_due": "2026-10-21T10:00:00Z",
    })
    assert created.status_code == 201, created.text
    enquiry = created.json()
    assigned = client.patch(f"/api/enquiries/{enquiry['id']}/assign", headers=headers,
                            json={"owner_id": CRM_OWNER, "expected_version": enquiry["version"]})
    assert assigned.status_code == 200, assigned.text
    return assigned.json(), headers


def test_work_request_permissions_scope_and_idempotency(monkeypatch):
    asyncio.run(init_db())
    _settings(monkeypatch)
    enquiry, headers = _enquiry()
    url = f"/api/integrations/enquiries/{enquiry['id']}/asana-work"
    payload = {"expected_version": enquiry["version"]}
    assert client.post(url, json=payload).status_code == 401
    assert client.post(url, headers=headers, json={"expected_version": 0}).status_code == 409
    first = client.post(url, headers=headers, json=payload)
    second = client.post(url, headers=headers, json=payload)
    assert first.status_code == 202, first.text
    assert second.status_code == 202 and second.json()["existing"] is True
    assert first.json()["id"] == second.json()["id"]

    async def audit():
        async with AsyncSessionLocal() as session:
            rows = (await session.execute(select(AuditEvent).where(
                AuditEvent.entity_id == enquiry["id"],
                AuditEvent.operation == "request_asana_work"))).scalars().all()
            assert len(rows) == 1 and rows[0].actor_id == CRM_OWNER
            job = await session.get(ProviderJob, first.json()["id"])
            job.state = "done"  # Leave no pending synthetic worker item for other tests.
            await session.commit()
    asyncio.run(audit())

    other, other_headers = _enquiry()
    monkeypatch.setenv("ASANA_WORK_ASSIGNEE_MAP", "{}")
    assert client.post(f"/api/integrations/enquiries/{other['id']}/asana-work",
                       headers=other_headers, json={"expected_version": other["version"]}).status_code == 400
    monkeypatch.setenv("ASANA_WORK_ASSIGNEE_MAP", json.dumps({CRM_OWNER: ASANA_OWNER}))
    monkeypatch.setenv("ASANA_INTAKE_PROJECT_GID", "999999")
    assert client.post(f"/api/integrations/enquiries/{other['id']}/asana-work",
                       headers=other_headers, json={"expected_version": other["version"]}).status_code == 400


def test_automatic_work_queues_only_ready_crm_enquiries_once(monkeypatch):
    asyncio.run(init_db())
    settings = _settings(monkeypatch)
    ready, _ = _enquiry()
    imported, _ = _enquiry()
    no_due, _ = _enquiry()

    async def prepare_and_scan():
        async with AsyncSessionLocal() as session:
            previous = (await session.execute(select(Enquiry).where(
                Enquiry.id.not_in([ready["id"], imported["id"], no_due["id"]])
            ))).scalars().all()
            for row in previous:
                row.source_channel = "asana_form"
            imported_row = await session.get(Enquiry, imported["id"])
            imported_row.source_channel = "asana_form"
            no_due_row = await session.get(Enquiry, no_due["id"])
            no_due_row.next_action_due = None
            await session.commit()
        settings.asana_work_auto_enabled = True
        assert await intake_service.enqueue_automatic_asana_work(settings) == 1
        assert await intake_service.enqueue_automatic_asana_work(settings) == 0
        async with AsyncSessionLocal() as session:
            jobs = (await session.execute(select(ProviderJob).where(
                ProviderJob.operation == "create_work_task",
                ProviderJob.enquiry_id.in_([ready["id"], imported["id"], no_due["id"]])
            ))).scalars().all()
            assert len(jobs) == 1 and jobs[0].enquiry_id == ready["id"]
            assert jobs[0].payload["project_gid"] == PROJECT
            assert jobs[0].payload["assignee_gid"] == ASANA_OWNER
            events = (await session.execute(select(AuditEvent).where(
                AuditEvent.entity_id == ready["id"],
                AuditEvent.operation == "request_asana_work"))).scalars().all()
            assert len(events) == 1 and events[0].client_surface == "automation"
            jobs[0].state = "done"
            await session.commit()
    asyncio.run(prepare_and_scan())


def test_uncertain_asana_create_recovers_one_task_and_syncs_status(monkeypatch):
    asyncio.run(init_db())
    settings = _settings(monkeypatch)
    enquiry, headers = _enquiry()
    response = client.post(f"/api/integrations/enquiries/{enquiry['id']}/asana-work", headers=headers,
                           json={"expected_version": enquiry["version"]})
    assert response.status_code == 202
    job_id = response.json()["id"]
    remote = {}
    calls = []

    class FakeAsana:
        def __init__(self, *_args):
            pass

        async def find_work_task(self, project_gid, marker):
            assert project_gid == PROJECT
            return remote.get(marker)

        async def get_task(self, gid):
            return next(task for task in remote.values() if task["gid"] == gid)

        async def create_work_task(self, project_gid, name, notes, assignee, due):
            calls.append((project_gid, name, notes, assignee, due))
            marker = next(line for line in notes.splitlines() if line.startswith("Counsel Standard work request:"))
            task = {"gid": "1234567890123456", "name": name, "notes": notes,
                    "assignee": {"gid": assignee}, "due_at": due,
                    "memberships": [{"project": {"gid": project_gid}}],
                    "permalink_url": f"https://app.asana.com/0/{PROJECT}/1234567890123456",
                    "completed": False}
            remote[marker] = task
            raise ProviderError("Composio timed out after Asana created the task")

    monkeypatch.setattr(intake_service, "AsanaClient", FakeAsana)

    async def run():
        async with AsyncSessionLocal() as session:
            job = await session.get(ProviderJob, job_id)
            try:
                await intake_service._run_job(session, job, settings)
            except ProviderError:
                await session.rollback()
            else:
                raise AssertionError("Expected uncertain provider outcome")
        async with AsyncSessionLocal() as session:
            job = await session.get(ProviderJob, job_id)
            await intake_service._run_job(session, job, settings)
            links = (await session.execute(select(ProviderLink).where(
                ProviderLink.enquiry_id == enquiry["id"],
                ProviderLink.resource_type == "work_task"))).scalars().all()
            assert len(links) == 1 and links[0].sync_state == "pending"
            lifecycle = await session.scalar(select(ProviderJob).where(
                ProviderJob.job_key == f"asana-lifecycle:{enquiry['id']}:{enquiry['version']}"))
            assert lifecycle is not None
            lifecycle.state = "done"  # This test covers create recovery; lifecycle has its own tests.
            task = next(iter(remote.values()))
            # Pre-fix CRM requests included microseconds, but Asana returns only
            # whole seconds. This is the same due time, not a staff edit.
            links[0].snapshot = {**links[0].snapshot,
                                 "requested_due_at": "2026-10-21T10:00:00.413263Z"}
            await session.commit()
            task["completed"] = True
            assert await intake_service.reconcile_asana_work(settings) >= 1
            await session.refresh(links[0])
            assert links[0].snapshot["completed"] is True
            assert links[0].sync_state == "synced"
            record = await session.get(Enquiry, enquiry["id"])
            assert record.stage == enquiry["stage"]
            task["assignee"] = {"gid": "999999"}
            await intake_service.import_asana_task(session, task, settings)
            await session.refresh(links[0])
            assert links[0].sync_state == "review"
            job.state = "done"
            await session.commit()
    asyncio.run(run())
    assert len(calls) == 1
    assert calls[0][0] == PROJECT and calls[0][3] == ASANA_OWNER
    assert calls[0][1].startswith(enquiry["display_id"] + " · ")
    assert "CRM reference:" in calls[0][2]


def test_mcp_request_status_and_retry_are_scoped_and_audited(monkeypatch):
    asyncio.run(init_db())
    _settings(monkeypatch)
    enquiry, _ = _enquiry()
    headers = {"Authorization": "Bearer counsel_test_mcp_bearer_token_99999",
               "X-Client-Surface": "chatgpt_mcp"}

    def call(name):
        response = client.post("/mcp", headers=headers, json={
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": name, "arguments": {"enquiry_id": enquiry["id"],
                                                     **({"expected_version": enquiry["version"]}
                                                        if name == "counsel_request_asana_work" else {})}},
        })
        assert response.status_code == 200
        return response.json()["result"]

    requested = json.loads(call("counsel_request_asana_work")["content"][0]["text"])
    assert requested["state"] == "pending"
    status = json.loads(call("counsel_get_asana_work")["content"][0]["text"])
    assert status["request"]["id"] == requested["id"] and status["task"] is None

    async def fail_job():
        async with AsyncSessionLocal() as session:
            job = await session.get(ProviderJob, requested["id"])
            job.state = "failed"
            job.last_error = "Synthetic provider timeout"
            await session.commit()
    asyncio.run(fail_job())
    retried = json.loads(call("counsel_retry_asana_work")["content"][0]["text"])
    assert retried == {"id": requested["id"], "state": "pending"}
    async def audit_and_settle():
        async with AsyncSessionLocal() as session:
            events = (await session.execute(select(AuditEvent).where(
                AuditEvent.entity_id == enquiry["id"],
                AuditEvent.operation.in_(["request_asana_work", "retry_asana_work"])))).scalars().all()
            assert {event.operation for event in events} == {"request_asana_work", "retry_asana_work"}
            assert all(event.client_surface == "chatgpt_mcp" for event in events)
            job = await session.get(ProviderJob, requested["id"])
            job.state = "done"
            await session.commit()
    asyncio.run(audit_and_settle())
