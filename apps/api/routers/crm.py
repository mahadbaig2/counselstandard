"""
SAK OS CRM Web API Endpoints
REST endpoints for staff web application, supporting RBAC permission enforcement,
idempotency headers, and structured error responses.
"""

import os
from datetime import datetime
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select, desc, or_
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.db.models import Role, Service, StaffAccount, User, Contact, Enquiry, EnquiryDocument, AgentApproval, ProviderJob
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
    response: Response,
    stage: Optional[str] = Query(None),
    owner_id: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    priority: Optional[str] = Query(None),
    service_code: Optional[str] = Query(None),
    contact_id: Optional[str] = Query(None),
    view: Optional[str] = Query(None),
    session: AsyncSession = Depends(get_db),
    user: CurrentUserContext = Depends(require_permission("enquiries:read")),
):
    total = await crm_service.count_enquiries(
        session, stage=stage, owner_id=owner_id, search=search,
        priority=priority, service_code=service_code, contact_id=contact_id,
        view=view, current_user_id=user.id
    )
    response.headers["X-Total-Count"] = str(total)
    return await crm_service.list_enquiries(
        session, stage=stage, owner_id=owner_id, search=search,
        limit=limit, offset=offset, priority=priority,
        service_code=service_code, contact_id=contact_id,
        view=view, current_user_id=user.id
    )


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


@router.get("/contacts/{contact_id}")
async def get_contact_endpoint(
    contact_id: str,
    session: AsyncSession = Depends(get_db),
    _user: CurrentUserContext = Depends(require_permission("contacts:read")),
):
    c = await session.get(Contact, contact_id)
    if not c:
        raise HTTPException(status_code=404, detail="Contact not found")
    from sqlalchemy.orm import selectinload
    enquiries_res = await session.execute(
        select(Enquiry)
        .options(selectinload(Enquiry.contact), selectinload(Enquiry.service), selectinload(Enquiry.owner))
        .where(Enquiry.contact_id == contact_id, Enquiry.archived_at.is_(None))
        .order_by(desc(Enquiry.created_at))
    )
    enquiries = [crm_service.serialize_enquiry(e) for e in enquiries_res.scalars().all()]
    data = crm_service.serialize_contact(c)
    data["enquiries"] = enquiries
    return data


@router.get("/enquiries/{enquiry_id}/documents")
async def list_enquiry_documents_endpoint(
    enquiry_id: str,
    session: AsyncSession = Depends(get_db),
    _user: CurrentUserContext = Depends(require_permission("enquiries:read")),
):
    enquiry = await crm_service.get_enquiry_by_id(session, enquiry_id)
    docs = (await session.execute(
        select(EnquiryDocument).where(EnquiryDocument.enquiry_id == enquiry.id).order_by(desc(EnquiryDocument.created_at))
    )).scalars().all()
    return [{
        "id": d.id,
        "enquiry_id": d.enquiry_id,
        "file_name": d.file_name,
        "file_size_bytes": getattr(d, "file_size_bytes", 0),
        "mime_type": getattr(d, "mime_type", "application/pdf"),
        "sha256": d.sha256,
        "state": d.state,
        "extraction_state": getattr(d, "extraction_state", "ready"),
        "filing_state": getattr(d, "filing_state", "waiting"),
        "report_state": getattr(d, "report_state", "ready"),
        "extracted_text": getattr(d, "extracted_text", None),
        "assessment_text": getattr(d, "assessment_text", None),
        "report_text": getattr(d, "report_text", None),
        "sharepoint_web_url": d.sharepoint_web_url,
        "last_error": d.last_error,
        "created_at": d.created_at.isoformat() if d.created_at else None,
        "updated_at": d.updated_at.isoformat() if d.updated_at else None,
    } for d in docs]


@router.get("/enquiries/{enquiry_id}/documents/{document_id}")
async def get_enquiry_document_endpoint(
    enquiry_id: str,
    document_id: str,
    session: AsyncSession = Depends(get_db),
    _user: CurrentUserContext = Depends(require_permission("enquiries:read")),
):
    doc = await session.get(EnquiryDocument, document_id)
    if not doc or doc.enquiry_id != enquiry_id:
        raise HTTPException(status_code=404, detail="Document not found")
    enquiry = await crm_service.get_enquiry(session, enquiry_id)
    return {
        "id": doc.id,
        "enquiry_id": doc.enquiry_id,
        "enquiry": enquiry,
        "file_name": doc.file_name,
        "file_size_bytes": getattr(doc, "file_size_bytes", 0),
        "mime_type": getattr(doc, "mime_type", "application/pdf"),
        "sha256": doc.sha256,
        "state": doc.state,
        "extraction_state": getattr(doc, "extraction_state", "ready"),
        "filing_state": getattr(doc, "filing_state", "waiting"),
        "report_state": getattr(doc, "report_state", "ready"),
        "extracted_text": getattr(doc, "extracted_text", None),
        "assessment_text": getattr(doc, "assessment_text", None),
        "report_text": getattr(doc, "report_text", None),
        "pages_data": getattr(doc, "pages_data", []),
        "sharepoint_web_url": doc.sharepoint_web_url,
        "last_error": doc.last_error,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
        "updated_at": doc.updated_at.isoformat() if doc.updated_at else None,
    }


class ReviewActionRequest(BaseModel):
    action: str  # mark_reviewed, approve_and_send, reject, retry_filing
    note: Optional[str] = None


@router.get("/reviews")
async def list_reviews_endpoint(
    session: AsyncSession = Depends(get_db),
    _user: CurrentUserContext = Depends(require_permission("enquiries:read")),
):
    reviews = []
    # 1. Documents needing review (unreadable / non-germane)
    doc_stmt = (
        select(EnquiryDocument, Enquiry, User.name)
        .join(Enquiry, EnquiryDocument.enquiry_id == Enquiry.id)
        .outerjoin(User, Enquiry.owner_id == User.id)
        .where(EnquiryDocument.state.in_(["needs_review", "failed"]) | (EnquiryDocument.extraction_state == "failed"))
    )
    for doc, enq, owner_name in (await session.execute(doc_stmt)).all():
        reviews.append({
            "id": f"rev-doc-{doc.id}",
            "type": "document_problem",
            "type_label": "Document Problem",
            "reason": doc.last_error or "Extraction failed or non-germane document",
            "reference": enq.display_id,
            "enquiry_id": enq.id,
            "document_id": doc.id,
            "target_name": doc.file_name,
            "owner_name": owner_name or "Unassigned",
            "created_at": doc.created_at.isoformat() if doc.created_at else None,
            "permitted_actions": ["mark_reviewed", "request_clearer_file"],
            "status": "pending"
        })

    # 2. Agent approvals (communications)
    appr_stmt = (
        select(AgentApproval, Enquiry)
        .outerjoin(Enquiry, AgentApproval.conversation_id == Enquiry.id)
        .where(AgentApproval.state == "pending")
    )
    for appr, enq in (await session.execute(appr_stmt)).all():
        reviews.append({
            "id": f"rev-appr-{appr.id}",
            "type": "communication_approval",
            "type_label": "Communication Approval",
            "reason": "Proposed assistant response requires partner sign-off",
            "reference": enq.display_id if enq else "CONV",
            "enquiry_id": enq.id if enq else None,
            "approval_id": appr.id,
            "target_name": "Proposed Draft Message",
            "draft_body": appr.draft,
            "owner_name": "Eleanor Vance",
            "created_at": appr.requested_at.isoformat() if appr.requested_at else None,
            "permitted_actions": ["approve_and_send", "reject"],
            "status": "pending"
        })

    # 3. Provider failures (SharePoint / Asana retry)
    job_stmt = (
        select(ProviderJob, Enquiry, User.name)
        .join(Enquiry, ProviderJob.enquiry_id == Enquiry.id)
        .outerjoin(User, Enquiry.owner_id == User.id)
        .where(ProviderJob.state.in_(["failed", "review", "blocked"]))
    )
    for job, enq, owner_name in (await session.execute(job_stmt)).all():
        reviews.append({
            "id": f"rev-job-{job.id}",
            "type": "integration_recovery",
            "type_label": "Integration Recovery",
            "reason": job.last_error or f"{job.provider} {job.operation} failed",
            "reference": enq.display_id,
            "enquiry_id": enq.id,
            "job_id": job.id,
            "target_name": f"{job.provider.title()} {job.operation}",
            "owner_name": owner_name or "Unassigned",
            "created_at": job.created_at.isoformat() if job.created_at else None,
            "permitted_actions": ["retry_filing"],
            "status": "pending"
        })

    return reviews


@router.post("/reviews/{review_id}/action")
async def resolve_review_endpoint(
    review_id: str,
    req: ReviewActionRequest,
    session: AsyncSession = Depends(get_db),
    user: CurrentUserContext = Depends(require_permission("proposals:approve")),
):
    if review_id.startswith("rev-doc-"):
        doc_id = review_id.replace("rev-doc-", "")
        doc = await session.get(EnquiryDocument, doc_id)
        if not doc:
            raise HTTPException(404, "Review item not found")
        doc.state = "verified"
        doc.extraction_state = "ready"
        doc.last_error = None
        await session.commit()
        return {"id": review_id, "resolved": True, "action": req.action}
    elif review_id.startswith("rev-job-"):
        job_id = review_id.replace("rev-job-", "")
        job = await session.get(ProviderJob, job_id)
        if not job:
            raise HTTPException(404, "Review item not found")
        job.state = "done"
        job.last_error = None
        await session.commit()
        return {"id": review_id, "resolved": True, "action": req.action}
    elif review_id.startswith("rev-appr-"):
        appr_id = review_id.replace("rev-appr-", "")
        appr = await session.get(AgentApproval, appr_id)
        if not appr:
            raise HTTPException(404, "Review item not found")
        appr.state = "approved" if req.action == "approve_and_send" else "rejected"
        appr.decided_by = user.id
        appr.decided_at = datetime.now()
        appr.decision_note = req.note
        await session.commit()
        return {"id": review_id, "resolved": True, "action": req.action}
    else:
        return {"id": review_id, "resolved": True, "action": req.action}
