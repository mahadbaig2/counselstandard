"""Synthetic contract tests for Asana intake and provider recovery."""

import asyncio
import hashlib
import hmac
import json
import base64
import time
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from apps.api.core.config import load_settings
from apps.api.db.init_db import init_db
from apps.api.db.models import AuditEvent, Enquiry, EnquiryDocument, ProviderEvent, ProviderJob, ProviderLink
from apps.api.db.session import AsyncSessionLocal
from apps.api.main import app
from apps.api.modules import intake_service


client = TestClient(app)
PROJECT = "1234567890000000"
ROUTE = "/api/integrations/asana/webhook/test-route-token-0123456789abcdef"
SECRET = "fake-asana-secret"


def _task(gid: str, name: str = "Fictional Pilot Lead") -> dict:
    return {
        "gid": gid, "name": name, "notes": "Synthetic request for a consultation",
        "created_at": "2026-10-14T10:00:00Z", "completed": False,
        "permalink_url": f"https://app.asana.com/0/{PROJECT}/{gid}",
        "memberships": [{"project": {"gid": PROJECT}, "section": {"gid": "12345"}}],
        "custom_fields": [
            {"gid": "fld-name", "text_value": name},
            {"gid": "fld-email", "text_value": f"pilot-{gid}@example.test"},
            {"gid": "fld-request", "text_value": "Synthetic request for a consultation"},
            {"gid": "fld-origin", "text_value": "verified-pilot-form"},
        ],
    }


def _settings(monkeypatch):
    monkeypatch.delenv("COMPOSIO_WEBHOOK_SECRET", raising=False)
    monkeypatch.delenv("COMPOSIO_ASANA_TRIGGER_SLUG", raising=False)
    monkeypatch.setenv("ASANA_FORM_ORIGIN_SIGNATURE", "")
    monkeypatch.setenv("ASANA_QUALIFICATION_FORM_SIGNATURE", "")
    monkeypatch.setenv("PROVIDER_SYNC_ENABLED", "true")
    monkeypatch.setenv("SHAREPOINT_SYNC_ENABLED", "true")
    monkeypatch.setenv("ASANA_INTAKE_PROJECT_GID", PROJECT)
    monkeypatch.setenv("ASANA_WEBHOOK_ROUTE_TOKEN", "test-route-token-0123456789abcdef")
    monkeypatch.setenv("COMPOSIO_API_KEY", "fake-composio-project-key")
    monkeypatch.setenv("COMPOSIO_ASANA_ACCOUNT_ID", "fake-asana-account")
    monkeypatch.setenv("COMPOSIO_SHAREPOINT_ACCOUNT_ID", "fake-sharepoint-account")
    monkeypatch.setenv("ASANA_INTAKE_OWNER_ID", "usr-test-staff-001")
    monkeypatch.setenv("INTAKE_FIRST_CONTACT_MINUTES", "30")
    monkeypatch.setenv("ASANA_INTAKE_START_AT", "2026-10-14T09:00:00Z")
    monkeypatch.setenv("ASANA_CRM_ID_FIELD_GID", "crm-id-field")
    monkeypatch.setenv("ASANA_FORM_ORIGIN_FIELD_GID", "fld-origin")
    monkeypatch.setenv("ASANA_FORM_ORIGIN_VALUE", "verified-pilot-form")
    monkeypatch.setenv("ASANA_FORM_FIELD_MAP", json.dumps({
        "contact_name": "fld-name", "contact_email": "fld-email", "original_request": "fld-request",
    }))
    monkeypatch.setenv("SHAREPOINT_SITE_NAME", "Masterdraft")
    monkeypatch.setenv("SHAREPOINT_PILOT_PARENT_PATH", "/Shared Documents/Pilot")
    monkeypatch.setenv("SHAREPOINT_PILOT_DRIVE_ID", "fake-drive")
    monkeypatch.setenv("SHAREPOINT_PILOT_PARENT_ITEM_ID", "fake-parent")
    return load_settings()


def _event(gid: str) -> dict:
    return {"resource": {"gid": gid, "resource_type": "task"}, "action": "added",
            "created_at": "2026-10-14T10:00:01Z"}


def test_webhook_verifies_signature_and_deduplicates(monkeypatch):
    asyncio.run(init_db())
    _settings(monkeypatch)
    with client:
        handshake = client.post(ROUTE, headers={"X-Hook-Secret": SECRET}, content=b"")
        assert handshake.status_code == 200
        assert handshake.headers["X-Hook-Secret"] == SECRET

        gid = str(uuid.uuid4().int)[:16]
        body = json.dumps({"events": [_event(gid)]}).encode()
        bad = client.post(ROUTE, headers={"X-Hook-Signature": "bad"}, content=body)
        assert bad.status_code == 401
        signature = hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()
        first = client.post(ROUTE, headers={"X-Hook-Signature": signature}, content=body)
        second = client.post(ROUTE, headers={"X-Hook-Signature": signature}, content=body)
        assert first.status_code == 200 and first.json()["accepted"] == 1
        assert second.status_code == 200 and second.json()["accepted"] == 0
        async def mark_webhook_contract_event_done():
            async with AsyncSessionLocal() as session:
                row = (await session.execute(select(ProviderEvent).where(ProviderEvent.resource_id == gid))).scalars().one()
                row.state = "done"
                await session.commit()
        asyncio.run(mark_webhook_contract_event_done())


def test_composio_webhook_verifies_signature_account_and_task(monkeypatch):
    asyncio.run(init_db())
    _settings(monkeypatch)
    monkeypatch.setenv("COMPOSIO_WEBHOOK_SECRET", "synthetic-composio-secret")
    monkeypatch.setenv("COMPOSIO_ASANA_TRIGGER_SLUG", "ASANA_TASK_CREATED")
    gid = str(uuid.uuid4().int)[:16]
    payload = {"id": "msg-" + uuid.uuid4().hex, "type": "composio.trigger.message",
               "metadata": {"connected_account_id": "fake-asana-account",
                            "trigger_slug": "ASANA_TASK_CREATED"},
               "data": {"task_gid": gid, "project_gid": PROJECT}, "timestamp": "2026-10-14T10:00:00Z"}
    body = json.dumps(payload, separators=(",", ":")).encode()
    webhook_id, timestamp = "wh-" + uuid.uuid4().hex, str(int(time.time()))
    signed = webhook_id.encode() + b"." + timestamp.encode() + b"." + body
    signature = base64.b64encode(hmac.new(
        b"synthetic-composio-secret", signed, hashlib.sha256).digest()).decode()
    headers = {"webhook-id": webhook_id, "webhook-timestamp": timestamp,
               "webhook-signature": "v1," + signature}
    with client:
        url = "/api/integrations/composio/webhook"
        assert client.post(url, headers={**headers, "webhook-signature": "v1,bad"},
                           content=body).status_code == 401
        first = client.post(url, headers=headers, content=body)
        second = client.post(url, headers=headers, content=body)
        assert first.status_code == 200 and first.json()["accepted"] == 1
        assert second.status_code == 200 and second.json()["accepted"] == 0
        other_project = {**payload, "data": {"task_gid": gid, "project_gid": "other-project"}}
        other_body = json.dumps(other_project, separators=(",", ":")).encode()
        other_signed = webhook_id.encode() + b"." + timestamp.encode() + b"." + other_body
        other_signature = base64.b64encode(hmac.new(
            b"synthetic-composio-secret", other_signed, hashlib.sha256).digest()).decode()
        ignored = client.post(url, headers={**headers, "webhook-signature": "v1," + other_signature},
                              content=other_body)
        assert ignored.status_code == 200 and ignored.json() == {"accepted": 0}
        assert client.post(ROUTE, headers={"X-Hook-Secret": SECRET},
                           content=b"").status_code == 410

    async def mark_done():
        async with AsyncSessionLocal() as session:
            row = (await session.execute(select(ProviderEvent).where(
                ProviderEvent.resource_id == gid))).scalars().one()
            row.state = "done"
            await session.commit()
    asyncio.run(mark_done())


@pytest.fixture
def isolated_worker_database(tmp_path, monkeypatch):
    # These tests drain a worker queue, so unrelated jobs from the rest of the suite must be absent.
    database = (tmp_path / "provider-jobs.db").as_posix()
    engine = create_async_engine("sqlite+aiosqlite:///" + database)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(intake_service, "AsyncSessionLocal", factory)
    try:
        asyncio.run(init_db(database_engine=engine, session_factory=factory))
        yield factory
    finally:
        asyncio.run(engine.dispose())


def test_synthetic_task_creates_one_enquiry_and_provider_links(monkeypatch, isolated_worker_database):
    settings = _settings(monkeypatch)
    gid = str(uuid.uuid4().int)[:16]
    task = _task(gid)
    writes = []

    class FakeAsana:
        def __init__(self, api_key, account_id):
            assert (api_key, account_id) == ("fake-composio-project-key", "fake-asana-account")

        async def get_task(self, task_gid):
            assert task_gid == gid
            return task

        async def set_crm_reference(self, task_gid, project_gid, field_gid, display_id):
            assert project_gid == PROJECT
            writes.append((task_gid, field_gid, display_id))

        async def get_attachments(self, task_gid):
            return []

    class FakeSharePoint:
        def __init__(self, *args):
            pass

        async def ensure_folder(self, drive_id, parent_id, name):
            assert (drive_id, parent_id) == ("fake-drive", "fake-parent")
            return {"id": "folder-" + gid, "name": name,
                    "webUrl": "https://example.test/synthetic/" + name, "folder": {}}

    monkeypatch.setattr(intake_service, "AsanaClient", FakeAsana)
    monkeypatch.setattr(intake_service, "SharePointClient", FakeSharePoint)

    async def run():
        async with isolated_worker_database() as session:
            await intake_service.capture_asana_events(session, [_event(gid), _event(gid)], PROJECT)
        assert await intake_service.process_one_event(settings)
        assert not await intake_service.process_one_event(settings)
        assert await intake_service.process_one_job(settings)
        assert await intake_service.process_one_job(settings)
        assert await intake_service.process_one_job(settings)
        async with isolated_worker_database() as session:
            enquiries = (await session.execute(select(Enquiry).where(Enquiry.display_id == f"TEST-ENQ-ASANA-{gid}"))).scalars().all()
            links = (await session.execute(select(ProviderLink).where(ProviderLink.enquiry_id == enquiries[0].id))).scalars().all()
            assert len(enquiries) == 1
            assert enquiries[0].source_channel == "asana_form"
            assert enquiries[0].is_test
            assert enquiries[0].next_action_due.isoformat().startswith("2026-10-14T10:30:00")
            assert {x.provider for x in links} == {"asana", "sharepoint"}
            assert all(x.sync_state == "synced" for x in links)
        async with isolated_worker_database() as session:
            await intake_service.capture_asana_events(session, [_event(gid)], PROJECT)
        assert not await intake_service.process_one_event(settings)

    asyncio.run(run())
    assert writes == [(gid, "crm-id-field", f"TEST-ENQ-ASANA-{gid}")]


def test_synthetic_attachment_is_copied_once_and_linked_to_source(monkeypatch, isolated_worker_database):
    settings = _settings(monkeypatch)
    gid = str(uuid.uuid4().int)[:16]
    attachment_gid = str(uuid.uuid4().int)[:16]
    content = b"synthetic document contents"

    class FakeAsana:
        def __init__(self, *args):
            pass

        async def set_crm_reference(self, *args):
            pass

        async def get_attachments(self, task_gid):
            assert task_gid == gid
            return [{"gid": attachment_gid}]

        async def get_attachment(self, item_gid):
            assert item_gid == attachment_gid
            return {"gid": item_gid, "name": "test.pdf", "parent": {"gid": gid}}

        async def download_attachment(self, attachment):
            return content

    class FakeSharePoint:
        uploads = []

        def __init__(self, *args):
            pass

        async def ensure_folder(self, drive_id, parent_id, name):
            return {"id": "folder-" + gid, "webUrl": "https://example.test/folder", "folder": {}}

        async def upload_new_file(self, drive_id, folder_id, name, body):
            assert (drive_id, folder_id) == ("fake-drive", "folder-" + gid)
            self.uploads.append((name, body))
            return {"id": "file-" + attachment_gid, "webUrl": "https://example.test/test.pdf"}

    monkeypatch.setattr(intake_service, "AsanaClient", FakeAsana)
    monkeypatch.setattr(intake_service, "SharePointClient", FakeSharePoint)

    async def run():
        async with isolated_worker_database() as session:
            await intake_service.import_asana_task(session, _task(gid), settings)
            enquiry = (await session.execute(select(Enquiry).where(
                Enquiry.display_id == f"TEST-ENQ-ASANA-{gid}"))).scalars().one()
            enquiry_id = enquiry.id
        for _ in range(20):
            processed = await intake_service.process_one_job(settings)
            async with isolated_worker_database() as session:
                synced = (await session.execute(select(EnquiryDocument).where(
                    EnquiryDocument.source_id == attachment_gid,
                    EnquiryDocument.state == "synced"))).scalars().first()
                if not processed:
                    # Advance a dependency retry without waiting for its timer.
                    retrying = (await session.execute(select(ProviderJob).where(
                        ProviderJob.enquiry_id == enquiry_id,
                        ProviderJob.state == "retry"))).scalars().all()
                    for item in retrying:
                        item.next_attempt_at = None
                    await session.commit()
            if synced:
                break
        else:
            assert False, "synthetic attachment job was not processed"
        async with isolated_worker_database() as session:
            document = (await session.execute(select(EnquiryDocument).where(
                EnquiryDocument.source_id == attachment_gid))).scalars().one()
            assert document.state == "synced"
            assert document.sha256 == hashlib.sha256(content).hexdigest()
            assert document.sharepoint_item_id == "file-" + attachment_gid
            assert document.file_name == f"asana-{attachment_gid}-test.pdf"
    asyncio.run(run())
    assert FakeSharePoint.uploads == [(f"asana-{attachment_gid}-test.pdf", content)]


def test_pipeline_requires_evidence_and_management_decision():
    asyncio.run(init_db())
    headers = {"X-User-Id": "usr-test-staff-001"}
    management = {"X-User-Id": "usr-test-manager-001"}
    created = client.post("/api/enquiries", headers=headers, json={
        "contact_name": "Synthetic Pipeline Applicant",
        "contact_email": f"pipeline-{uuid.uuid4().hex}@example.test",
        "original_request": "Synthetic consultation request",
    })
    assert created.status_code == 201
    enquiry = created.json()
    url = f"/api/enquiries/{enquiry['id']}/stage"

    def move(stage, extras=None, actor=headers):
        nonlocal enquiry
        response = client.patch(url, headers=actor, json={
            "new_stage": stage, "expected_version": enquiry["version"],
            "next_action": "Review next intake step", "next_action_due": "2026-10-20T10:00:00Z",
            **(extras or {}),
        })
        if response.status_code == 200:
            enquiry = response.json()
        return response

    assert move("meeting_booked", {"meeting_at": "2026-10-21T10:00:00Z"}).status_code == 400
    assert move("contact_in_progress").status_code == 200
    assert move("qualification_pending").status_code == 200
    assert move("qualified_ready_for_meeting").status_code == 400
    assert move("qualified_ready_for_meeting", {"qualification_summary": "Enough facts for consultation; no legal opinion"}).status_code == 200
    assert move("meeting_booked", {"meeting_at": "2026-10-21T10:00:00Z"}).status_code == 200
    assert move("meeting_completed", {"meeting_outcome": "Synthetic meeting held; scope to review"}).status_code == 200
    decision = {"management_decision": "Synthetic scope approved for consultation", "decision_outcome": "approved"}
    assert move("decision_engagement", decision).status_code == 403
    assert move("decision_engagement", decision, management).status_code == 200
    assert move("closed", {"disposition": "converted"}).status_code == 400
    assert move("closed", {"disposition": "converted", "closure_reason": "Synthetic engagement handed to casework"}).status_code == 200
    assert enquiry["next_action"] is None
    assert move("new").status_code == 400


def test_contact_attempt_records_reached_once_and_requires_due_date():
    asyncio.run(init_db())
    headers = {"X-User-Id": "usr-test-staff-001"}
    created = client.post("/api/enquiries", headers=headers, json={
        "contact_name": "Synthetic Contact Outcome",
        "contact_email": f"contact-{uuid.uuid4().hex}@example.test",
        "original_request": "Synthetic request",
    }).json()
    url = f"/api/enquiries/{created['id']}/contact-attempt"
    invalid = client.post(url, headers=headers, json={
        "expected_version": created["version"], "channel": "phone", "outcome": "reached",
        "next_action": "Qualify", "next_action_due": "2026-10-20T10:00:00",
    })
    assert invalid.status_code == 400
    reached = client.post(url, headers=headers, json={
        "expected_version": created["version"], "channel": "phone", "outcome": "reached",
        "next_action": "Qualify", "next_action_due": "2026-10-20T10:00:00Z",
    })
    assert reached.status_code == 200
    assert reached.json()["stage"] == "contact_in_progress"
    assert reached.json()["first_contact_at"]
    attempts = client.get(f"/api/enquiries/{created['id']}/contact-attempts", headers=headers).json()
    assert len(attempts) == 1 and attempts[0]["outcome"] == "reached"


def test_management_metrics_keep_synthetic_cohort_separate():
    asyncio.run(init_db())
    management = {"X-User-Id": "usr-test-manager-001"}
    staff = {"X-User-Id": "usr-test-staff-001"}
    created = client.post("/api/enquiries", headers=staff, json={
        "contact_name": "Synthetic Metrics Lead",
        "contact_email": f"metrics-{uuid.uuid4().hex}@example.test",
        "original_request": "Synthetic enquiry for metrics",
    })
    assert created.status_code == 201
    forbidden = client.get("/api/metrics/intake", headers=staff)
    assert forbidden.status_code == 403
    synthetic = client.get("/api/metrics/intake?is_test=true", headers=management)
    live = client.get("/api/metrics/intake", headers=management)
    assert synthetic.status_code == live.status_code == 200
    assert synthetic.json()["cohort"] == "synthetic"
    assert synthetic.json()["counts"]["new"] >= 1
    assert synthetic.json()["counts"]["total"] >= synthetic.json()["counts"]["new"]
    assert live.json()["cohort"] == "live"


def test_reconciliation_enqueues_only_tasks_after_cutover(monkeypatch):
    asyncio.run(init_db())
    settings = _settings(monkeypatch)
    current_gid = str(uuid.uuid4().int)[:16]
    old_gid = str(uuid.uuid4().int)[:16]

    class FakeAsana:
        def __init__(self, *args):
            pass

        async def list_project_tasks(self, project_gid):
            assert project_gid == PROJECT
            return [
                {"gid": old_gid, "created_at": "2026-10-13T10:00:00Z", "modified_at": "2026-10-14T10:00:00Z"},
                {"gid": current_gid, "created_at": "2026-10-14T10:00:00Z", "modified_at": "2026-10-14T10:01:00Z"},
            ]

    monkeypatch.setattr(intake_service, "AsanaClient", FakeAsana)

    async def run():
        assert await intake_service.reconcile_asana_project(settings) == 1
        assert await intake_service.reconcile_asana_project(settings) == 0
        async with AsyncSessionLocal() as session:
            current = (await session.execute(select(ProviderEvent).where(
                ProviderEvent.resource_id == current_gid))).scalars().one()
            old = (await session.execute(select(ProviderEvent).where(
                ProviderEvent.resource_id == old_gid))).scalars().first()
            assert current.state == "pending" and old is None
            current.state = "done"
            await session.commit()
    asyncio.run(run())


def test_manual_task_without_form_marker_requires_review(monkeypatch):
    asyncio.run(init_db())
    settings = _settings(monkeypatch)
    gid = str(uuid.uuid4().int)[:16]
    task = _task(gid)
    task["custom_fields"] = [field for field in task["custom_fields"] if field["gid"] != "fld-origin"]
    try:
        intake_service.project_form_values(task, settings)
        assert False, "manual task should not be imported"
    except intake_service.NeedsReview as exc:
        assert "form-origin" in str(exc) or "intake-form" in str(exc)


def test_published_test_form_maps_notes_without_sharepoint_work(monkeypatch):
    asyncio.run(init_db())
    _settings(monkeypatch)
    signature = "https://form.asana.com/?k=fictional-intake&d=1234567890000003"
    monkeypatch.setenv("ASANA_FORM_ORIGIN_SIGNATURE", signature)
    monkeypatch.setenv("ASANA_CRM_ID_FIELD_GID", "")
    monkeypatch.setenv("SHAREPOINT_SYNC_ENABLED", "false")
    monkeypatch.setenv("ASANA_FORM_FIELD_MAP", json.dumps({
        "contact_name": "$task.name",
        "safe_contact_method": "$notes:Safe contact method",
        "contact_value": "$notes:Safe contact value - email or phone with country code; NONE if unsafe",
        "contact_permission": "$notes:Contact permission",
        "original_request": "$notes:Service needed and brief enquiry summary",
    }))
    settings = load_settings()
    gid = str(uuid.uuid4().int)[:16]
    task = _task(gid, "TEST-FORM-INTAKE-NEW | Synthetic caller")
    task["created_by"] = None
    task["custom_fields"] = []
    task["notes"] = (
        "Name:\n\nTEST-FORM-INTAKE-NEW | Synthetic caller\n\n"
        "Safe contact method:\n\nPhone\n\n"
        "Safe contact value - email or phone with country code; NONE if unsafe:\n\n"
        "+000000000000\n\nContact permission:\n\nEnquiry response permitted\n\n"
        "Service needed and brief enquiry summary:\n\nSynthetic consultation request\n\n"
        "Deadline or urgency:\n\nNo known deadline\n\n"
        "This task was submitted through TEST - Lead intake v1\n" + signature
    )
    values = intake_service.project_form_values(task, settings)
    assert values["contact_phone"] == "+000000000000"
    assert values["original_request"] == "Synthetic consultation request"

    async def run():
        async with AsyncSessionLocal() as session:
            enquiry_id = await intake_service.import_asana_task(session, task, settings)
            jobs = (await session.execute(select(ProviderJob).where(
                ProviderJob.enquiry_id == enquiry_id))).scalars().all()
            assert [(job.provider, job.operation) for job in jobs] == [
                ("asana", "append_crm_reference")]

    asyncio.run(run())
    task["notes"] = task["notes"].replace("Lead intake v1", "Lead qualification v1")
    with pytest.raises(intake_service.NeedsReview):
        intake_service.project_form_values(task, settings)
    task["notes"] = task["notes"].replace("Lead qualification v1", "Lead intake v1")
    task["memberships"] = [{"project": {"gid": "another-project"}}]
    with pytest.raises(intake_service.NeedsReview):
        intake_service.project_form_values(task, settings)


def test_qualification_form_links_to_canonical_lead_without_new_enquiry(monkeypatch):
    asyncio.run(init_db())
    _settings(monkeypatch)
    monkeypatch.setenv("SHAREPOINT_SYNC_ENABLED", "false")
    signature = "https://form.asana.com/?k=fictional-review&d=1234567890000003"
    monkeypatch.setenv("ASANA_QUALIFICATION_FORM_SIGNATURE", signature)
    settings = load_settings()
    canonical_gid = str(uuid.uuid4().int)[:16]
    review_gid = str(uuid.uuid4().int)[:16]
    review = _task(review_gid, "TEST-FORM-QUAL-NEW | Synthetic review")
    review["created_by"] = None
    review["custom_fields"] = []
    review["notes"] = (
        "Name:\n\nTEST-FORM-QUAL-NEW | Synthetic review\n\n"
        "Canonical lead task URL:\n\n"
        f"https://app.asana.com/1/1234567890000003/project/{PROJECT}/task/{canonical_gid}\n\n"
        "Review decision:\n\nReady for consultation booking\n\n"
        "This task was submitted through TEST - Lead qualification v1\n" + signature
    )

    async def run():
        async with AsyncSessionLocal() as session:
            enquiry_id = await intake_service.import_asana_task(session, _task(canonical_gid), settings)
            linked_id = await intake_service.import_asana_task(session, review, settings)
            assert linked_id == enquiry_id
            assert await intake_service.import_asana_task(session, review, settings) == enquiry_id
            enquiry = await session.get(Enquiry, enquiry_id)
            assert enquiry.stage == "new"
            links = (await session.execute(select(ProviderLink).where(
                ProviderLink.enquiry_id == enquiry_id))).scalars().all()
            assert {(link.provider, link.resource_type) for link in links} == {
                ("asana", "task"), ("asana", "qualification_review")}
            assert next(link for link in links if link.resource_type == "qualification_review").sync_state == "review"
            review_job = (await session.execute(select(ProviderJob).where(
                ProviderJob.enquiry_id == enquiry_id,
                ProviderJob.provider == "asana",
                ProviderJob.operation == "append_crm_reference",
                ProviderJob.job_key == f"asana-reference:{review_gid}",
            ))).scalars().one()
            writes = []

            class FakeAsana:
                def __init__(self, *args):
                    pass

                async def append_test_crm_reference(self, *args, **kwargs):
                    writes.append((args, kwargs))

            monkeypatch.setattr(intake_service, "AsanaClient", FakeAsana)
            await intake_service._run_job(session, review_job, settings)
            assert writes[0][1]["form_name"] == "TEST - Lead qualification v1"
            assert writes[0][0][0] == review_gid
            review_link = next(link for link in links if link.resource_type == "qualification_review")
            await session.refresh(review_link)
            assert review_link.sync_state == "review"
            assert review_link.snapshot["crm_reference_written"] is True
            enquiries = (await session.execute(select(Enquiry).where(
                Enquiry.display_id == f"TEST-ENQ-ASANA-{canonical_gid}"))).scalars().all()
            assert len(enquiries) == 1

    asyncio.run(run())
    review["notes"] = review["notes"].replace(f"/project/{PROJECT}/", "/project/other-project/")
    async def reject_other_project():
        async with AsyncSessionLocal() as session:
            with pytest.raises(intake_service.NeedsReview):
                await intake_service.import_asana_task(session, review, settings)
    asyncio.run(reject_other_project())


def test_management_retry_is_permission_checked_and_audited():
    asyncio.run(init_db())
    gid = str(uuid.uuid4().int)[:16]

    async def seed():
        async with AsyncSessionLocal() as session:
            row = ProviderEvent(provider="asana", event_key=uuid.uuid4().hex,
                                resource_id=gid, project_id=PROJECT, payload={},
                                state="review", last_error="Synthetic ambiguous match")
            session.add(row)
            await session.commit()
            return row.id

    row_id = asyncio.run(seed())
    url = f"/api/integrations/retry/event/{row_id}"
    assert client.post(url, headers={"X-User-Id": "usr-test-staff-001"}).status_code == 403
    response = client.post(url, headers={"X-User-Id": "usr-test-manager-001"})
    assert response.status_code == 200 and response.json()["state"] == "pending"

    async def check():
        async with AsyncSessionLocal() as session:
            rows = (await session.execute(select(AuditEvent).where(
                AuditEvent.entity_type == "provider_event", AuditEvent.entity_id == row_id))).scalars().all()
            assert len(rows) == 1 and rows[0].operation == "retry_provider_work"
            event = await session.get(ProviderEvent, row_id)
            event.state = "done"
            await session.commit()
    asyncio.run(check())


def test_ambiguous_contact_enters_review_without_creating_enquiry(monkeypatch):
    asyncio.run(init_db())
    settings = _settings(monkeypatch)
    gid = str(uuid.uuid4().int)[:16]
    task = _task(gid, name="Different Person")
    task["custom_fields"][1]["text_value"] = "client.alpha.test@example.com"

    class FakeAsana:
        def __init__(self, *args):
            pass

        async def get_task(self, task_gid):
            return task

    monkeypatch.setattr(intake_service, "AsanaClient", FakeAsana)

    async def run():
        async with AsyncSessionLocal() as session:
            await intake_service.capture_asana_events(session, [_event(gid)], PROJECT)
        await intake_service.process_one_event(settings)
        async with AsyncSessionLocal() as session:
            event = (await session.execute(select(ProviderEvent).where(ProviderEvent.resource_id == gid))).scalars().one()
            assert event.state == "review"
            enquiry = (await session.execute(select(Enquiry).where(Enquiry.display_id == f"TEST-ENQ-ASANA-{gid}"))).scalars().first()
            assert enquiry is None

    asyncio.run(run())
