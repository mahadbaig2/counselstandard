"""CRM-owned lifecycle projection onto the existing linked Asana work task."""
import json
import re
from datetime import timezone
from sqlalchemy import select
from apps.api.db.models import Enquiry, ProviderJob, ProviderLink
from apps.api.modules.provider_clients import ProviderError

DEFAULT_SECTIONS = {
    "new": "01 New intake",
    "contact_in_progress": "02 Triage and duplicate review",
    "qualification_pending": "04 Qualification review",
    "qualified_ready_for_meeting": "06 Ready for meeting booking",
    "meeting_booked": "07 Meeting booked",
    "meeting_completed": "08 Meeting outcome and hand-off",
    "decision_engagement": "09 Escalation and approval",
    "closed": "11 Closed or hand-off complete",
    "identity_review": "02 Triage and duplicate review",
    "awaiting_info": "03 Waiting for information",
    "assessment": "04 Qualification review",
    "meeting_requested": "06 Ready for meeting booking",
}


async def queue_lifecycle(session, enquiry):
    link = await session.scalar(select(ProviderLink).where(
        ProviderLink.enquiry_id == enquiry.id, ProviderLink.provider == "asana",
        ProviderLink.resource_type == "work_task"))
    if not link or enquiry.archived_at:
        return
    key = f"asana-lifecycle:{enquiry.id}:{enquiry.version}"
    if not await session.scalar(select(ProviderJob.id).where(ProviderJob.job_key == key)):
        session.add(ProviderJob(job_key=key, provider="asana", operation="sync_intake_summary",
                               enquiry_id=enquiry.id, payload={}))
    link.sync_state = "pending"


def section_target(settings, stage, sections):
    try:
        mapping = {**DEFAULT_SECTIONS, **json.loads(settings.asana_stage_section_map)}
        target = mapping[stage]
    except (ValueError, TypeError, KeyError):
        raise ProviderError("Asana stage mapping is invalid or missing", retryable=False)
    matches = [s["gid"] for s in sections if s.get("gid") == target or s.get("name") == target]
    if len(matches) != 1:
        raise ProviderError(f"Asana section for CRM stage {stage} is missing or ambiguous", retryable=False)
    return matches[0]


def due_value(enquiry):
    value = enquiry.next_action_due if enquiry.stage != "closed" else None
    if value and value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z") if value else None


def lifecycle_notes(notes, enquiry, files):
    start, end = "[Counsel Standard intake summary]", "[/Counsel Standard intake summary]"
    next_action = enquiry.next_action or ("None — enquiry closed" if enquiry.stage == "closed" else "Review enquiry")
    lines = [start, f"CRM stage: {enquiry.stage}", enquiry.extracted_summary or "Intake pending",
             f"Next action: {next_action}",
             f"Next action due: {due_value(enquiry) or 'None'}"]
    for label, value in [
        ("Qualification", enquiry.qualification_summary), ("Meeting time", enquiry.meeting_at),
        ("Meeting outcome", enquiry.meeting_outcome), ("Management decision", enquiry.management_decision),
        ("Decision", enquiry.decision_outcome), ("Disposition", enquiry.disposition),
        ("Closure reason", enquiry.closure_reason),
    ]:
        if value:
            lines.append(f"{label}: {value}")
    lines.extend([files, end])
    block = "\n".join(lines)
    # Remove the original generated next action outside the managed block.
    notes = re.sub(r"^Next action:.*\n?", "", notes, count=1, flags=re.M)
    if start in notes and end in notes:
        return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: block, notes, flags=re.S)
    return notes.rstrip() + "\n\n" + block


async def sync_lifecycle(session, settings, enquiry_id, client, project_gid, verify_task, work_marker, assignee_for):
    # Serialize outbound projections and read current state, never an old job payload.
    enquiry = await session.scalar(select(Enquiry).where(Enquiry.id == enquiry_id)
                                   .with_for_update().execution_options(populate_existing=True))
    if not enquiry or enquiry.archived_at:
        raise ProviderError("Enquiry is archived or unavailable", retryable=False)
    link = await session.scalar(select(ProviderLink).where(ProviderLink.enquiry_id == enquiry.id,
        ProviderLink.provider == "asana", ProviderLink.resource_type == "work_task"))
    if not link:
        raise ProviderError("Waiting for the automatic Asana work task")
    creator = await session.get(ProviderJob, (link.snapshot or {}).get("work_request_id"))
    if not creator:
        raise ProviderError("Asana work provenance is missing", retryable=False)
    task = await client.get_task(link.external_id)
    expected_owner = (link.snapshot or {}).get("requested_assignee_gid") or creator.payload["assignee_gid"]
    assignee = assignee_for(settings, enquiry.owner_id)
    # A prior attempt may have updated the owner before a later provider failure.
    if (task.get("assignee") or {}).get("gid") == assignee:
        expected_owner = assignee
    verify_task(task, project_gid, work_marker(creator), expected_owner)
    sections = await client.list_sections(project_gid)
    section = section_target(settings, enquiry.stage, sections)
    from apps.api.db.models import EnquiryDocument
    documents = (await session.scalars(select(EnquiryDocument).where(
        EnquiryDocument.enquiry_id == enquiry.id, EnquiryDocument.state == "synced"))).all()
    files = "\n".join(f"{d.file_name}: {d.sharepoint_web_url}" for d in documents if d.sharepoint_web_url)
    from apps.api.db.models import Conversation
    conversation = await session.scalar(select(Conversation).where(
        Conversation.enquiry_id == enquiry.id, Conversation.archived_at.is_(None)).order_by(Conversation.created_at.desc()))
    if conversation:
        data = conversation.intake_data or {}
        assessment = data.get("refusal_assessment") or {}
        if assessment:
            files = (f"Refusal letter: received\nAssessment message: {assessment.get('delivery_state', 'unknown')}"
                     f"\nAssessment scope: preliminary reading; legal advice not provided\n"
                     f"Meeting preference: {data.get('meeting_preferences') or 'Not provided'}\n" + files)
    notes = lifecycle_notes(task.get("notes") or "", enquiry, files)
    completed = enquiry.stage == "closed"
    await client.composio.execute("ASANA_UPDATE_A_TASK", {"task_gid": link.external_id, "data": {
        "name": task["name"], "notes": notes, "due_at": due_value(enquiry),
        "assignee": assignee, "completed": completed}})
    if due_value(enquiry) is None:
        # The typed update tool omits null fields. A batch action preserves the
        # explicit null needed to clear a previous deadline.
        await client.composio.execute("ASANA_SUBMIT_PARALLEL_REQUESTS", {"data": {"actions": [{
            "method": "put", "relative_path": f"/tasks/{link.external_id}",
            "data": {"due_at": None},
        }]}})
    current_section = next((m.get("section", {}).get("gid") for m in task.get("memberships", [])
                            if m.get("project", {}).get("gid") == project_gid), None)
    if current_section != section:
        await client.composio.execute("ASANA_ADD_TASK_TO_SECTION",
                                     {"section_gid": section, "task_gid": link.external_id})
    actual = await client.get_task(link.external_id)
    verify_task(actual, project_gid, work_marker(creator), assignee)
    actual_section = next((m.get("section", {}).get("gid") for m in actual.get("memberships", [])
                           if m.get("project", {}).get("gid") == project_gid), None)
    def date_seconds(value):
        from datetime import datetime
        return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()) if value else None
    if (actual_section != section or actual.get("completed") != completed or actual.get("notes") != notes
            or date_seconds(actual.get("due_at")) != date_seconds(due_value(enquiry))):
        raise ProviderError("Asana lifecycle readback did not match the CRM")
    from apps.api.modules.crm_service import utcnow
    link.snapshot = {**(link.snapshot or {}), "crm_stage": enquiry.stage, "crm_version": enquiry.version,
                     "section_gid": section, "completed": completed, "due_at": actual.get("due_at"),
                     "requested_due_at": due_value(enquiry), "assignee_gid": assignee,
                     "requested_assignee_gid": assignee, "last_seen_at": utcnow().isoformat()}
    link.sync_state, link.last_error, link.last_synced_at = "synced", None, utcnow()
