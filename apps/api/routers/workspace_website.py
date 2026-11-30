"""Token-authenticated website intake for fictional firm workspaces."""

import hashlib
import os
import secrets
from datetime import datetime, timezone
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Body, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StringConstraints, ValidationError
from sqlalchemy import func, select

from apps.api.db.models import FirmMembership, Organization
from apps.api.db.workspace_crm import WorkspaceAlert, WorkspaceContact, WorkspaceEnquiry, WorkspaceWebsiteIntake
from apps.api.modules.workspace_jobs import enqueue
from apps.api.routers.workspace_crm import Identity, Session, ShortText, active_assignee, normalize_email, scope, set_firm_scope

router = APIRouter(prefix="/api/workspaces/{organization_id}/website-intake", tags=["website intake"])
ConsentText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class IntakeConfig(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    consent_text: ConsentText
    enabled: bool
    version: int = Field(ge=1)
    assigned_user_id: str | None


class RotateIntake(BaseModel):
    consent_text: ConsentText
    expected_version: int = Field(ge=0)
    assigned_user_id: str | None = Field(default=None, min_length=1, max_length=64)


class Submission(BaseModel):
    submission_id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{8,100}$")]
    full_name: ShortText
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")]
    original_request: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]
    source_url: HttpUrl
    consent_version: int = Field(ge=1)
    consent: Literal[True]
    website: Literal[""] = ""


@router.get("", response_model=IntakeConfig | None)
async def intake_settings(organization_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write")
    return await session.get(WorkspaceWebsiteIntake, organization_id)


@router.post("/rotate")
async def rotate(organization_id: str, data: RotateIntake, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write", write=True)
    config = await session.get(WorkspaceWebsiteIntake, organization_id)
    if data.expected_version != (config.version if config else 0):
        raise HTTPException(409, "Reload the intake settings before rotating the token.")
    if data.assigned_user_id and not await active_assignee(session, organization_id, data.assigned_user_id):
        raise HTTPException(422, "Choose an active firm member who can manage enquiries.")
    token = secrets.token_urlsafe(32)
    if config is None:
        config = WorkspaceWebsiteIntake(organization_id=organization_id)
        session.add(config)
    config.token_digest = hashlib.sha256(token.encode()).hexdigest()
    config.version = data.expected_version + 1
    config.consent_text = data.consent_text
    config.enabled = True
    config.assigned_user_id = data.assigned_user_id
    await session.commit()
    return {**IntakeConfig.model_validate(config).model_dump(), "token": token}


@router.patch("/disable", response_model=IntakeConfig)
async def disable(organization_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write", write=True)
    config = await session.get(WorkspaceWebsiteIntake, organization_id)
    if config is None:
        raise HTTPException(404, "Website intake is not configured.")
    config.enabled = False
    await session.commit()
    return config


async def _record_intake_failure(session: Session, organization_id: str, submission_id: str | None, reason: str) -> None:
    safe_id = "".join(ch for ch in (submission_id or "unknown") if ch.isalnum() or ch in ("_", "-"))[:100] or "unknown"
    session.add(WorkspaceAlert(
        organization_id=organization_id,
        enquiry_id=None,
        recipient_id=None,
        kind="intake_failed",
        detail=f"Submission {safe_id}: {reason}"[:500],
    ))
    await session.commit()


@router.post("/submissions", status_code=202)
async def submit(
    organization_id: str,
    session: Session,
    token: Annotated[str, Header(alias="X-Intake-Token", pattern=r"^[A-Za-z0-9_-]{43}$")],
    raw_body: dict[str, Any] = Body(...),
):
    if os.environ.get("FIRM_WORKSPACES_ENABLED") != "true":
        raise HTTPException(404, "Website intake is unavailable.")
    digest = hashlib.sha256(token.encode()).hexdigest()
    await set_firm_scope(session, organization_id)
    config = await session.get(WorkspaceWebsiteIntake, organization_id)
    if config is None or not config.enabled or not secrets.compare_digest(config.token_digest, digest):
        raise HTTPException(404, "Website intake is unavailable.")
    firm = await session.scalar(select(Organization.id).where(
        Organization.id == organization_id, Organization.suspended_at.is_(None),
    ).with_for_update())
    config = await session.get(WorkspaceWebsiteIntake, organization_id, populate_existing=True)
    if firm is None or config is None or not config.enabled or not secrets.compare_digest(config.token_digest, digest):
        raise HTTPException(404, "Website intake is unavailable.")

    raw_submission_id = raw_body.get("submission_id") if isinstance(raw_body.get("submission_id"), str) else None
    try:
        data = Submission.model_validate(raw_body)
    except ValidationError as exc:
        if not raw_body.get("website"):
            await _record_intake_failure(session, organization_id, raw_submission_id, "invalid submission payload")
        raise HTTPException(422, exc.errors()) from None

    # Query strings and userinfo can contain credentials and tracking identifiers.
    source_url = str(data.source_url.build(scheme=data.source_url.scheme, host=data.source_url.host,
                                          port=data.source_url.port, path=(data.source_url.path or "/").lstrip("/")))
    fingerprint = hashlib.sha256(data.model_dump_json(exclude={"source_url", "website"}).encode() + source_url.encode()).hexdigest()
    existing = await session.scalar(select(WorkspaceEnquiry).where(
        WorkspaceEnquiry.organization_id == organization_id, WorkspaceEnquiry.website_submission_id == data.submission_id,
    ))
    if existing is not None:
        if existing.request_hash != fingerprint:
            raise HTTPException(409, "This submission identifier already belongs to another submission.")
        return {"submission_id": data.submission_id}

    if data.consent_version != config.version:
        await _record_intake_failure(session, organization_id, data.submission_id, "stale consent version")
        raise HTTPException(409, "Refresh the form consent before submitting.")
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    total = await session.scalar(select(func.count()).select_from(WorkspaceEnquiry).where(
        WorkspaceEnquiry.organization_id == organization_id, WorkspaceEnquiry.source_channel == "website",
        WorkspaceEnquiry.created_at >= today,
    ))
    if total >= 100:
        await _record_intake_failure(session, organization_id, data.submission_id, "daily submission cap reached")
        raise HTTPException(429, "The daily submission limit has been reached.")
    contact = WorkspaceContact(
        organization_id=organization_id, full_name=data.full_name, email=data.email,
        normalized_email=normalize_email(data.email),
    )
    session.add(contact)
    await session.flush()
    assignee = config.assigned_user_id
    if assignee and not await active_assignee(session, organization_id, assignee):
        assignee = None
    enquiry = WorkspaceEnquiry(
        organization_id=organization_id, contact_id=contact.id,
        original_request=data.original_request, source_channel="website",
        request_key="website:" + secrets.token_hex(24), request_hash=fingerprint,
        website_submission_id=data.submission_id, website_source_url=source_url,
        website_consent_text=config.consent_text, next_action="Review website submission", assigned_user_id=assignee,
    )
    session.add(enquiry)
    await session.flush()
    session.add(WorkspaceAlert(organization_id=organization_id, enquiry_id=enquiry.id,
                               recipient_id=assignee, kind="website_received"))

    opted_in_members = (await session.scalars(select(FirmMembership).where(
        FirmMembership.organization_id == organization_id,
        FirmMembership.email_notifications.is_(True),
        FirmMembership.notification_email.is_not(None),
    ))).all()
    for member in opted_in_members:
        if assignee and member.user_id != assignee:
            continue
        await enqueue(
            session,
            organization_id,
            "email.notify",
            {
                "to_email": member.notification_email,
                "subject": "New website enquiry received",
                "text_body": f"A new website enquiry ({enquiry.id}) is ready for review in your firm workspace.",
            },
            idempotency_key=f"email:website:{enquiry.id}:{member.user_id}",
        )

    await session.commit()
    return {"submission_id": data.submission_id}
