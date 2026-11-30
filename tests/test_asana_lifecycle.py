import asyncio
import copy
import pytest
from sqlalchemy import select
from apps.api.db.init_db import init_db
from apps.api.db.models import Enquiry, ProviderJob, ProviderLink
from apps.api.db.session import AsyncSessionLocal
from apps.api.modules.asana_lifecycle import DEFAULT_SECTIONS, section_target
from apps.api.modules import intake_service
from apps.api.modules.provider_clients import ProviderError
from tests.test_asana_work import _settings, _enquiry, client, PROJECT, ASANA_OWNER


def test_mapping_rejects_missing_ambiguous_and_foreign_sections(monkeypatch):
    settings = _settings(monkeypatch)
    for sections in [[], [{"gid": "1", "name": "07 Meeting booked"}, {"gid": "2", "name": "07 Meeting booked"}]]:
        with pytest.raises(ProviderError):
            section_target(settings, "meeting_booked", sections)
    settings.asana_stage_section_map = '{"meeting_booked":"foreign"}'
    with pytest.raises(ProviderError):
        section_target(settings, "meeting_booked", [{"gid": "1", "name": "07 Meeting booked"}])


def test_stage_changes_queue_and_retry_projects_latest_state(monkeypatch):
    asyncio.run(init_db())
    settings = _settings(monkeypatch)
    enquiry, headers = _enquiry()
    section_ids = {stage: str(i+100) for i, stage in enumerate(DEFAULT_SECTIONS)}
    sections = [{"gid": section_ids[k], "name": v} for k, v in DEFAULT_SECTIONS.items()
                if k not in {"identity_review", "awaiting_info", "assessment", "meeting_requested"}]
    task = {}
    fail_move = [True]
    class FakeAsana:
        def __init__(self, *args): self.composio = self
        async def list_sections(self, project): assert project == PROJECT; return sections
        async def get_task(self, gid): return copy.deepcopy(task)
        async def execute(self, slug, args):
            if slug == "ASANA_UPDATE_A_TASK":
                data = args["data"]
                task.update({k:v for k,v in data.items() if k != "assignee" and v is not None})
                task["assignee"] = {"gid": data["assignee"]}
            elif slug == "ASANA_SUBMIT_PARALLEL_REQUESTS":
                task.update(args["data"]["actions"][0]["data"])
            elif slug == "ASANA_ADD_TASK_TO_SECTION":
                if fail_move[0]:
                    fail_move[0] = False
                    raise ProviderError("Synthetic temporary failure")
                task["memberships"][0]["section"] = {"gid": args["section_gid"]}
            else: raise AssertionError(slug)
    monkeypatch.setattr(intake_service, "AsanaClient", FakeAsana)
    async def setup():
        async with AsyncSessionLocal() as db:
            job = ProviderJob(job_key=f"fixture:{enquiry['id']}", provider="asana", operation="create_work_task",
                              enquiry_id=enquiry["id"], state="done", payload={"assignee_gid": ASANA_OWNER})
            db.add(job); await db.flush()
            task.update(gid="123", name="Keep my title", notes=f"Staff note\nNext action: OLD\nCounsel Standard work request: {job.id}",
                        assignee={"gid": ASANA_OWNER}, completed=False,
                        memberships=[{"project":{"gid":PROJECT},"section":{"gid":section_ids["new"]}}])
            db.add(ProviderLink(enquiry_id=enquiry["id"],provider="asana",resource_type="work_task",
                                external_id="123",snapshot={"work_request_id":job.id,"requested_assignee_gid":ASANA_OWNER}))
            await db.commit()
    asyncio.run(setup())
    r=client.patch(f"/api/enquiries/{enquiry['id']}/stage",headers=headers,json={
        "new_stage":"contact_in_progress","expected_version":enquiry["version"],
        "next_action":"New action","next_action_due":"2026-10-22T12:00:00Z"})
    assert r.status_code==200,r.text
    version=r.json()["version"]
    async def verify():
        async with AsyncSessionLocal() as db:
            job=await db.scalar(select(ProviderJob).where(ProviderJob.job_key==f"asana-lifecycle:{enquiry['id']}:{version}"))
            assert job
            with pytest.raises(ProviderError,match="temporary"):
                await intake_service._run_job(db,job,settings)
            await db.rollback()
        async with AsyncSessionLocal() as db:
            row=await db.get(Enquiry,enquiry["id"])
            row.stage="closed";row.next_action=None;row.next_action_due=None
            row.closure_reason="Synthetic closure";row.disposition="withdrawn"
            await db.commit()
        async with AsyncSessionLocal() as db:
            job=await db.scalar(select(ProviderJob).where(ProviderJob.job_key==f"asana-lifecycle:{enquiry['id']}:{version}"))
            await intake_service._run_job(db,job,settings)
            await db.commit()
            assert task["completed"] is True and task["due_at"] is None
            assert task["memberships"][0]["section"]["gid"]==section_ids["closed"]
            assert task["name"]=="Keep my title" and "Staff note" in task["notes"]
            assert "OLD" not in task["notes"] and "CRM stage: closed" in task["notes"]
            await intake_service._run_job(db,job,settings) # Replay remains safe.
            link=await db.scalar(select(ProviderLink).where(ProviderLink.enquiry_id==enquiry["id"]))
            assert link.sync_state=="synced" and link.snapshot["crm_stage"]=="closed"
            job.state="done"
            # This suite shares a database; do not expose the fake remote task
            # to later reconciliation tests.
            await db.delete(link)
            for pending in (await db.scalars(select(ProviderJob).where(
                    ProviderJob.enquiry_id == enquiry["id"]))).all():
                pending.state = "done"
            await db.commit()
    asyncio.run(verify())
