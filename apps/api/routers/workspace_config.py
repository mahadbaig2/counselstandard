"""Firm-scoped settings, service catalogue, and versioned templates."""

from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import exists, select, update

from apps.api.db.models import FirmMembership, FirmSettingsAudit, Organization, utcnow
from apps.api.db.workspace_crm import WorkspaceService, WorkspaceTemplate
from apps.api.routers.firm_settings import FirmSettings, FirmSettingsInput, serialize_settings
from apps.api.routers.workspace_crm import Identity, Session, ShortText, active_assignee, audit, scope
from apps.api.routers.workspaces import active_firm

router = APIRouter(prefix="/api/workspaces/{organization_id}", tags=["firm configuration"])
Channel = Literal["whatsapp", "email", "internal"]
ServiceCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")]


class ServiceInput(BaseModel):
    code: ServiceCode
    name: ShortText
    active: bool = True


class ServiceUpdate(BaseModel):
    name: ShortText
    active: bool
    version: int = Field(ge=1)


class ServiceResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    code: str
    name: str
    active: bool
    version: int


class TemplateInput(BaseModel):
    name: ShortText
    channel: Channel
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]
    meta_template_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)] | None = None
    language: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=20)] = "en"
    supersedes_id: Annotated[str, StringConstraints(min_length=36, max_length=36)] | None = None


class TemplateResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    channel: Channel
    body: str
    meta_template_name: str | None
    language: str
    version: int
    supersedes_id: str | None
    approved_by: str | None
    approved_at: datetime | None
    superseded: bool = False


@router.get("/settings", response_model=FirmSettings)
async def get_settings(organization_id: str, session: Session, identity: Identity):
    firm = await active_firm(session, identity, organization_id)
    return serialize_settings(firm)


@router.put("/settings", response_model=FirmSettings)
@router.patch("/settings", response_model=FirmSettings)
async def update_settings(organization_id: str, data: FirmSettingsInput, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write", write=True)
    before_firm = await session.get(Organization, organization_id)
    if before_firm is None or before_firm.suspended_at is not None:
        raise HTTPException(404, "Firm not found.")
    if data.default_assignee and not await active_assignee(session, organization_id, data.default_assignee):
        raise HTTPException(422, "Choose an active firm member as the default assignee.")

    before = serialize_settings(before_firm).model_dump()
    changes = data.model_dump(exclude={"settings_version"}, exclude_unset=True)
    result = await session.execute(
        update(Organization).where(
            Organization.id == organization_id,
            Organization.settings_version == data.settings_version,
            Organization.suspended_at.is_(None),
            exists().where(
                FirmMembership.organization_id == organization_id,
                FirmMembership.user_id == identity.user_id,
            ),
        ).values(**changes, settings_version=data.settings_version + 1).returning(Organization),
        execution_options={"populate_existing": True},
    )
    firm = result.scalar_one_or_none()
    if firm is None:
        raise HTTPException(409, "Firm settings changed. Reload before saving.")
    after = serialize_settings(firm)
    session.add(FirmSettingsAudit(
        organization_id=organization_id, actor_id=identity.user_id,
        before_state=before, after_state=after.model_dump(),
    ))
    audit(session, organization_id, identity, organization_id, "firm.settings_updated", {
        "settings_version": firm.settings_version,
    })
    await session.commit()
    return after


@router.get("/services", response_model=list[ServiceResult])
async def list_services(organization_id: str, session: Session, identity: Identity,
                        active_only: bool = Query(False)):
    await scope(session, identity, organization_id, "firm:enquiries:read")
    statement = select(WorkspaceService).where(WorkspaceService.organization_id == organization_id)
    if active_only:
        statement = statement.where(WorkspaceService.active.is_(True))
    return (await session.scalars(statement.order_by(WorkspaceService.code, WorkspaceService.id))).all()


@router.post("/services", response_model=ServiceResult, status_code=201)
async def create_service(organization_id: str, data: ServiceInput, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write", write=True)
    existing = await session.scalar(select(WorkspaceService.id).where(
        WorkspaceService.organization_id == organization_id,
        WorkspaceService.code == data.code,
    ))
    if existing is not None:
        raise HTTPException(409, "This firm already has a service with that code.")
    service = WorkspaceService(organization_id=organization_id, **data.model_dump())
    session.add(service)
    await session.flush()
    audit(session, organization_id, identity, service.id, "service.created", {"code": data.code})
    await session.commit()
    return service


@router.patch("/services/{service_id}", response_model=ServiceResult)
async def update_service(organization_id: str, service_id: str, data: ServiceUpdate, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write", write=True)
    predicate = (WorkspaceService.organization_id == organization_id, WorkspaceService.id == service_id)
    if await session.scalar(select(WorkspaceService.id).where(*predicate)) is None:
        raise HTTPException(404, "Service not found.")
    result = await session.execute(
        update(WorkspaceService).where(*predicate, WorkspaceService.version == data.version)
        .values(name=data.name, active=data.active, version=data.version + 1)
        .returning(WorkspaceService),
        execution_options={"populate_existing": True},
    )
    service = result.scalar_one_or_none()
    if service is None:
        raise HTTPException(409, "This service changed. Reload before saving.")
    audit(session, organization_id, identity, service.id, "service.updated", {
        "active": service.active, "version": service.version,
    })
    await session.commit()
    return service


def _template_result(row: WorkspaceTemplate, superseded_ids: set[str]) -> TemplateResult:
    approved_at = row.approved_at
    if approved_at is not None and approved_at.tzinfo is None:
        approved_at = approved_at.replace(tzinfo=timezone.utc)
    return TemplateResult(
        id=row.id, name=row.name, channel=row.channel, body=row.body,
        meta_template_name=row.meta_template_name, language=row.language,
        version=row.version, supersedes_id=row.supersedes_id,
        approved_by=row.approved_by, approved_at=approved_at,
        superseded=row.id in superseded_ids,
    )


@router.get("/templates", response_model=list[TemplateResult])
async def list_templates(organization_id: str, session: Session, identity: Identity):
    permissions = await scope(session, identity, organization_id, "firm:enquiries:read")
    rows = (await session.scalars(select(WorkspaceTemplate).where(
        WorkspaceTemplate.organization_id == organization_id,
    ).order_by(WorkspaceTemplate.name, WorkspaceTemplate.version.desc(), WorkspaceTemplate.id))).all()
    superseded_ids = {row.supersedes_id for row in rows if row.supersedes_id and row.approved_at is not None}
    if "firm:settings:write" not in permissions:
        rows = [row for row in rows if row.approved_at is not None and row.id not in superseded_ids]
    return [_template_result(row, superseded_ids) for row in rows]


@router.post("/templates", response_model=TemplateResult, status_code=201)
async def create_template(organization_id: str, data: TemplateInput, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write", write=True)
    version = 1
    if data.supersedes_id:
        previous = await session.scalar(select(WorkspaceTemplate).where(
            WorkspaceTemplate.organization_id == organization_id,
            WorkspaceTemplate.id == data.supersedes_id,
        ))
        if previous is None:
            raise HTTPException(404, "Previous template not found.")
        successor = await session.scalar(select(WorkspaceTemplate.id).where(
            WorkspaceTemplate.organization_id == organization_id,
            WorkspaceTemplate.supersedes_id == previous.id,
        ))
        if previous.approved_at is None or successor is not None:
            raise HTTPException(409, "Only a current approved template with no pending revision can be revised.")
        version = previous.version + 1
    template = WorkspaceTemplate(
        organization_id=organization_id, created_by=identity.user_id, version=version, **data.model_dump(),
    )
    session.add(template)
    await session.flush()
    audit(session, organization_id, identity, template.id, "template.drafted", {
        "channel": template.channel, "version": version,
    })
    await session.commit()
    return _template_result(template, set())


@router.patch("/templates/{template_id}/approve", response_model=TemplateResult)
async def approve_template(organization_id: str, template_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write", write=True)
    template = await session.scalar(select(WorkspaceTemplate).where(
        WorkspaceTemplate.organization_id == organization_id,
        WorkspaceTemplate.id == template_id,
    ))
    if template is None:
        raise HTTPException(404, "Template not found.")
    if template.approved_at is not None:
        raise HTTPException(409, "This template version is already approved.")
    template.approved_by = identity.user_id
    template.approved_at = utcnow()
    audit(session, organization_id, identity, template.id, "template.approved", {"version": template.version})
    await session.commit()
    return _template_result(template, set())
