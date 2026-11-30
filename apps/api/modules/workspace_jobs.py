"""Durable tenant-scoped job queue, backoff, revocation checks, and email notification handler."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Awaitable, Callable

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.core.config import load_settings
from apps.api.db.models import Organization, utcnow
from apps.api.db.session import AsyncSessionLocal
from apps.api.db.workspace_crm import WorkspaceJob, WorkspaceProviderConnection, WorkspaceResourceGrant
from apps.api.modules.providers.email import send_email
from apps.api.routers.workspace_crm import set_firm_scope

logger = logging.getLogger(__name__)
JobHandler = Callable[[AsyncSession, WorkspaceJob], Awaitable[str | None]]


async def enqueue(
    session: AsyncSession,
    organization_id: str,
    kind: str,
    payload: dict,
    idempotency_key: str,
    *,
    connection_id: str | None = None,
    grant_id: str | None = None,
    max_attempts: int = 5,
    next_attempt_at: datetime | None = None,
) -> WorkspaceJob:
    existing = await session.scalar(select(WorkspaceJob).where(
        WorkspaceJob.organization_id == organization_id,
        WorkspaceJob.idempotency_key == idempotency_key,
    ))
    if existing is not None:
        return existing
    now = utcnow()
    job = WorkspaceJob(
        organization_id=organization_id,
        kind=kind,
        payload=payload,
        idempotency_key=idempotency_key,
        state="pending",
        max_attempts=max_attempts,
        next_attempt_at=next_attempt_at or now,
        connection_id=connection_id,
        grant_id=grant_id,
    )
    session.add(job)
    await session.flush()
    return job


async def handle_email_notify(session: AsyncSession, job: WorkspaceJob) -> str:
    settings = load_settings()
    if not all((settings.email_api_url, settings.email_api_key, settings.email_from)):
        job.last_error = "Email delivery not configured"
        return "blocked"
    payload = job.payload or {}
    to_email = payload.get("to_email")
    if not to_email:
        job.last_error = "Recipient email missing"
        return "blocked"
    await send_email(
        api_url=settings.email_api_url,
        api_key=settings.email_api_key,
        from_email=settings.email_from,
        to_email=to_email,
        subject=str(payload.get("subject") or "Counsel Standard notification"),
        text_body=str(payload.get("text_body") or "You have a new workspace notification."),
    )
    return "succeeded"


def default_handlers() -> dict[str, JobHandler]:
    from apps.api.modules.workspace_document_jobs import handle_document_extract
    from apps.api.modules.workspace_integration_jobs import (
        handle_asana_create_task,
        handle_sharepoint_file_document,
    )
    from apps.api.modules.workspace_whatsapp_jobs import (
        handle_whatsapp_inbound,
        handle_whatsapp_media_fetch,
        handle_whatsapp_send,
        handle_whatsapp_status,
    )

    return {
        "email.notify": handle_email_notify,
        "whatsapp.inbound": handle_whatsapp_inbound,
        "whatsapp.status": handle_whatsapp_status,
        "whatsapp.send": handle_whatsapp_send,
        "whatsapp.media_fetch": handle_whatsapp_media_fetch,
        "asana.create_task": handle_asana_create_task,
        "sharepoint.file_document": handle_sharepoint_file_document,
        "document.extract": handle_document_extract,
    }


async def run_due_jobs(
    session: AsyncSession,
    now: datetime | None = None,
    handlers: dict[str, JobHandler] | None = None,
    *,
    limit: int = 20,
) -> int:
    current = now or utcnow()
    registry = handlers if handlers is not None else default_handlers()
    org_ids = (await session.scalars(select(Organization.id).where(
        Organization.suspended_at.is_(None),
    ).order_by(Organization.id))).all()

    processed = 0
    for org_id in org_ids:
        if processed >= limit:
            break
        await set_firm_scope(session, org_id)
        stmt = select(WorkspaceJob).where(
            WorkspaceJob.organization_id == org_id,
            or_(WorkspaceJob.state == "pending", WorkspaceJob.state == "failed"),
            WorkspaceJob.next_attempt_at <= current,
        ).order_by(WorkspaceJob.next_attempt_at, WorkspaceJob.id).limit(limit - processed)
        if session.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(skip_locked=True)
        jobs = (await session.scalars(stmt)).all()
        for job in jobs:
            processed += 1
            if job.connection_id:
                conn = await session.scalar(select(WorkspaceProviderConnection).where(
                    WorkspaceProviderConnection.organization_id == org_id,
                    WorkspaceProviderConnection.id == job.connection_id,
                ))
                if conn is None or conn.status != "connected":
                    job.state = "blocked"
                    job.last_error = f"Provider connection is {conn.status if conn else 'missing'}."
                    job.updated_at = utcnow()
                    await session.commit()
                    continue
            if job.grant_id:
                grant = await session.scalar(select(WorkspaceResourceGrant).where(
                    WorkspaceResourceGrant.organization_id == org_id,
                    WorkspaceResourceGrant.id == job.grant_id,
                ))
                if grant is None or grant.revoked_at is not None:
                    job.state = "blocked"
                    job.last_error = "Resource grant was revoked or missing."
                    job.updated_at = utcnow()
                    await session.commit()
                    continue

            handler = registry.get(job.kind)
            if handler is None:
                job.state = "dead"
                job.last_error = f"Unsupported job kind: {job.kind}"
                job.updated_at = utcnow()
                await session.commit()
                continue

            job.state = "running"
            job.updated_at = utcnow()
            await session.flush()
            try:
                outcome = await handler(session, job) or "succeeded"
                if outcome not in ("succeeded", "unknown", "blocked"):
                    outcome = "succeeded"
                job.state = outcome
                if outcome == "succeeded":
                    job.last_error = None
            except Exception as exc:
                job.attempts += 1
                job.last_error = str(exc)[:1000]
                if job.attempts >= job.max_attempts:
                    job.state = "dead"
                else:
                    backoff = min(3600, 30 * (2 ** (job.attempts - 1)))
                    job.state = "failed"
                    job.next_attempt_at = current + timedelta(seconds=backoff)
            job.updated_at = utcnow()
            await session.commit()
    return processed


async def workspace_worker() -> None:
    while True:
        try:
            async with AsyncSessionLocal() as session:
                count = await run_due_jobs(session)
            if count == 0:
                await asyncio.sleep(2)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Workspace job worker failed")
            await asyncio.sleep(5)
