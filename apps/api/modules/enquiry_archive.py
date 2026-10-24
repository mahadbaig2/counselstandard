"""Reversible test-record archival; never delete messages or provider evidence."""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select

from apps.api.db.models import AgentApproval, Conversation, Enquiry, ProviderJob
from apps.api.modules.crm_service import record_audit_event


async def archive_test_enquiries(session, enquiry_ids, *, actor_id, actor_name):
    """Archive an explicit reviewed set atomically. Caller owns the transaction."""
    rows = (await session.scalars(select(Enquiry).where(
        Enquiry.id.in_(enquiry_ids)).with_for_update())).all()
    if len(rows) != len(set(enquiry_ids)) or any(not row.is_test for row in rows):
        raise ValueError("Only existing, explicitly selected test enquiries may be archived")
    jobs = (await session.scalars(select(ProviderJob).where(
        ProviderJob.enquiry_id.in_(enquiry_ids)).with_for_update())).all()
    if any(job.state == "processing" for job in jobs):
        raise ValueError("Wait for in-flight work to finish before archiving")
    timestamp = datetime.now(timezone.utc)
    conversations = (await session.scalars(select(Conversation).where(
        Conversation.enquiry_id.in_(enquiry_ids)).with_for_update())).all()
    for row in rows:
        if row.archived_at:
            continue
        row.archived_at = timestamp
        row.version += 1
        await record_audit_event(session, actor_id, actor_name, "maintenance",
            "archive_test_enquiry", "enquiry", row.id, {"archived_at": None},
            {"archived_at": timestamp.isoformat(), "stage_preserved": row.stage}, str(uuid4()))
    for conversation in conversations:
        conversation.archived_at = timestamp
        conversation.status = "archived"
    for job in jobs:
        if job.state in {"pending", "retry", "review", "failed", "blocked"}:
            job.state = "cancelled"
            job.completed_at = timestamp
            job.last_error = "Stopped because the test enquiry was archived"
    approvals = (await session.scalars(select(AgentApproval).where(
        AgentApproval.conversation_id.in_([row.id for row in conversations]),
        AgentApproval.state == "pending"))).all()
    for approval in approvals:
        approval.state = "rejected"
        approval.decided_by = actor_id
        approval.decided_at = timestamp
        approval.decision_note = "Test enquiry archived; no message sent"
    await session.flush()
    return len(rows)


async def restore_test_enquiry(session, enquiry_id, *, actor_id, actor_name):
    """Restore visibility without resending cancelled work or reopening old chats."""
    row = await session.scalar(select(Enquiry).where(
        Enquiry.id == enquiry_id).with_for_update())
    if not row or not row.is_test:
        raise ValueError("Only test enquiries can be restored with this maintenance action")
    if not row.archived_at:
        return
    before = row.archived_at.isoformat()
    row.archived_at = None
    row.version += 1
    await record_audit_event(session, actor_id, actor_name, "maintenance",
        "restore_test_enquiry", "enquiry", row.id, {"archived_at": before},
        {"archived_at": None, "automation_resumed": False}, str(uuid4()))
    await session.flush()
