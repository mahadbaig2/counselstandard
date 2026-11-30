"""Invoiced pilot billing/entitlements, time-boxed support grants, and operator diagnostics."""

import secrets
from datetime import timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.core.config import load_settings
from apps.api.db.models import FirmMembership, FirmSettingsAudit, Organization, utcnow
from apps.api.db.session import get_db
from apps.api.db.workspace_crm import (
    WorkspaceAgentRun, WorkspaceEnquiry, WorkspaceJob,
    WorkspaceProviderConnection, WorkspaceSubscription, WorkspaceSupportGrant,
)
from apps.api.routers.workspace_crm import Identity, Session, audit, scope, set_firm_scope

router = APIRouter(prefix="/api/workspaces/{organization_id}", tags=["workspace billing & support"])
operator_router = APIRouter(prefix="/api/operator/workspaces/{organization_id}", tags=["operator"])


def _utc(value):
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _require_operator(authorization: str | None = Header(None)) -> None:
    settings = load_settings()
    expected = settings.operator_api_token or ""
    if not expected:
        raise HTTPException(503, "Operator API token is not configured.")
    token = authorization[7:] if authorization and authorization.startswith("Bearer ") else ""
    if not token or not secrets.compare_digest(token, expected):
        raise HTTPException(401, "Invalid operator credentials.")


class SupportGrantInput(BaseModel):
    support_user_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
    scope: Literal["metadata", "content"]
    ttl_hours: int = Field(default=24, ge=1, le=72)


class SubscriptionInput(BaseModel):
    plan: Literal["pilot", "trial"] = "pilot"
    status: Literal["active", "past_due", "suspended"] = "active"
    seats: int = Field(default=10, ge=1, le=1000)
    whatsapp_numbers: int = Field(default=1, ge=0, le=50)
    ai_monthly_budget: int = Field(default=1000, ge=0, le=10_000_000)
    invoice_reference: Annotated[str, StringConstraints(strip_whitespace=True, max_length=128)] | None = None
    managed_by: Annotated[str, StringConstraints(strip_whitespace=True, max_length=128)] | None = None


@router.get("/billing")
async def get_billing_and_usage(organization_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:enquiries:read")
    settings = load_settings()
    sub = await session.get(WorkspaceSubscription, organization_id)
    used_seats = await session.scalar(select(func.count()).select_from(FirmMembership).where(
        FirmMembership.organization_id == organization_id,
    )) or 0
    used_whatsapp = await session.scalar(select(func.count()).select_from(WorkspaceProviderConnection).where(
        WorkspaceProviderConnection.organization_id == organization_id,
        WorkspaceProviderConnection.provider == "meta_whatsapp",
        WorkspaceProviderConnection.status == "connected",
    )) or 0
    month_start = utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    ai_spent = await session.scalar(select(func.coalesce(func.sum(WorkspaceAgentRun.cost_estimate), 0)).where(
        WorkspaceAgentRun.organization_id == organization_id,
        WorkspaceAgentRun.created_at >= month_start,
        WorkspaceAgentRun.outcome == "succeeded",
    )) or 0
    return {
        "plan": sub.plan if sub else "trial",
        "status": sub.status if sub else "active",
        "seats": sub.seats if sub else 10,
        "used_seats": used_seats,
        "whatsapp_numbers": sub.whatsapp_numbers if sub else 1,
        "used_whatsapp_numbers": used_whatsapp,
        "ai_monthly_budget": sub.ai_monthly_budget if sub else 1000,
        "ai_spent_month": ai_spent,
        "invoice_reference": sub.invoice_reference if sub else None,
        "support_email": settings.support_email,
    }


@router.get("/support-grants")
async def list_support_grants(organization_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:billing:manage")
    rows = (await session.scalars(select(WorkspaceSupportGrant).where(
        WorkspaceSupportGrant.organization_id == organization_id,
    ).order_by(WorkspaceSupportGrant.created_at.desc(), WorkspaceSupportGrant.id).limit(50))).all()
    now = utcnow()
    return [{
        "id": row.id,
        "support_user_id": row.support_user_id,
        "scope": row.scope,
        "expires_at": _utc(row.expires_at),
        "revoked_at": _utc(row.revoked_at),
        "active": row.revoked_at is None and _utc(row.expires_at) > now,
    } for row in rows]


@router.post("/support-grants", status_code=201)
async def create_support_grant(
    organization_id: str, data: SupportGrantInput, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:billing:manage", write=True)
    now = utcnow()
    grant = WorkspaceSupportGrant(
        organization_id=organization_id,
        granted_by=identity.user_id,
        support_user_id=data.support_user_id,
        scope=data.scope,
        expires_at=now + timedelta(hours=data.ttl_hours),
    )
    session.add(grant)
    await session.flush()
    audit(session, organization_id, identity, grant.id, "support.grant_created", {
        "support_user_id": data.support_user_id, "scope": data.scope, "ttl_hours": data.ttl_hours,
    })
    await session.commit()
    return {
        "id": grant.id,
        "support_user_id": grant.support_user_id,
        "scope": grant.scope,
        "expires_at": _utc(grant.expires_at),
        "active": True,
    }


@router.delete("/support-grants/{grant_id}")
async def revoke_support_grant(organization_id: str, grant_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:billing:manage", write=True)
    grant = await session.scalar(select(WorkspaceSupportGrant).where(
        WorkspaceSupportGrant.organization_id == organization_id,
        WorkspaceSupportGrant.id == grant_id,
    ))
    if grant is None:
        raise HTTPException(404, "Support grant not found.")
    grant.revoked_at = utcnow()
    audit(session, organization_id, identity, grant.id, "support.grant_revoked", {})
    await session.commit()
    return {"revoked": True}


@operator_router.put("/subscription")
async def set_subscription(
    organization_id: str,
    data: SubscriptionInput,
    session: AsyncSession = Depends(get_db),
    _: None = Depends(_require_operator),
):
    firm = await session.get(Organization, organization_id)
    if firm is None:
        raise HTTPException(404, "Firm not found.")
    await set_firm_scope(session, organization_id)
    sub = await session.get(WorkspaceSubscription, organization_id)
    before = {
        "plan": sub.plan, "status": sub.status, "seats": sub.seats,
        "whatsapp_numbers": sub.whatsapp_numbers, "ai_monthly_budget": sub.ai_monthly_budget,
    } if sub else {}
    if sub is None:
        sub = WorkspaceSubscription(organization_id=organization_id, **data.model_dump())
        session.add(sub)
    else:
        for k, v in data.model_dump().items():
            setattr(sub, k, v)
        sub.updated_at = utcnow()
    session.add(FirmSettingsAudit(
        organization_id=organization_id,
        actor_id="operator",
        before_state=before,
        after_state=data.model_dump(),
    ))
    await session.commit()
    return {
        "organization_id": organization_id,
        "plan": sub.plan,
        "status": sub.status,
        "seats": sub.seats,
        "whatsapp_numbers": sub.whatsapp_numbers,
        "ai_monthly_budget": sub.ai_monthly_budget,
        "invoice_reference": sub.invoice_reference,
    }


@operator_router.get("/diagnostics")
async def operator_diagnostics(
    organization_id: str,
    session: AsyncSession = Depends(get_db),
    _: None = Depends(_require_operator),
    support_user_id: str | None = Header(None, alias="X-Support-User-Id"),
):
    firm = await session.get(Organization, organization_id)
    if firm is None:
        raise HTTPException(404, "Firm not found.")
    await set_firm_scope(session, organization_id)
    now = utcnow()
    conns = (await session.execute(select(
        WorkspaceProviderConnection.provider, WorkspaceProviderConnection.status, WorkspaceProviderConnection.last_error,
    ).where(WorkspaceProviderConnection.organization_id == organization_id))).all()
    jobs = (await session.execute(select(
        WorkspaceJob.state, func.count(),
    ).where(WorkspaceJob.organization_id == organization_id).group_by(WorkspaceJob.state))).all()
    sub = await session.get(WorkspaceSubscription, organization_id)

    result: dict = {
        "organization_id": organization_id,
        "suspended": firm.suspended_at is not None,
        "subscription_status": sub.status if sub else "active",
        "connections": [{"provider": p, "status": s, "last_error": e} for p, s, e in conns],
        "jobs_by_state": dict(jobs),
        "content_access_granted": False,
    }

    if support_user_id:
        grant = await session.scalar(select(WorkspaceSupportGrant).where(
            WorkspaceSupportGrant.organization_id == organization_id,
            WorkspaceSupportGrant.support_user_id == support_user_id,
            WorkspaceSupportGrant.scope == "content",
            WorkspaceSupportGrant.revoked_at.is_(None),
            WorkspaceSupportGrant.expires_at > now,
        ))
        if grant is not None:
            enquiries = (await session.scalars(select(WorkspaceEnquiry).where(
                WorkspaceEnquiry.organization_id == organization_id,
            ).order_by(WorkspaceEnquiry.created_at.desc()).limit(10))).all()
            result["content_access_granted"] = True
            result["recent_enquiries"] = [
                {"id": e.id, "stage": e.stage, "source_channel": e.source_channel} for e in enquiries
            ]
            session.add(FirmSettingsAudit(
                organization_id=organization_id,
                actor_id=f"support:{support_user_id}",
                before_state={"grant_id": grant.id},
                after_state={"accessed": "diagnostics_content"},
            ))
            await session.commit()
    return result
