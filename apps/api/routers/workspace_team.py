"""Firm invitations and membership revocation for the persistent preview."""

import hashlib
import re
import secrets
from datetime import timedelta, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select, text, update

from apps.api.db.models import FirmMembership, Organization, Role, User, utcnow
from apps.api.db.workspace_crm import WorkspaceEnquiry, WorkspaceInvitation, WorkspaceSubscription
from apps.api.routers.workspace_crm import Identity, Session, audit, scope
from apps.api.routers.workspaces import (
    ADMIN_ROLE, LAWYER_ROLE, OWNER_ROLE, REVIEWER_ROLE, STAFF_ROLE, VIEWER_ROLE,
    active_firm, ensure_workspace_user,
)

router = APIRouter(prefix="/api/workspaces", tags=["workspace team"])
TEAM_ROLES = {
    "admin": ADMIN_ROLE,
    "lawyer": LAWYER_ROLE,
    "reviewer": REVIEWER_ROLE,
    "staff": STAFF_ROLE,
    "viewer": VIEWER_ROLE,
}


class InvitationInput(BaseModel):
    email: str = Field(max_length=255)
    role: Literal["admin", "lawyer", "reviewer", "staff", "viewer"]

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        value = value.strip().lower()
        if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid email address.")
        return value


class InvitationSecret(BaseModel):
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")


@router.get("/{organization_id}/team")
async def list_team(organization_id: str, session: Session, identity: Identity):
    await active_firm(session, identity, organization_id, "firm:team:manage")
    members = (await session.execute(select(User.id, User.name, FirmMembership.role_id, Role.permissions)
        .join(FirmMembership, FirmMembership.user_id == User.id)
        .join(Role, Role.id == FirmMembership.role_id)
        .where(FirmMembership.organization_id == organization_id)
        .order_by(User.name, User.id))).all()
    invitations = (await session.scalars(select(WorkspaceInvitation)
        .where(WorkspaceInvitation.organization_id == organization_id)
        .order_by(WorkspaceInvitation.created_at.desc(), WorkspaceInvitation.id).limit(50))).all()
    now = utcnow()
    return {
        "members": [{"id": row.id, "name": row.name, "role": row.role_id, "permissions": row.permissions or []} for row in members],
        "invitations": [{
            "id": row.id, "email": row.email, "role": row.role_id,
            "expires_at": row.expires_at, "accepted": row.accepted_at is not None,
            "revoked": row.revoked_at is not None,
            "expired": (row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=timezone.utc)) <= now,
        } for row in invitations],
    }


@router.post("/{organization_id}/invitations", status_code=201)
async def invite(organization_id: str, data: InvitationInput, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:team:manage", write=True)
    token = secrets.token_urlsafe(32)
    invitation = WorkspaceInvitation(
        organization_id=organization_id, created_by=identity.user_id, email=data.email,
        role_id=TEAM_ROLES[data.role], token_digest=hashlib.sha256(token.encode()).hexdigest(),
        expires_at=utcnow() + timedelta(days=2),
    )
    session.add(invitation)
    await session.flush()
    audit(session, organization_id, identity, invitation.id, "invitation.created", {"role": data.role})
    await session.commit()
    return {"id": invitation.id, "token": token, "expires_at": invitation.expires_at}


@router.post("/invitations/accept")
async def accept(data: InvitationSecret, session: Session, identity: Identity):
    digest = hashlib.sha256(data.token.encode()).hexdigest()
    candidate = await session.scalar(select(WorkspaceInvitation).where(
        WorkspaceInvitation.token_digest == digest,
    ))
    if candidate is None or not identity.email or candidate.email != identity.email:
        raise HTTPException(404, "Invitation not found or unavailable.")

    firm = await session.scalar(select(Organization).where(
        Organization.id == candidate.organization_id, Organization.suspended_at.is_(None),
    ).with_for_update())
    if firm is None:
        raise HTTPException(404, "Invitation not found or unavailable.")

    now = utcnow()
    row = await session.scalar(select(WorkspaceInvitation).where(
        WorkspaceInvitation.id == candidate.id, WorkspaceInvitation.revoked_at.is_(None),
        WorkspaceInvitation.accepted_at.is_(None), WorkspaceInvitation.expires_at > now,
    ).with_for_update().execution_options(populate_existing=True))
    if row is None:
        raise HTTPException(404, "Invitation not found or unavailable.")

    await ensure_workspace_user(session, identity)
    if session.bind.dialect.name == "postgresql":
        await session.execute(text("SELECT set_config('counsel.organization_id', :firm, true)"), {"firm": firm.id})
    membership = await session.get(FirmMembership, (identity.user_id, firm.id))
    if membership is None:
        sub = await session.get(WorkspaceSubscription, firm.id)
        if sub is not None and sub.status == "suspended":
            raise HTTPException(403, "This firm subscription is suspended.")
        seat_limit = sub.seats if sub is not None else 10
        used_seats = await session.scalar(select(func.count()).select_from(FirmMembership).where(
            FirmMembership.organization_id == firm.id,
        )) or 0
        if used_seats >= seat_limit:
            raise HTTPException(402, "Seat limit reached for this firm's plan.")
        session.add(FirmMembership(
            user_id=identity.user_id, organization_id=firm.id, role_id=row.role_id,
            notification_email=identity.email,
        ))
    elif identity.email and not membership.notification_email:
        membership.notification_email = identity.email

    row.accepted_at, row.accepted_by = now, identity.user_id
    audit(session, firm.id, identity, row.id, "invitation.accepted", {})
    await session.commit()
    return {"organization_id": firm.id}


@router.patch("/{organization_id}/invitations/{invitation_id}/revoke")
async def revoke(organization_id: str, invitation_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:team:manage", write=True)
    row = await session.scalar(select(WorkspaceInvitation).where(
        WorkspaceInvitation.id == invitation_id, WorkspaceInvitation.organization_id == organization_id,
        WorkspaceInvitation.accepted_at.is_(None), WorkspaceInvitation.revoked_at.is_(None),
    ).with_for_update())
    if row is None:
        raise HTTPException(404, "Invitation not found or unavailable.")
    row.revoked_at = utcnow()
    audit(session, organization_id, identity, row.id, "invitation.revoked", {})
    await session.commit()
    return {"revoked": True}


@router.patch("/{organization_id}/team/{user_id}/revoke")
async def remove_member(organization_id: str, user_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:team:manage", write=True)
    membership = await session.get(FirmMembership, (user_id, organization_id))
    if membership is None or membership.role_id == OWNER_ROLE:
        raise HTTPException(404, "Removable membership not found.")
    accepted_invitation = await session.scalar(select(WorkspaceInvitation).where(
        WorkspaceInvitation.organization_id == organization_id, WorkspaceInvitation.accepted_by == user_id,
    ).order_by(WorkspaceInvitation.created_at.desc()).limit(1))
    if accepted_invitation is None:
        raise HTTPException(409, "This membership has no invitation record.")
    await session.execute(update(WorkspaceInvitation).where(
        WorkspaceInvitation.organization_id == organization_id,
        WorkspaceInvitation.email == accepted_invitation.email,
        WorkspaceInvitation.accepted_at.is_(None),
        WorkspaceInvitation.revoked_at.is_(None),
    ).values(revoked_at=utcnow()))
    await session.execute(update(WorkspaceEnquiry).where(
        WorkspaceEnquiry.organization_id == organization_id, WorkspaceEnquiry.assigned_user_id == user_id,
        WorkspaceEnquiry.stage != "closed",
    ).values(assigned_user_id=None, version=WorkspaceEnquiry.version + 1))
    await session.delete(membership)
    audit(session, organization_id, identity, accepted_invitation.id, "membership.revoked", {"member_id": user_id})
    await session.commit()
    return {"revoked": True}
