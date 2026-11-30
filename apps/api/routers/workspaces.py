"""Preview onboarding for tenant-aware firm workflows."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.core.workspace_identity import WorkspaceIdentity, workspace_identity
from apps.api.db.models import FirmMembership, FirmRegistration, FirmSettingsAudit, Organization, Role, User, utcnow
from apps.api.db.session import get_db
from apps.api.routers.firm_settings import FirmSettings, FirmSettingsFields, serialize_settings

router = APIRouter(prefix="/api/workspaces", tags=["firm workspaces"])
IDENTITY_ROLE = "role-workspace-identity"
OWNER_ROLE = "role-workspace-owner"
ADMIN_ROLE = "role-workspace-admin"
LAWYER_ROLE = "role-workspace-lawyer"
REVIEWER_ROLE = "role-workspace-reviewer"
STAFF_ROLE = "role-workspace-staff"
VIEWER_ROLE = "role-workspace-viewer"

ADMIN_PERMISSIONS = [
    "firm:settings:write",
    "firm:contacts:read",
    "firm:contacts:write",
    "firm:enquiries:read",
    "firm:enquiries:write",
    "firm:matters:write",
    "firm:approvals:review",
    "firm:team:manage",
    "firm:integrations:manage",
]
OWNER_PERMISSIONS = [*ADMIN_PERMISSIONS, "firm:billing:manage"]
LAWYER_PERMISSIONS = [
    "firm:contacts:read",
    "firm:contacts:write",
    "firm:enquiries:read",
    "firm:enquiries:write",
    "firm:matters:write",
    "firm:approvals:review",
]
REVIEWER_PERMISSIONS = ["firm:contacts:read", "firm:enquiries:read", "firm:approvals:review"]
STAFF_PERMISSIONS = ["firm:contacts:read", "firm:contacts:write", "firm:enquiries:read", "firm:enquiries:write"]
VIEWER_PERMISSIONS = ["firm:contacts:read", "firm:enquiries:read"]


class RegisterFirm(FirmSettingsFields):
    preview_acknowledgement: Literal["fictional-preview-v1", "terms-accepted-v1"] = "terms-accepted-v1"


@router.get("", response_model=list[FirmSettings])
async def list_workspaces(
    identity: WorkspaceIdentity = Depends(workspace_identity),
    session: AsyncSession = Depends(get_db),
):
    firms = await session.scalars(
        select(Organization).join(FirmMembership, FirmMembership.organization_id == Organization.id)
        .join(User, User.id == FirmMembership.user_id)
        .where(User.id == identity.user_id, User.is_active.is_(True), Organization.suspended_at.is_(None))
        .order_by(Organization.name, Organization.id)
    )
    return [serialize_settings(firm) for firm in firms]


async def firm_access(session, identity, organization_id, *, for_update=False):
    statement = (
        select(Organization, Role.permissions)
        .join(FirmMembership, FirmMembership.organization_id == Organization.id)
        .join(User, User.id == FirmMembership.user_id)
        .join(Role, Role.id == FirmMembership.role_id)
        .where(Organization.id == organization_id, Organization.suspended_at.is_(None),
               User.id == identity.user_id, User.is_active.is_(True))
    )
    if for_update:
        statement = statement.with_for_update(of=(Organization, FirmMembership, User))
    row = (await session.execute(statement)).one_or_none()
    if row is None:
        raise HTTPException(404, "Firm not found.")
    firm, permissions = row
    return firm, permissions or []


async def active_firm(session, identity, organization_id, permission=None, *, for_update=False):
    firm, permissions = await firm_access(session, identity, organization_id, for_update=for_update)
    if permission and permission not in permissions:
        raise HTTPException(403, "You do not have permission for this action.")
    return firm


@router.get("/{organization_id}", response_model=FirmSettings)
async def read_workspace(
    organization_id: str, identity: WorkspaceIdentity = Depends(workspace_identity),
    session: AsyncSession = Depends(get_db),
):
    return serialize_settings(await active_firm(session, identity, organization_id))


@router.get("/{organization_id}/capabilities", response_model=list[str])
async def workspace_capabilities(
    organization_id: str, identity: WorkspaceIdentity = Depends(workspace_identity),
    session: AsyncSession = Depends(get_db),
):
    _, permissions = await firm_access(session, identity, organization_id)
    return permissions


async def ensure_workspace_user(session, identity):
    insert = postgres_insert if session.bind.dialect.name == "postgresql" else sqlite_insert
    role_rows = [
        {"id": IDENTITY_ROLE, "name": "Workspace identity", "permissions": []},
        {"id": OWNER_ROLE, "name": "Firm owner", "permissions": OWNER_PERMISSIONS},
        {"id": ADMIN_ROLE, "name": "Firm administrator", "permissions": ADMIN_PERMISSIONS},
        {"id": LAWYER_ROLE, "name": "Lawyer", "permissions": LAWYER_PERMISSIONS},
        {"id": REVIEWER_ROLE, "name": "Reviewer", "permissions": REVIEWER_PERMISSIONS},
        {"id": STAFF_ROLE, "name": "Intake staff", "permissions": STAFF_PERMISSIONS},
        {"id": VIEWER_ROLE, "name": "Viewer", "permissions": VIEWER_PERMISSIONS},
    ]
    stmt = insert(Role).values(role_rows)
    await session.execute(stmt.on_conflict_do_update(
        index_elements=[Role.id],
        set_={"name": stmt.excluded.name, "permissions": stmt.excluded.permissions},
    ))
    await session.execute(insert(User).values(
        id=identity.user_id, name=identity.name,
        email=identity.user_id + "@identity.invalid", role_id=IDENTITY_ROLE, is_active=True, is_test=False,
    ).on_conflict_do_nothing(index_elements=[User.id]))
    user = await session.scalar(select(User).where(User.id == identity.user_id).with_for_update())
    if user is None or not user.is_active:
        raise HTTPException(403, "This account cannot open a firm workspace.")


class SuspensionInput(BaseModel):
    suspended: bool


@router.patch("/{organization_id}/suspension")
async def set_suspension(
    organization_id: str,
    payload: SuspensionInput,
    identity: WorkspaceIdentity = Depends(workspace_identity),
    session: AsyncSession = Depends(get_db),
):
    row = (await session.execute(
        select(Organization, FirmMembership.role_id)
        .join(FirmMembership, FirmMembership.organization_id == Organization.id)
        .join(User, User.id == FirmMembership.user_id)
        .where(Organization.id == organization_id, User.id == identity.user_id, User.is_active.is_(True))
        .with_for_update(of=(Organization, FirmMembership, User))
    )).one_or_none()
    if row is None:
        raise HTTPException(404, "Firm not found.")
    firm, role_id = row
    if role_id != OWNER_ROLE:
        raise HTTPException(403, "Only a firm owner can suspend or unsuspend a firm.")
    before = serialize_settings(firm).model_dump()
    before["suspended_at"] = firm.suspended_at.isoformat() if firm.suspended_at else None
    firm.suspended_at = utcnow() if payload.suspended else None
    after = serialize_settings(firm).model_dump()
    after["suspended_at"] = firm.suspended_at.isoformat() if firm.suspended_at else None
    session.add(FirmSettingsAudit(
        organization_id=firm.id, actor_id=identity.user_id, before_state=before, after_state=after,
    ))
    await session.commit()
    return {"organization_id": firm.id, "suspended": firm.suspended_at is not None, "suspended_at": firm.suspended_at}


@router.post("", response_model=FirmSettings)
async def register_workspace(
    payload: RegisterFirm, identity: WorkspaceIdentity = Depends(workspace_identity),
    session: AsyncSession = Depends(get_db),
):
    await ensure_workspace_user(session, identity)
    registration = await session.get(FirmRegistration, identity.user_id)
    if registration is not None:
        firm = await session.get(Organization, registration.organization_id)
        membership = await session.get(FirmMembership, (identity.user_id, registration.organization_id))
        if firm is None or firm.suspended_at is not None or membership is None:
            raise HTTPException(404, "Firm not found.")
        return serialize_settings(firm)

    firm = Organization(
        id="firm-" + identity.user_id.removeprefix("neon-"), is_test=True,
        **payload.model_dump(exclude={"preview_acknowledgement"}),
    )
    session.add(firm)
    await session.flush()
    session.add_all([
        FirmMembership(
            user_id=identity.user_id, organization_id=firm.id, role_id=OWNER_ROLE,
            notification_email=identity.email,
        ),
        FirmRegistration(user_id=identity.user_id, organization_id=firm.id,
                         acknowledgement_version=payload.preview_acknowledgement),
        FirmSettingsAudit(organization_id=firm.id, actor_id=identity.user_id, before_state={},
                          after_state=serialize_settings(firm).model_dump()),
    ])
    await session.commit()
    return serialize_settings(firm)
