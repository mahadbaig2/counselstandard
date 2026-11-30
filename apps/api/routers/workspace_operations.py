"""Workspace durable job inspection, replay, and member notification preferences."""

from datetime import timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select

from apps.api.db.models import FirmMembership, utcnow
from apps.api.db.workspace_crm import WorkspaceJob
from apps.api.routers.workspace_crm import Identity, Session, audit, scope
from apps.api.routers.workspaces import firm_access

router = APIRouter(prefix="/api/workspaces/{organization_id}", tags=["workspace operations"])
JobState = Literal["pending", "running", "succeeded", "failed", "dead", "unknown", "blocked"]


def _utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _serialize_job(job: WorkspaceJob) -> dict:
    return {
        "id": job.id,
        "kind": job.kind,
        "state": job.state,
        "attempts": job.attempts,
        "max_attempts": job.max_attempts,
        "next_attempt_at": _utc(job.next_attempt_at),
        "last_error": job.last_error,
        "connection_id": job.connection_id,
        "grant_id": job.grant_id,
        "created_at": _utc(job.created_at),
        "updated_at": _utc(job.updated_at),
    }


@router.get("/jobs")
async def list_jobs(
    organization_id: str, session: Session, identity: Identity,
    state: JobState | None = Query(None), offset: int = Query(0, ge=0),
):
    await scope(session, identity, organization_id, "firm:settings:write")
    stmt = select(WorkspaceJob).where(WorkspaceJob.organization_id == organization_id)
    if state is not None:
        stmt = stmt.where(WorkspaceJob.state == state)
    rows = (await session.scalars(stmt.order_by(WorkspaceJob.created_at.desc(), WorkspaceJob.id).offset(offset).limit(50))).all()
    return [_serialize_job(row) for row in rows]


@router.post("/jobs/{job_id}/replay")
async def replay_job(organization_id: str, job_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write", write=True)
    job = await session.scalar(select(WorkspaceJob).where(
        WorkspaceJob.organization_id == organization_id, WorkspaceJob.id == job_id,
    ))
    if job is None:
        raise HTTPException(404, "Job not found.")
    if job.state not in ("failed", "dead", "blocked"):
        raise HTTPException(409, "Only failed, dead, or blocked jobs can be replayed.")
    now = utcnow()
    job.state = "pending"
    job.attempts = 0
    job.next_attempt_at = now
    job.last_error = None
    job.updated_at = now
    audit(session, organization_id, identity, job.id, "job.replayed", {"kind": job.kind})
    await session.commit()
    return _serialize_job(job)


class NotificationPreferenceInput(BaseModel):
    email_notifications: bool


@router.get("/notifications/preferences")
async def get_notification_preferences(organization_id: str, session: Session, identity: Identity):
    await firm_access(session, identity, organization_id)
    membership = await session.get(FirmMembership, (identity.user_id, organization_id))
    return {
        "email_notifications": bool(membership and membership.email_notifications),
        "notification_email": membership.notification_email if membership else None,
    }


@router.patch("/notifications/preferences")
async def set_notification_preferences(
    organization_id: str, data: NotificationPreferenceInput, session: Session, identity: Identity,
):
    await firm_access(session, identity, organization_id, for_update=True)
    membership = await session.get(FirmMembership, (identity.user_id, organization_id))
    if membership is None:
        raise HTTPException(404, "Membership not found.")
    if data.email_notifications and not (membership.notification_email or identity.email):
        raise HTTPException(422, "A verified email address is required for email notifications.")
    membership.email_notifications = data.email_notifications
    if identity.email and not membership.notification_email:
        membership.notification_email = identity.email
    await session.commit()
    return {
        "email_notifications": membership.email_notifications,
        "notification_email": membership.notification_email,
    }
