"""
SAK OS CRM Web API Endpoints
REST endpoints for staff web application, supporting RBAC permission enforcement,
idempotency headers, and structured error responses.
"""

import os
from datetime import datetime
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.db.models import Role, Service, StaffAccount, User
from apps.api.core.oauth import challenge, resolve_staff
from apps.api.db.session import get_db
from apps.api.modules import crm_service
from apps.api.modules.crm_service import (
    RecordNotFoundError,
    StaleUpdateError,
    PermissionDeniedError,
    ValidationError as ServiceValidationError,
)

router = APIRouter(prefix="/api", tags=["crm"])


class CurrentUserContext(BaseModel):
    id: str
    name: str
    role_id: str
    permissions: List[str]
    onboarding_complete: bool = True


async def get_current_user(
    x_user_id: Optional[str] = Header(None, alias="X-User-Id"),
    authorization: Optional[str] = Header(None),
    session: AsyncSession = Depends(get_db),
) -> CurrentUserContext:
    """Resolves authenticated staff user and their permissions."""
    if authorization and authorization.startswith("Bearer "):
        identity = await resolve_staff(authorization[7:], oauth=False, allow_onboarding=True)
        return CurrentUserContext(id=identity.id, name=identity.name, role_id=identity.role_id,
                                  permissions=identity.permissions, onboarding_complete=identity.onboarding_complete)
    elif os.environ.get("ENVIRONMENT") == "test" and x_user_id:
        user_id = x_user_id
        test_user = await session.get(User, user_id)
        if not test_user or not test_user.is_test:
            raise challenge()
    else:
        raise challenge()
    user = await session.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"User '{user_id}' not found or inactive.",
        )

    role = await session.get(Role, user.role_id)
    permissions = role.permissions if role else []
    account = await session.get(StaffAccount, user.id)

    return CurrentUserContext(
        id=user.id,
        name=user.name,
        role_id=user.role_id,
        permissions=permissions,
        onboarding_complete=not account or account.onboarded_at is not None,
    )


def require_permission(required_perm: str):
    def checker(user: CurrentUserContext = Depends(get_current_user)):
        if not user.onboarding_complete:
            raise HTTPException(403, "Complete your profile onboarding first.")
        if required_perm not in user.permissions:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied. Role '{user.role_id}' lacks '{required_perm}' capability.",
            )
        return user
    return checker


# Schemas
class CreateEnquiryRequest(BaseModel):
    contact_name: str
    original_request: str
    contact_phone: Optional[str] = None
    contact_email: Optional[str] = None
    service_code: Optional[str] = "CONSULT-IMM-01"
    priority: str = "medium"
    next_action: Optional[str] = "Initial qualification and follow-up"
    next_action_due: Optional[datetime] = None


class AssignOwnerRequest(BaseModel):
    owner_id: str
    expected_version: int


class SetNextActionRequest(BaseModel):
    next_action: str
    expected_version: int
    next_action_due: Optional[datetime] = None


class UpdateStageRequest(BaseModel):
    new_stage: str
    expected_version: int
    qualification_summary: Optional[str] = None
    meeting_at: Optional[datetime] = None
    meeting_outcome: Optional[str] = None
    management_decision: Optional[str] = None
    decision_outcome: Optional[str] = None
    proposal_message: Optional[str] = None
    disposition: Optional[str] = None
    closure_reason: Optional[str] = None
    next_action: Optional[str] = None
    next_action_due: Optional[datetime] = None


class ContactAttemptRequest(BaseModel):
    expected_version: int
    channel: str
    outcome: str
    next_action: str
    next_action_due: datetime
    note: Optional[str] = Field(default=None, max_length=4000)


@router.get("/metrics/intake")
async def intake_metrics_endpoint(
    is_test: bool = Query(False),
    session: AsyncSession = Depends(get_db),
    _user: CurrentUserContext = Depends(require_permission("metrics:read")),
):
    return await crm_service.intake_metrics(session, is_test=is_test)


@router.get("/me", response_model=CurrentUserContext)
async def current_user_endpoint(user: CurrentUserContext = Depends(get_current_user)):
    return user


@router.get("/contacts")
async def search_contacts_endpoint(
    query: Optional[str] = Query(None),
    limit: int = Query(10, ge=1, le=100),
    session: AsyncSession = Depends(get_db),
    _user: CurrentUserContext = Depends(require_permission("contacts:read")),
):
    return await crm_service.search_contacts(session, query=query or "", limit=limit)


@router.get("/enquiries")
async def list_enquiries_endpoint(
    stage: Optional[str] = Query(None),
    owner_id: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    priority: Optional[str] = Query(None),
    service_code: Optional[str] = Query(None),
    contact_id: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_db),
    _user: CurrentUserContext = Depends(require_permission("enquiries:read")),
):
    return await crm_service.list_enquiries(session, stage=stage, owner_id=owner_id, search=search, limit=limit, offset=offset, priority=priority, service_code=service_code, contact_id=contact_id)


@router.post("/enquiries", status_code=status.HTTP_201_CREATED)
async def create_enquiry_endpoint(
    req: CreateEnquiryRequest,
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
    x_correlation_id: Optional[str] = Header(None, alias="X-Correlation-Id"),
    session: AsyncSession = Depends(get_db),
    user: CurrentUserContext = Depends(require_permission("enquiries:write")),
):
    try:
        return await crm_service.create_enquiry(
            session=session,
            contact_name=req.contact_name,
            original_request=req.original_request,
            contact_phone=req.contact_phone,
            contact_email=req.contact_email,
            service_code=req.service_code,
            priority=req.priority,
            next_action=req.next_action,
            next_action_due=req.next_action_due,
            actor_id=user.id,
            actor_name=user.name,
            client_surface="ui",
            source_channel="staff_entry",
            idempotency_key=idempotency_key,
            correlation_id=x_correlation_id,
        )
    except ServiceValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/enquiries/{enquiry_id}")
async def get_enquiry_endpoint(
    enquiry_id: str,
    session: AsyncSession = Depends(get_db),
    _user: CurrentUserContext = Depends(require_permission("enquiries:read")),
):
    try:
        return await crm_service.get_enquiry(session, enquiry_id)
    except RecordNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.patch("/enquiries/{enquiry_id}/assign")
async def assign_owner_endpoint(
    enquiry_id: str,
    req: AssignOwnerRequest,
    x_correlation_id: Optional[str] = Header(None, alias="X-Correlation-Id"),
    session: AsyncSession = Depends(get_db),
    user: CurrentUserContext = Depends(require_permission("enquiries:assign")),
):
    try:
        return await crm_service.assign_enquiry_owner(
            session=session,
            enquiry_id=enquiry_id,
            owner_id=req.owner_id,
            expected_version=req.expected_version,
            actor_id=user.id,
            actor_name=user.name,
            client_surface="ui",
            correlation_id=x_correlation_id,
        )
    except StaleUpdateError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except RecordNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ServiceValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except PermissionDeniedError as e:
        raise HTTPException(status_code=403, detail=str(e))


@router.patch("/enquiries/{enquiry_id}/next-action")
async def set_next_action_endpoint(
    enquiry_id: str,
    req: SetNextActionRequest,
    x_correlation_id: Optional[str] = Header(None, alias="X-Correlation-Id"),
    session: AsyncSession = Depends(get_db),
    user: CurrentUserContext = Depends(require_permission("enquiries:write")),
):
    try:
        return await crm_service.set_enquiry_next_action(
            session=session,
            enquiry_id=enquiry_id,
            next_action=req.next_action,
            next_action_due=req.next_action_due,
            expected_version=req.expected_version,
            actor_id=user.id,
            actor_name=user.name,
            client_surface="ui",
            correlation_id=x_correlation_id,
        )
    except StaleUpdateError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except RecordNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ServiceValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except PermissionDeniedError as e:
        raise HTTPException(status_code=403, detail=str(e))


@router.patch("/enquiries/{enquiry_id}/stage")
async def update_stage_endpoint(
    enquiry_id: str,
    req: UpdateStageRequest,
    x_correlation_id: Optional[str] = Header(None, alias="X-Correlation-Id"),
    session: AsyncSession = Depends(get_db),
    user: CurrentUserContext = Depends(require_permission("enquiries:write")),
):
    try:
        return await crm_service.update_enquiry_stage(
            session=session,
            enquiry_id=enquiry_id,
            new_stage=req.new_stage,
            expected_version=req.expected_version,
            actor_id=user.id,
            actor_name=user.name,
            client_surface="ui",
            correlation_id=x_correlation_id,
            qualification_summary=req.qualification_summary,
            meeting_at=req.meeting_at,
            meeting_outcome=req.meeting_outcome,
            management_decision=req.management_decision,
            decision_outcome=req.decision_outcome,
            proposal_message=req.proposal_message,
            disposition=req.disposition,
            closure_reason=req.closure_reason,
            next_action=req.next_action,
            next_action_due=req.next_action_due,
        )
    except StaleUpdateError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except RecordNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ServiceValidationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except PermissionDeniedError as e:
        raise HTTPException(status_code=403, detail=str(e))


@router.get("/enquiries/{enquiry_id}/audit")
async def get_audit_trail_endpoint(
    enquiry_id: str,
    session: AsyncSession = Depends(get_db),
    _user: CurrentUserContext = Depends(require_permission("enquiries:read")),
):
    return await crm_service.get_audit_trail(session, enquiry_id)


@router.post("/enquiries/{enquiry_id}/contact-attempt")
async def record_contact_attempt_endpoint(
    enquiry_id: str, req: ContactAttemptRequest,
    session: AsyncSession = Depends(get_db),
    user: CurrentUserContext = Depends(require_permission("enquiries:write")),
):
    try:
        return await crm_service.record_contact_attempt(
            session, enquiry_id, req.expected_version, user.id, user.name,
            req.channel, req.outcome, req.next_action, req.next_action_due, req.note,
        )
    except StaleUpdateError as e:
        raise HTTPException(409, str(e))
    except RecordNotFoundError as e:
        raise HTTPException(404, str(e))
    except ServiceValidationError as e:
        raise HTTPException(400, str(e))
    except PermissionDeniedError as e:
        raise HTTPException(403, str(e))


@router.get("/enquiries/{enquiry_id}/contact-attempts")
async def contact_attempts_endpoint(
    enquiry_id: str,
    session: AsyncSession = Depends(get_db),
    _user: CurrentUserContext = Depends(require_permission("enquiries:read")),
):
    try:
        return await crm_service.list_contact_attempts(session, enquiry_id)
    except RecordNotFoundError as e:
        raise HTTPException(404, str(e))


@router.get("/services")
async def list_services_endpoint(session: AsyncSession = Depends(get_db), _user=Depends(require_permission("enquiries:read"))):
    return await crm_service.list_services(session)


@router.get("/users")
async def list_users_endpoint(session: AsyncSession = Depends(get_db), _user=Depends(require_permission("enquiries:read"))):
    return await crm_service.list_users(session)
