"""Contact, enquiry, and matter operations for explicit firm workspaces."""

import hashlib
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlalchemy import func, or_, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from statistics import median
from apps.api.core.workspace_identity import WorkspaceIdentity, workspace_identity
from apps.api.db.models import FirmMembership, User, utcnow
from apps.api.db.session import get_db
from apps.api.db.workspace_crm import (
    WorkspaceAlert, WorkspaceContact, WorkspaceConversation, WorkspaceCrmAudit,
    WorkspaceEnquiry, WorkspaceJob, WorkspaceMatter, WorkspaceOrganisation,
    WorkspaceProviderConnection, WorkspaceService, WorkspaceSubscription,
)
from apps.api.routers.workspaces import ADMIN_ROLE, LAWYER_ROLE, OWNER_ROLE, STAFF_ROLE, firm_access

router = APIRouter(prefix="/api/workspaces/{organization_id}", tags=["workspace CRM"])
Session = Annotated[AsyncSession, Depends(get_db)]
Identity = Annotated[WorkspaceIdentity, Depends(workspace_identity)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Stage = Literal["new", "contacted", "qualified", "closed"]
Priority = Literal["low", "normal", "high", "urgent"]
PreferredChannel = Literal["whatsapp", "email", "phone"]
ASSIGNABLE_ROLES = (OWNER_ROLE, ADMIN_ROLE, LAWYER_ROLE, STAFF_ROLE)
ALLOWED_STAGE_TRANSITIONS = {
    "new": {"contacted", "closed"},
    "contacted": {"qualified", "closed"},
    "qualified": {"closed"},
}


def normalize_email(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = value.strip().lower()
    return cleaned or None


def normalize_phone(value: str | None) -> str | None:
    if not value:
        return None
    stripped = value.strip()
    digits = "".join(ch for ch in stripped if ch.isdigit())
    if not digits:
        return None
    return ("+" if stripped.startswith("+") else "") + digits


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class ContactInput(BaseModel):
    full_name: ShortText
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)] | None = None
    phone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)] | None = None
    organisation_id: Annotated[str, StringConstraints(min_length=36, max_length=36)] | None = None
    preferred_channel: PreferredChannel | None = None
    consent_whatsapp: bool = False
    consent_email: bool = False
    opted_out: bool = False


class ContactResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    version: int
    full_name: str
    email: str | None
    phone: str | None
    organisation_id: str | None = None
    preferred_channel: str | None = None
    consent_whatsapp: bool = False
    consent_email: bool = False
    consent_updated_at: datetime | None = None
    opted_out_at: datetime | None = None
    normalized_email: str | None = None
    normalized_phone: str | None = None
    merged_into_id: str | None = None

    @field_validator("consent_updated_at", "opted_out_at")
    @classmethod
    def _normalize_contact_dt(cls, value):
        return _utc(value)


class ContactUpdate(BaseModel):
    full_name: ShortText
    email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)] | None = None
    phone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=50)] | None = None
    organisation_id: Annotated[str, StringConstraints(min_length=36, max_length=36)] | None = None
    preferred_channel: PreferredChannel | None = None
    consent_whatsapp: bool | None = None
    consent_email: bool | None = None
    opted_out: bool | None = None
    version: int = Field(ge=1)


class EnquiryInput(BaseModel):
    contact_id: Annotated[str, StringConstraints(min_length=1, max_length=36)]
    original_request: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]
    next_action: ShortText | None = None
    service_id: Annotated[str, StringConstraints(min_length=36, max_length=36)] | None = None
    priority: Priority = "normal"
    blocker: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    awaiting_client: bool = False


class EnquiryResult(EnquiryInput):
    model_config = ConfigDict(from_attributes=True)

    id: str
    stage: Stage
    version: int
    source_channel: str
    website_submission_id: str | None
    website_source_url: str | None
    website_consent_text: str | None
    created_at: datetime
    assigned_user_id: str | None
    due_at: datetime | None
    first_response_at: datetime | None = None

    @field_validator("created_at", "due_at", "first_response_at")
    @classmethod
    def normalize_created_at(cls, value):
        return _utc(value)


class EnquiryUpdate(BaseModel):
    stage: Stage
    next_action: ShortText | None = None
    version: int = Field(ge=1)
    assigned_user_id: Annotated[str, StringConstraints(min_length=1, max_length=64)] | None = None
    due_at: AwareDatetime | None = None
    service_id: Annotated[str, StringConstraints(min_length=36, max_length=36)] | None = None
    priority: Priority | None = None
    blocker: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    awaiting_client: bool | None = None


async def scope(session, identity, organization_id, permission, *, write=False):
    _, permissions = await firm_access(session, identity, organization_id, for_update=write)
    if permission not in permissions:
        raise HTTPException(403, "You do not have permission for this action.")
    await set_firm_scope(session, organization_id)
    if write:
        sub_status = await session.scalar(select(WorkspaceSubscription.status).where(
            WorkspaceSubscription.organization_id == organization_id,
        ))
        if sub_status == "suspended":
            raise HTTPException(403, "This firm subscription is suspended. Workspace is read-only.")
    return permissions


async def set_firm_scope(session, organization_id):
    if session.bind.dialect.name == "postgresql":
        await session.execute(
            text("SELECT set_config('counsel.organization_id', :firm, true)"),
            {"firm": organization_id},
        )


def audit(session, organization_id, identity, record_id, action, changes):
    session.add(WorkspaceCrmAudit(
        organization_id=organization_id, actor_id=identity.user_id,
        entity_id=record_id, action=action, changes=changes,
    ))


@router.get("/contacts", response_model=list[ContactResult])
async def contacts(
    organization_id: str, session: Session, identity: Identity,
    query: str = Query("", max_length=255), offset: int = Query(0, ge=0),
    include_merged: bool = Query(False),
):
    await scope(session, identity, organization_id, "firm:contacts:read")
    statement = select(WorkspaceContact).where(WorkspaceContact.organization_id == organization_id)
    if not include_merged:
        statement = statement.where(WorkspaceContact.merged_into_id.is_(None))
    if query.strip():
        value = query.strip()
        statement = statement.where(or_(
            WorkspaceContact.full_name.icontains(value, autoescape=True),
            WorkspaceContact.email.icontains(value, autoescape=True),
            WorkspaceContact.phone.contains(value, autoescape=True),
        ))
    return (await session.scalars(statement.order_by(
        WorkspaceContact.full_name, WorkspaceContact.id).offset(offset).limit(50))).all()


@router.post("/contacts", response_model=ContactResult, status_code=201)
async def create_contact(organization_id: str, data: ContactInput, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:contacts:write", write=True)
    if data.organisation_id:
        org_exists = await session.scalar(select(WorkspaceOrganisation.id).where(
            WorkspaceOrganisation.organization_id == organization_id,
            WorkspaceOrganisation.id == data.organisation_id,
        ))
        if org_exists is None:
            raise HTTPException(422, "Choose an organisation belonging to this firm.")
    now = utcnow()
    fields = data.model_dump(exclude={"opted_out"})
    contact = WorkspaceContact(
        organization_id=organization_id,
        normalized_email=normalize_email(data.email),
        normalized_phone=normalize_phone(data.phone),
        consent_updated_at=now if (data.consent_whatsapp or data.consent_email or data.preferred_channel) else None,
        opted_out_at=now if data.opted_out else None,
        **fields,
    )
    session.add(contact)
    await session.flush()
    audit(session, organization_id, identity, contact.id, "contact.created", {})
    await session.commit()
    return contact


@router.patch("/contacts/{contact_id}", response_model=ContactResult)
async def update_contact(organization_id: str, contact_id: str, data: ContactUpdate, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:contacts:write", write=True)
    predicate = (WorkspaceContact.organization_id == organization_id, WorkspaceContact.id == contact_id)
    before = await session.scalar(select(WorkspaceContact).where(*predicate))
    if before is None:
        raise HTTPException(404, "Contact not found.")
    if before.merged_into_id is not None:
        raise HTTPException(409, "This contact was merged into another record.")
    if before.version != data.version:
        raise HTTPException(409, "This contact changed. Reload before saving.")
    values = data.model_dump(exclude={"version"}, exclude_unset=True)
    if "organisation_id" in values and values["organisation_id"] is not None:
        org_exists = await session.scalar(select(WorkspaceOrganisation.id).where(
            WorkspaceOrganisation.organization_id == organization_id,
            WorkspaceOrganisation.id == values["organisation_id"],
        ))
        if org_exists is None:
            raise HTTPException(422, "Choose an organisation belonging to this firm.")
    if "email" in values:
        values["normalized_email"] = normalize_email(values["email"])
    if "phone" in values:
        values["normalized_phone"] = normalize_phone(values["phone"])
    now = utcnow()
    if "consent_whatsapp" in values or "consent_email" in values:
        values["consent_updated_at"] = now
    if "opted_out" in values:
        opted_out = values.pop("opted_out")
        values["opted_out_at"] = now if opted_out else None

    changed = [field for field, value in values.items() if getattr(before, field) != value]
    if not changed:
        return before
    result = await session.execute(update(WorkspaceContact).where(
        *predicate, WorkspaceContact.version == data.version, WorkspaceContact.merged_into_id.is_(None),
    ).values(**values, version=data.version + 1).returning(WorkspaceContact),
        execution_options={"populate_existing": True},
    )
    contact = result.scalar_one_or_none()
    if contact is None:
        raise HTTPException(409, "This contact changed. Reload before saving.")
    audit(session, organization_id, identity, contact.id, "contact.updated", {
        "fields": changed, "version": contact.version,
    })
    await session.commit()
    return contact


@router.get("/enquiries", response_model=list[EnquiryResult])
async def enquiries(
    organization_id: str, session: Session, identity: Identity, offset: int = Query(0, ge=0),
    queue: Literal["all", "mine", "unassigned", "unattended", "overdue", "awaiting_client"] = "all",
):
    await scope(session, identity, organization_id, "firm:enquiries:read")
    statement = select(WorkspaceEnquiry).where(WorkspaceEnquiry.organization_id == organization_id)
    if queue != "all":
        criteria = {
            "mine": WorkspaceEnquiry.assigned_user_id == identity.user_id,
            "unassigned": WorkspaceEnquiry.assigned_user_id.is_(None),
            "unattended": WorkspaceEnquiry.assigned_user_id.is_(None),
            "overdue": WorkspaceEnquiry.due_at < datetime.now(timezone.utc),
            "awaiting_client": WorkspaceEnquiry.awaiting_client.is_(True),
        }
        statement = statement.where(WorkspaceEnquiry.stage != "closed", criteria[queue])
    return (await session.scalars(statement.order_by(
        WorkspaceEnquiry.created_at.desc(), WorkspaceEnquiry.id,
    ).offset(offset).limit(50))).all()


@router.post("/enquiries", response_model=EnquiryResult, status_code=201)
async def create_enquiry(
    organization_id: str, data: EnquiryInput, session: Session, identity: Identity,
    request_key: Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)],
):
    await scope(session, identity, organization_id, "firm:enquiries:write", write=True)
    digest = hashlib.sha256(data.model_dump_json().encode()).hexdigest()
    existing = await session.scalar(select(WorkspaceEnquiry).where(
        WorkspaceEnquiry.organization_id == organization_id, WorkspaceEnquiry.request_key == request_key,
    ))
    if existing:
        if existing.request_hash != digest:
            raise HTTPException(409, "This request key was already used for a different enquiry.")
        return existing

    contact_id = await session.scalar(select(WorkspaceContact.id).where(
        WorkspaceContact.organization_id == organization_id, WorkspaceContact.id == data.contact_id,
        WorkspaceContact.merged_into_id.is_(None),
    ))
    if contact_id is None:
        raise HTTPException(404, "Contact not found.")
    if data.service_id:
        svc = await session.scalar(select(WorkspaceService.id).where(
            WorkspaceService.organization_id == organization_id, WorkspaceService.id == data.service_id,
        ))
        if svc is None:
            raise HTTPException(422, "Choose a service belonging to this firm.")
    enquiry = WorkspaceEnquiry(
        organization_id=organization_id, request_key=request_key, request_hash=digest, **data.model_dump(),
    )
    session.add(enquiry)
    await session.flush()
    audit(session, organization_id, identity, enquiry.id, "enquiry.created", {"contact_id": contact_id})
    await session.commit()
    return enquiry


@router.get("/enquiries/{enquiry_id}", response_model=EnquiryResult)
async def read_enquiry(organization_id: str, enquiry_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:enquiries:read")
    enquiry = await session.scalar(select(WorkspaceEnquiry).where(
        WorkspaceEnquiry.organization_id == organization_id, WorkspaceEnquiry.id == enquiry_id,
    ))
    if enquiry is None:
        raise HTTPException(404, "Enquiry not found.")
    return enquiry


@router.patch("/enquiries/{enquiry_id}", response_model=EnquiryResult)
async def update_enquiry(
    organization_id: str, enquiry_id: str, data: EnquiryUpdate, session: Session, identity: Identity,
):
    permissions = await scope(session, identity, organization_id, "firm:enquiries:write", write=True)
    predicate = (WorkspaceEnquiry.organization_id == organization_id, WorkspaceEnquiry.id == enquiry_id)
    before = await session.scalar(select(WorkspaceEnquiry).where(*predicate))
    if before is None:
        raise HTTPException(404, "Enquiry not found.")
    if data.stage != before.stage:
        if before.stage == "closed" and data.stage == "new":
            if "firm:settings:write" not in permissions:
                raise HTTPException(403, "Only firm managers can reopen a closed enquiry.")
        elif data.stage not in ALLOWED_STAGE_TRANSITIONS.get(before.stage, set()):
            raise HTTPException(422, f"Cannot move enquiry from {before.stage} to {data.stage}.")

    changes = data.model_dump(exclude={"version"}, exclude_unset=True)
    if data.assigned_user_id and not await active_assignee(session, organization_id, data.assigned_user_id):
        raise HTTPException(422, "Choose an active firm member who can manage enquiries.")
    if "service_id" in changes and changes["service_id"] is not None:
        svc = await session.scalar(select(WorkspaceService.id).where(
            WorkspaceService.organization_id == organization_id, WorkspaceService.id == changes["service_id"],
        ))
        if svc is None:
            raise HTTPException(422, "Choose a service belonging to this firm.")
    if data.due_at:
        changes["due_at"] = data.due_at.astimezone(timezone.utc)
    if before.stage == "new" and data.stage != "new" and before.first_response_at is None:
        changes["first_response_at"] = utcnow()

    previous_assignee = before.assigned_user_id
    tracked = set(changes) - {"first_response_at"}
    old = EnquiryResult.model_validate(before).model_dump(mode="json", include=tracked | {"version"})
    result = await session.execute(update(WorkspaceEnquiry).where(
        *predicate, WorkspaceEnquiry.version == data.version,
    ).values(**changes, version=data.version + 1).returning(WorkspaceEnquiry),
        execution_options={"populate_existing": True},
    )
    enquiry = result.scalar_one_or_none()
    if enquiry is None:
        raise HTTPException(409, "This enquiry changed. Reload before saving.")
    if enquiry.assigned_user_id and enquiry.assigned_user_id != previous_assignee:
        session.add(WorkspaceAlert(organization_id=organization_id, enquiry_id=enquiry.id,
                                   recipient_id=enquiry.assigned_user_id, kind="enquiry_assigned"))
    audit(session, organization_id, identity, enquiry.id, "enquiry.updated", {
        "before": old,
        "after": EnquiryResult.model_validate(enquiry).model_dump(mode="json", include=tracked | {"version"}),
    })
    await session.commit()
    return enquiry


class MatterInput(BaseModel):
    responsible_user_id: Annotated[str, StringConstraints(min_length=1, max_length=64)]
    reference: ShortText
    evidence_reference: ShortText | None = None
    handoff_note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] | None = None
    enquiry_version: int = Field(ge=1)


class MatterResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    enquiry_id: str
    responsible_user_id: str
    reference: str
    evidence_reference: str | None
    handoff_note: str | None = None
    status: Literal["pending_review", "open", "closed"]


async def active_assignee(session, organization_id, user_id):
    return await session.scalar(select(User.id).join(FirmMembership, FirmMembership.user_id == User.id).where(
        FirmMembership.organization_id == organization_id, User.id == user_id, User.is_active.is_(True),
        FirmMembership.role_id.in_(ASSIGNABLE_ROLES),
    ))


@router.get("/matter-assignees", response_model=list[dict[str, str]])
async def matter_assignees(organization_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:enquiries:write")
    members = await session.execute(select(User.id, User.name).join(
        FirmMembership, FirmMembership.user_id == User.id,
    ).where(
        FirmMembership.organization_id == organization_id, User.is_active.is_(True),
        FirmMembership.role_id.in_(ASSIGNABLE_ROLES),
    ).order_by(User.name, User.id))
    return [{"id": row.id, "name": row.name} for row in members]


@router.get("/matters", response_model=list[MatterResult])
async def matters(organization_id: str, session: Session, identity: Identity, offset: int = Query(0, ge=0)):
    permissions = await scope(session, identity, organization_id, "firm:enquiries:read")
    statement = select(WorkspaceMatter).where(WorkspaceMatter.organization_id == organization_id)
    if "firm:settings:write" not in permissions and "firm:matters:write" in permissions:
        statement = statement.where(WorkspaceMatter.responsible_user_id == identity.user_id)
    return (await session.scalars(statement.order_by(WorkspaceMatter.created_at.desc(), WorkspaceMatter.id).offset(offset).limit(50))).all()


@router.post("/enquiries/{enquiry_id}/matter", response_model=MatterResult, status_code=201)
async def convert_enquiry(
    organization_id: str, enquiry_id: str, data: MatterInput, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:enquiries:write", write=True)
    enquiry = await session.scalar(select(WorkspaceEnquiry).where(
        WorkspaceEnquiry.organization_id == organization_id, WorkspaceEnquiry.id == enquiry_id,
    ))
    if enquiry is None:
        raise HTTPException(404, "Enquiry not found.")
    fields = data.model_dump(exclude={"enquiry_version"})
    existing = await session.scalar(select(WorkspaceMatter).where(
        WorkspaceMatter.organization_id == organization_id, WorkspaceMatter.enquiry_id == enquiry_id,
    ))
    if existing is not None:
        if any(getattr(existing, field) != value for field, value in fields.items()):
            raise HTTPException(409, "This enquiry already has a matter.")
        return existing
    if enquiry.version != data.enquiry_version or enquiry.stage != "qualified":
        raise HTTPException(409, "Refresh and qualify the enquiry before converting it.")
    if not await active_assignee(session, organization_id, data.responsible_user_id):
        raise HTTPException(422, "Choose an active firm member who can manage enquiries.")
    if await session.scalar(select(WorkspaceMatter.id).where(
        WorkspaceMatter.organization_id == organization_id, WorkspaceMatter.reference == data.reference,
    )):
        raise HTTPException(409, "This firm already uses that matter reference.")
    matter = WorkspaceMatter(organization_id=organization_id, enquiry_id=enquiry_id, **fields)
    session.add(matter)
    await session.flush()
    audit(session, organization_id, identity, matter.id, "matter.created", {"enquiry_id": enquiry_id})
    await session.commit()
    return matter


class MatterStatusUpdate(BaseModel):
    status: Literal["open", "closed"]


@router.patch("/matters/{matter_id}", response_model=MatterResult)
async def change_matter_status(
    organization_id: str, matter_id: str, data: MatterStatusUpdate, session: Session, identity: Identity,
):
    permissions = await scope(session, identity, organization_id, "firm:enquiries:write", write=True)
    matter = await session.scalar(select(WorkspaceMatter).where(
        WorkspaceMatter.organization_id == organization_id, WorkspaceMatter.id == matter_id,
    ))
    if matter is None or ("firm:settings:write" not in permissions and "firm:matters:write" in permissions
                          and matter.responsible_user_id != identity.user_id):
        raise HTTPException(404, "Matter not found.")
    if matter.status == data.status:
        return matter
    expected = {"open": "pending_review", "closed": "open"}[data.status]
    if matter.status != expected:
        raise HTTPException(409, "This matter status transition is unavailable.")
    matter.status = data.status
    audit(session, organization_id, identity, matter.id, "matter.status_updated", {"from": expected, "to": data.status})
    await session.commit()
    return matter


@router.get("/overview")
async def firm_overview(organization_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:enquiries:read")
    enquiries_rows = await session.execute(select(
        WorkspaceEnquiry.stage, WorkspaceEnquiry.source_channel, func.count(),
    ).where(WorkspaceEnquiry.organization_id == organization_id).group_by(
        WorkspaceEnquiry.stage, WorkspaceEnquiry.source_channel,
    ))
    stages = {stage: 0 for stage in ("new", "contacted", "qualified", "closed")}
    new_website_enquiries = 0
    for stage, source, count in enquiries_rows:
        stages[stage] += count
        if stage == "new" and source == "website":
            new_website_enquiries += count
    matter_counts = await session.execute(select(
        WorkspaceMatter.status, func.count(),
    ).where(WorkspaceMatter.organization_id == organization_id).group_by(WorkspaceMatter.status))
    now = datetime.now(timezone.utc)
    queue = (await session.execute(select(
        func.count().filter(WorkspaceEnquiry.assigned_user_id.is_(None)),
        func.count().filter(WorkspaceEnquiry.due_at < now),
    ).where(
        WorkspaceEnquiry.organization_id == organization_id, WorkspaceEnquiry.stage != "closed",
    ))).one()

    responded = (await session.execute(select(
        WorkspaceEnquiry.created_at, WorkspaceEnquiry.first_response_at,
    ).where(
        WorkspaceEnquiry.organization_id == organization_id,
        WorkspaceEnquiry.first_response_at.is_not(None),
    ))).all()
    deltas = [
        max(0.0, (_utc(first_resp) - _utc(created)).total_seconds())
        for created, first_resp in responded
        if created is not None and first_resp is not None
    ]
    unanswered_conversations = await session.scalar(select(func.count()).select_from(WorkspaceConversation).where(
        WorkspaceConversation.organization_id == organization_id,
        WorkspaceConversation.unread_count > 0,
    )) or 0
    conn_rows = (await session.execute(select(
        WorkspaceProviderConnection.provider, WorkspaceProviderConnection.status,
    ).where(WorkspaceProviderConnection.organization_id == organization_id))).all()
    job_rows = (await session.execute(select(
        WorkspaceJob.state, func.count(),
    ).where(
        WorkspaceJob.organization_id == organization_id,
        WorkspaceJob.state.in_(("pending", "failed", "dead", "blocked", "unknown")),
    ).group_by(WorkspaceJob.state))).all()

    return {
        "unassigned_enquiries": queue[0],
        "overdue_enquiries": queue[1],
        "enquiries_by_stage": stages,
        "new_website_enquiries": new_website_enquiries,
        "matters_by_status": dict(matter_counts.all()),
        "median_first_response_seconds": round(median(deltas), 1) if deltas else None,
        "unanswered_conversations": unanswered_conversations,
        "provider_health": dict(conn_rows),
        "job_backlog": dict(job_rows),
        "generated_at": now,
    }
