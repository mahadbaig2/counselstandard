"""Preview onboarding for tenant-aware firm workflows."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.core.workspace_identity import WorkspaceIdentity, workspace_identity
from apps.api.db.models import FirmMembership, FirmRegistration, FirmSettingsAudit, Organization, Role, User
from apps.api.db.session import get_db
from apps.api.routers.firm_settings import FirmSettings, FirmSettingsFields, serialize_settings

router = APIRouter(prefix="/api/workspaces", tags=["firm workspaces"])
IDENTITY_ROLE = "role-workspace-identity"
OWNER_ROLE = "role-workspace-owner"
STAFF_ROLE = "role-workspace-staff"
OWNER_PERMISSIONS = ["firm:settings:write", "firm:contacts:read", "firm:contacts:write",
                     "firm:enquiries:read", "firm:enquiries:write", "firm:team:manage"]


class RegisterFirm(FirmSettingsFields):
    preview_acknowledgement: Literal["fictional-preview-v1"]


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
    await session.execute(insert(Role).values([
        {"id": IDENTITY_ROLE, "name": "Workspace identity", "permissions": []},
        {"id": OWNER_ROLE, "name": "Firm owner", "permissions": OWNER_PERMISSIONS},
        {"id": STAFF_ROLE, "name": "Intake staff", "permissions": ["firm:contacts:read", "firm:contacts:write", "firm:enquiries:read", "firm:enquiries:write"]},
        {"id": "role-workspace-viewer", "name": "Viewer", "permissions": ["firm:contacts:read", "firm:enquiries:read"]},
    ]).on_conflict_do_nothing(index_elements=[Role.id]))
    await session.execute(insert(User).values(
        id=identity.user_id, name=identity.name,
        email=identity.user_id + "@identity.invalid", role_id=IDENTITY_ROLE, is_active=True, is_test=False,
    ).on_conflict_do_nothing(index_elements=[User.id]))
    user = await session.scalar(select(User).where(User.id == identity.user_id).with_for_update())
    if user is None or not user.is_active:
        raise HTTPException(403, "This account cannot open a firm workspace.")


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
        FirmMembership(user_id=identity.user_id, organization_id=firm.id, role_id=OWNER_ROLE),
        FirmRegistration(user_id=identity.user_id, organization_id=firm.id,
                         acknowledgement_version=payload.preview_acknowledgement),
        FirmSettingsAudit(organization_id=firm.id, actor_id=identity.user_id, before_state={},
                          after_state=serialize_settings(firm).model_dump()),
    ])
    await session.commit()
    return serialize_settings(firm)
