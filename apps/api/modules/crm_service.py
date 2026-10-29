"""
SAK OS Core CRM Business Services
Central business logic for contacts, enquiries, stage updates, ownership, next actions,
optimistic concurrency locking, idempotency, and append-only audit event logging.
Used equally by Web API endpoints, UI, and Remote MCP tools.
"""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import case, desc, func, or_, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.db.models import AuditEvent, Contact, ContactAttempt, ContactChannel, Enquiry, IdempotencyRecord, Organization, Role, Service, User


class CrmServiceError(Exception):
    """Base CRM service exception."""
    pass


class StaleUpdateError(CrmServiceError):
    """Raised when an update fails because the version in the database is newer than expected."""
    pass


class RecordNotFoundError(CrmServiceError):
    """Raised when a requested entity does not exist."""
    pass


class ValidationError(CrmServiceError):
    """Raised when an input violates business rules or stage transition rules."""
    pass


class PermissionDeniedError(CrmServiceError):
    """Raised when an actor lacks authority for the operation."""
    pass


LEGACY_STAGES = ["identity_review", "awaiting_info", "assessment", "meeting_requested"]
PIPELINE_STAGES = [
    "new", "contact_in_progress", "qualification_pending", "qualified_ready_for_meeting",
    "meeting_booked", "meeting_completed", "decision_engagement", "closed",
]
ALLOWED_STAGES = PIPELINE_STAGES + LEGACY_STAGES
STAGE_TRANSITIONS = {
    "new": {"contact_in_progress"},
    "contact_in_progress": {"qualification_pending"},
    "qualification_pending": {"qualified_ready_for_meeting"},
    "qualified_ready_for_meeting": {"meeting_booked"},
    "meeting_booked": {"meeting_completed"},
    "meeting_completed": {"decision_engagement"},
    "decision_engagement": {"closed"},
    "identity_review": {"qualification_pending"},
    "awaiting_info": {"qualification_pending"},
    "assessment": {"qualified_ready_for_meeting"},
    "meeting_requested": {"meeting_booked"},
}


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def serialize_enquiry(e: Enquiry) -> Dict[str, Any]:
    return {
        "id": e.id,
        "display_id": e.display_id,
        "archived_at": e.archived_at.isoformat() if e.archived_at else None,
        "contact_id": e.contact_id,
        "contact_name": e.contact.full_name if e.contact else None,
        "contact_phone": e.contact.primary_phone if e.contact else None,
        "contact_email": e.contact.primary_email if e.contact else None,
        "service_id": e.service_id,
        "service_code": e.service.code if e.service else None,
        "service_name": e.service.name if e.service else None,
        "source_channel": e.source_channel,
        "original_request": e.original_request,
        "extracted_summary": e.extracted_summary,
        "confirmed_facts": e.confirmed_facts or {},
        "stage": e.stage,
        "disposition": e.disposition,
        "closure_reason": e.closure_reason,
        "qualification_summary": e.qualification_summary,
        "meeting_at": e.meeting_at.isoformat() if e.meeting_at else None,
        "meeting_outcome": e.meeting_outcome,
        "management_decision": e.management_decision,
        "decision_outcome": e.decision_outcome,
        "first_contact_at": e.first_contact_at.isoformat() if e.first_contact_at else None,
        "qualified_at": e.qualified_at.isoformat() if e.qualified_at else None,
        "meeting_completed_at": e.meeting_completed_at.isoformat() if e.meeting_completed_at else None,
        "closed_at": e.closed_at.isoformat() if e.closed_at else None,
        "priority": e.priority,
        "owner_id": e.owner_id,
        "owner_name": e.owner.name if e.owner else None,
        "next_action": e.next_action,
        "next_action_due": e.next_action_due.isoformat() if e.next_action_due else None,
        "version": e.version,
        "is_test": e.is_test,
        "created_at": e.created_at.isoformat() if e.created_at else None,
        "updated_at": e.updated_at.isoformat() if e.updated_at else None,
    }


def serialize_contact(c: Contact) -> Dict[str, Any]:
    return {
        "id": c.id,
        "display_id": c.display_id,
        "full_name": c.full_name,
        "primary_phone": c.primary_phone,
        "primary_email": c.primary_email,
        "preferred_language": c.preferred_language,
        "relationship_type": c.relationship_type,
        "is_test": c.is_test,
        "created_at": c.created_at.isoformat() if c.created_at else None,
    }


def serialize_audit(a: AuditEvent) -> Dict[str, Any]:
    return {
        "id": a.id,
        "actor_id": a.actor_id,
        "actor_name": a.actor_name,
        "client_surface": a.client_surface,
        "operation": a.operation,
        "entity_type": a.entity_type,
        "entity_id": a.entity_id,
        "before_state": a.before_state,
        "after_state": a.after_state,
        "correlation_id": a.correlation_id,
        "timestamp": a.timestamp.isoformat() if a.timestamp else None,
    }


async def record_audit_event(
    session: AsyncSession,
    actor_id: str,
    actor_name: str,
    client_surface: str,
    operation: str,
    entity_type: str,
    entity_id: str,
    before_state: Optional[Dict[str, Any]],
    after_state: Optional[Dict[str, Any]],
    correlation_id: str,
):
    audit = AuditEvent(
        actor_id=actor_id,
        actor_name=actor_name,
        client_surface=client_surface,
        operation=operation,
        entity_type=entity_type,
        entity_id=entity_id,
        before_state=before_state,
        after_state=after_state,
        correlation_id=correlation_id,
    )
    session.add(audit)


async def search_contacts(
    session: AsyncSession,
    query: str,
    limit: int = 10,
    offset: int = 0,
) -> List[Dict[str, Any]]:
    """Search contacts by name, email, or normalized phone number."""
    if not query or not query.strip():
        stmt = select(Contact).limit(limit)
    else:
        q_term = f"%{query.strip()}%"
        stmt = (
            select(Contact)
            .where(
                or_(
                    Contact.full_name.ilike(q_term),
                    Contact.primary_phone.ilike(q_term),
                    Contact.primary_email.ilike(q_term),
                    Contact.display_id.ilike(q_term),
                )
            )
            .limit(limit)
        )
    stmt = stmt.order_by(desc(Contact.created_at), Contact.id).offset(offset)
    result = await session.execute(stmt)
    contacts = result.scalars().all()
    return [serialize_contact(c) for c in contacts]


async def get_or_create_contact(
    session: AsyncSession,
    full_name: str,
    phone: Optional[str] = None,
    email: Optional[str] = None,
    preferred_language: str = "en",
    is_test: bool = True,
) -> Contact:
    """Finds existing contact by phone or email, or creates a new one with correct display ID."""
    contact: Optional[Contact] = None

    # Check by primary phone or primary email
    if phone:
        stmt = select(Contact).where(Contact.primary_phone == phone)
        res = await session.execute(stmt)
        contact = res.scalars().first()

    if not contact and email:
        stmt = select(Contact).where(Contact.primary_email == email)
        res = await session.execute(stmt)
        contact = res.scalars().first()

    if contact:
        return contact

    # Generate sequential display ID
    count_stmt = select(func.count(Contact.id))
    count_res = await session.execute(count_stmt)
    next_num = (count_res.scalar() or 0) + 1
    is_alder = (await session.get(Organization, "org-alder-legal-001")) is not None
    display_prefix = "ALD-CON" if is_alder else ("TEST-CON" if is_test else "CON-2026")
    display_id = f"{display_prefix}-{next_num:04d}"

    contact = Contact(
        display_id=display_id,
        full_name=full_name,
        primary_phone=phone,
        primary_email=email,
        preferred_language=preferred_language,
        relationship_type="prospect",
        is_test=is_test,
    )
    session.add(contact)
    await session.flush()

    if phone:
        session.add(ContactChannel(contact_id=contact.id, channel_type="phone", value=phone, is_primary=True))
    if email:
        session.add(ContactChannel(contact_id=contact.id, channel_type="email", value=email, is_primary=False))

    return contact


async def create_enquiry(
    session: AsyncSession,
    contact_name: str,
    original_request: str,
    contact_phone: Optional[str] = None,
    contact_email: Optional[str] = None,
    service_code: Optional[str] = "CONSULT-IMM-01",
    priority: str = "medium",
    next_action: Optional[str] = "Initial qualification and follow-up",
    actor_id: str = "usr-test-staff-001",
    actor_name: str = "Intake Officer",
    client_surface: str = "api",
    idempotency_key: Optional[str] = None,
    correlation_id: Optional[str] = None,
    is_test: bool = True,
    source_channel: str = "web_form",
    owner_id: Optional[str] = None,
    display_id_override: Optional[str] = None,
    next_action_due: Optional[datetime] = None,
    commit: bool = True,
) -> Dict[str, Any]:
    """Creates a new enquiry with contact association, idempotency checking, and audit trail."""
    if not contact_name or not contact_name.strip():
        raise ValidationError("Contact name is required.")
    if not original_request or not original_request.strip():
        raise ValidationError("Original request statement is required.")

    corr_id = correlation_id or str(uuid.uuid4())

    # 1. Idempotency Check
    if idempotency_key:
        existing_key = await session.get(IdempotencyRecord, idempotency_key)
        if existing_key:
            return existing_key.response_json

    # 2. Get or create Contact
    contact = await get_or_create_contact(
        session,
        full_name=contact_name.strip(),
        phone=contact_phone.strip() if contact_phone else None,
        email=contact_email.strip() if contact_email else None,
        is_test=is_test,
    )

    # 3. Resolve Service
    is_alder = (await session.get(Organization, "org-alder-legal-001")) is not None
    service_id = None
    if service_code:
        srv_stmt = select(Service).where(Service.code == service_code)
        srv_res = await session.execute(srv_stmt)
        srv = srv_res.scalars().first()
        if not srv and is_alder and service_code == "CONSULT-IMM-01":
            srv_res = await session.execute(select(Service).where(Service.code == "SRV-CORP-01"))
            srv = srv_res.scalars().first()
        if srv:
            service_id = srv.id

    # 4. Generate sequential display ID
    count_stmt = select(func.count(Enquiry.id))
    count_res = await session.execute(count_stmt)
    next_num = (count_res.scalar() or 0) + 1
    display_prefix = "ALD-ENQ" if is_alder else ("TEST-ENQ" if is_test else "ENQ-2026")
    display_id = display_id_override or f"{display_prefix}-{next_num:04d}"

    enquiry = Enquiry(
        display_id=display_id,
        contact_id=contact.id,
        service_id=service_id,
        source_channel=source_channel,
        original_request=original_request.strip(),
        stage="new",
        priority=priority,
        owner_id=owner_id or actor_id,
        next_action=next_action,
        next_action_due=next_action_due,
        version=1,
        is_test=is_test,
    )
    session.add(enquiry)
    await session.flush()
    await session.refresh(enquiry)

    # Reload relationships for serialization
    enquiry = await get_enquiry_by_id(session, enquiry.id)
    response_data = serialize_enquiry(enquiry)

    # 5. Record Audit Event
    await record_audit_event(
        session=session,
        actor_id=actor_id,
        actor_name=actor_name,
        client_surface=client_surface,
        operation="create_enquiry",
        entity_type="enquiry",
        entity_id=enquiry.id,
        before_state=None,
        after_state=response_data,
        correlation_id=corr_id,
    )

    # 6. Save Idempotency Record
    if idempotency_key:
        idemp = IdempotencyRecord(
            key=idempotency_key,
            operation="create_enquiry",
            response_json=response_data,
        )
        session.add(idemp)

    if commit:
        await session.commit()
    else:
        await session.flush()
    return response_data


async def get_enquiry_by_id(session: AsyncSession, enquiry_id: str) -> Enquiry:
    """Finds enquiry by UUID or display_id."""
    stmt = (
        select(Enquiry)
        .options(
            selectinload(Enquiry.contact),
            selectinload(Enquiry.service),
            selectinload(Enquiry.owner),
        )
        .where(or_(Enquiry.id == enquiry_id, Enquiry.display_id == enquiry_id))
    )
    res = await session.execute(stmt)
    enquiry = res.scalars().first()
    if not enquiry:
        raise RecordNotFoundError(f"Enquiry '{enquiry_id}' not found.")
    return enquiry


async def get_enquiry(session: AsyncSession, enquiry_id: str) -> Dict[str, Any]:
    """Retrieves full serialized enquiry."""
    enquiry = await get_enquiry_by_id(session, enquiry_id)
    return serialize_enquiry(enquiry)


def enquiry_filters(stage=None, owner_id=None, search=None, priority=None, service_code=None, contact_id=None, view=None, current_user_id=None):
    filters = [Enquiry.archived_at.is_(None)]
    for value, column in ((stage, Enquiry.stage), (owner_id, Enquiry.owner_id),
                          (priority, Enquiry.priority), (contact_id, Enquiry.contact_id)):
        if value:
            filters.append(column == value)
    current_time = utcnow()
    if view == "mine" and current_user_id:
        filters.append(Enquiry.owner_id == current_user_id)
    elif view == "unassigned":
        filters.append(Enquiry.owner_id.is_(None))
    elif view == "overdue":
        filters.append((Enquiry.stage != "closed") & Enquiry.next_action_due.is_not(None) & (Enquiry.next_action_due < current_time))
    elif view == "needs_review":
        filters.append(Enquiry.stage.in_(["identity_review", "awaiting_info", "qualification_pending"]))
    if service_code:
        filters.append(Enquiry.service.has(Service.code == service_code))
    if search and search.strip():
        term = f"%{search.strip()}%"
        filters.append(or_(
            Enquiry.display_id.ilike(term), Enquiry.original_request.ilike(term),
            Enquiry.extracted_summary.ilike(term), Enquiry.next_action.ilike(term),
            Enquiry.contact.has(or_(Contact.full_name.ilike(term),
                                   Contact.primary_email.ilike(term), Contact.primary_phone.ilike(term))),
            Enquiry.service.has(or_(Service.code.ilike(term), Service.name.ilike(term))),
        ))
    return filters


async def count_enquiries(session: AsyncSession, **filters) -> int:
    return (await session.execute(select(func.count(Enquiry.id)).where(*enquiry_filters(**filters)))).scalar_one()


async def list_enquiries(
    session: AsyncSession,
    stage: Optional[str] = None,
    owner_id: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
    priority: Optional[str] = None,
    service_code: Optional[str] = None,
    contact_id: Optional[str] = None,
    view: Optional[str] = None,
    current_user_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Lists enquiries with stable pagination and shared search/count filters."""
    stmt = (select(Enquiry)
            .options(selectinload(Enquiry.contact), selectinload(Enquiry.service), selectinload(Enquiry.owner))
            .where(*enquiry_filters(stage=stage, owner_id=owner_id, search=search, priority=priority, service_code=service_code, contact_id=contact_id, view=view, current_user_id=current_user_id))
            .order_by(desc(Enquiry.created_at), Enquiry.id).limit(limit).offset(offset))
    res = await session.execute(stmt)
    return [serialize_enquiry(e) for e in res.scalars().all()]


async def list_services(session: AsyncSession) -> List[Dict[str, Any]]:
    res = await session.execute(select(Service).where(Service.is_active.is_(True)).order_by(Service.code))
    return [{"id": s.id, "code": s.code, "name": s.name, "fee": s.standard_fee, "currency": s.currency}
            for s in res.scalars().all()]


async def list_users(session: AsyncSession) -> List[Dict[str, Any]]:
    res = await session.execute(select(User).where(User.is_active.is_(True)).order_by(User.name, User.id))
    return [{"id": u.id, "name": u.name, "email": u.email, "role_id": u.role_id}
            for u in res.scalars().all()]


async def assign_enquiry_owner(
    session: AsyncSession,
    enquiry_id: str,
    owner_id: str,
    expected_version: int,
    actor_id: str,
    actor_name: str,
    client_surface: str,
    correlation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Assigns owner to enquiry with optimistic locking and audit logging."""
    corr_id = correlation_id or str(uuid.uuid4())
    enquiry = await get_enquiry_by_id(session, enquiry_id)
    if enquiry.archived_at:
        raise CrmServiceError("Archived enquiries cannot be changed")

    # Concurrency Lock Check
    if enquiry.version != expected_version:
        raise StaleUpdateError(
            f"Stale update detected. Expected version {expected_version}, but current version is {enquiry.version}."
        )

    # Validate Owner exists
    owner = await session.get(User, owner_id)
    if not owner:
        raise ValidationError(f"Owner user '{owner_id}' not found.")

    before_state = serialize_enquiry(enquiry)

    enquiry.owner_id = owner_id
    enquiry.version += 1
    await session.flush()
    enquiry = await get_enquiry_by_id(session, enquiry.id)

    after_state = serialize_enquiry(enquiry)

    await record_audit_event(
        session=session,
        actor_id=actor_id,
        actor_name=actor_name,
        client_surface=client_surface,
        operation="assign_owner",
        entity_type="enquiry",
        entity_id=enquiry.id,
        before_state=before_state,
        after_state=after_state,
        correlation_id=corr_id,
    )
    from apps.api.modules.asana_lifecycle import queue_lifecycle
    await queue_lifecycle(session, enquiry)
    await session.commit()
    return after_state


async def set_enquiry_next_action(
    session: AsyncSession,
    enquiry_id: str,
    next_action: str,
    expected_version: int,
    actor_id: str,
    actor_name: str,
    client_surface: str,
    correlation_id: Optional[str] = None,
    next_action_due: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Updates enquiry next action with optimistic locking and audit logging."""
    if not next_action or not next_action.strip():
        raise ValidationError("Next action text cannot be empty.")

    corr_id = correlation_id or str(uuid.uuid4())
    enquiry = await get_enquiry_by_id(session, enquiry_id)
    if enquiry.archived_at:
        raise CrmServiceError("Archived enquiries cannot be changed")

    if enquiry.version != expected_version:
        raise StaleUpdateError(
            f"Stale update detected. Expected version {expected_version}, but current version is {enquiry.version}."
        )

    if next_action_due and next_action_due.tzinfo is None:
        raise ValidationError("Next-action time must include a timezone.")
    if enquiry.stage in PIPELINE_STAGES and enquiry.stage not in {"new", "closed"}:
        if not (next_action_due or enquiry.next_action_due):
            raise ValidationError("Active enquiries require a next-action due date.")

    before_state = serialize_enquiry(enquiry)

    enquiry.next_action = next_action.strip()
    if next_action_due is not None:
        enquiry.next_action_due = next_action_due
    enquiry.version += 1
    await session.flush()
    enquiry = await get_enquiry_by_id(session, enquiry.id)

    after_state = serialize_enquiry(enquiry)

    await record_audit_event(
        session=session,
        actor_id=actor_id,
        actor_name=actor_name,
        client_surface=client_surface,
        operation="set_next_action",
        entity_type="enquiry",
        entity_id=enquiry.id,
        before_state=before_state,
        after_state=after_state,
        correlation_id=corr_id,
    )
    from apps.api.modules.asana_lifecycle import queue_lifecycle
    await queue_lifecycle(session, enquiry)
    await session.commit()
    return after_state


async def update_enquiry_stage(
    session: AsyncSession,
    enquiry_id: str,
    new_stage: str,
    expected_version: int,
    actor_id: str,
    actor_name: str,
    client_surface: str,
    correlation_id: Optional[str] = None,
    qualification_summary: Optional[str] = None,
    meeting_at: Optional[datetime] = None,
    meeting_outcome: Optional[str] = None,
    management_decision: Optional[str] = None,
    decision_outcome: Optional[str] = None,
    disposition: Optional[str] = None,
    closure_reason: Optional[str] = None,
    next_action: Optional[str] = None,
    next_action_due: Optional[datetime] = None,
    proposal_message: Optional[str] = None,
) -> Dict[str, Any]:
    """Updates enquiry stage with state machine validation and optimistic locking."""
    if new_stage not in ALLOWED_STAGES:
        raise ValidationError(f"Invalid stage '{new_stage}'. Allowed stages: {ALLOWED_STAGES}")
    if proposal_message is not None and (new_stage != "decision_engagement" or decision_outcome != "approved"):
        raise ValidationError("A proposal message requires an approved management decision.")

    corr_id = correlation_id or str(uuid.uuid4())
    enquiry = await get_enquiry_by_id(session, enquiry_id)
    if enquiry.archived_at:
        raise CrmServiceError("Archived enquiries cannot be changed")

    if enquiry.version != expected_version:
        raise StaleUpdateError(
            f"Stale update detected. Expected version {expected_version}, but current version is {enquiry.version}."
        )

    # Older P01 stages remain readable and writable until their records are
    # deliberately migrated. New pipeline stages follow an explicit path.
    if enquiry.stage == "closed":
        raise ValidationError("Closed enquiries require a reviewed reopen operation.")
    if new_stage == "new" and enquiry.stage != "new":
        raise ValidationError("An active enquiry cannot return to the new stage.")
    if new_stage in LEGACY_STAGES and enquiry.stage in PIPELINE_STAGES and enquiry.stage != "new":
        raise ValidationError("The new intake pipeline cannot return to a legacy stage.")
    if qualification_summary is not None and new_stage not in {"qualification_pending", "qualified_ready_for_meeting"}:
        raise ValidationError("Qualification details belong in the qualification stages.")
    if meeting_at is not None and new_stage != "meeting_booked":
        raise ValidationError("Meeting time belongs in the booked stage.")
    if meeting_outcome is not None and new_stage != "meeting_completed":
        raise ValidationError("Meeting outcome belongs in the completed stage.")
    if (management_decision is not None or decision_outcome is not None) and new_stage != "decision_engagement":
        raise ValidationError("Management decisions belong in the decision stage.")
    if (disposition is not None or closure_reason is not None) and new_stage != "closed":
        raise ValidationError("Closure details belong in the closed stage.")
    if new_stage in PIPELINE_STAGES and new_stage != "new" and new_stage != enquiry.stage:
        allowed = STAGE_TRANSITIONS.get(enquiry.stage, set())
        if new_stage == "closed" and disposition in {"closed_unqualified", "withdrawn"}:
            allowed = allowed | {"closed"}
        if new_stage not in allowed:
            raise ValidationError(f"Cannot move from '{enquiry.stage}' to '{new_stage}'.")
    if new_stage == "qualified_ready_for_meeting" and not (qualification_summary or enquiry.qualification_summary):
        raise ValidationError("A qualification summary is required before offering a meeting.")
    if new_stage == "meeting_booked" and not (meeting_at or enquiry.meeting_at):
        raise ValidationError("A meeting date and time are required.")
    if new_stage == "meeting_completed" and not (meeting_outcome or enquiry.meeting_outcome):
        raise ValidationError("The meeting professional must record an outcome.")
    if new_stage == "decision_engagement":
        actor = await session.get(User, actor_id)
        role = await session.get(Role, actor.role_id) if actor else None
        if not role or "proposals:approve" not in (role.permissions or []):
            raise PermissionDeniedError("Management approval is required for the engagement decision.")
        if not (management_decision or enquiry.management_decision):
            raise ValidationError("The management decision must be recorded.")
        if decision_outcome not in {"approved", "declined", "more_information"}:
            raise ValidationError("An approved, declined or more-information decision is required.")
    if new_stage == "closed":
        if disposition not in {"converted", "closed_unqualified", "withdrawn"}:
            raise ValidationError("A closure disposition is required.")
        if not closure_reason or not closure_reason.strip():
            raise ValidationError("A closure reason is required.")
        if disposition == "converted" and (enquiry.stage != "decision_engagement" or enquiry.decision_outcome != "approved"):
            raise ValidationError("Conversion requires a recorded approved management decision.")
    if meeting_at and meeting_at.tzinfo is None:
        raise ValidationError("Meeting time must include a timezone.")
    if next_action_due and next_action_due.tzinfo is None:
        raise ValidationError("Next-action time must include a timezone.")
    if new_stage in PIPELINE_STAGES and new_stage not in {"new", "closed"}:
        if not (next_action or enquiry.next_action) or not (next_action_due or enquiry.next_action_due):
            raise ValidationError("Active enquiries require a next action and due date.")

    before_state = serialize_enquiry(enquiry)

    enquiry.stage = new_stage
    if qualification_summary is not None:
        enquiry.qualification_summary = qualification_summary.strip()
    if meeting_at is not None:
        enquiry.meeting_at = meeting_at
    if meeting_outcome is not None:
        enquiry.meeting_outcome = meeting_outcome.strip()
    if management_decision is not None:
        enquiry.management_decision = management_decision.strip()
    if decision_outcome is not None:
        enquiry.decision_outcome = decision_outcome
    if next_action is not None:
        enquiry.next_action = next_action.strip()
    if next_action_due is not None:
        enquiry.next_action_due = next_action_due
    if new_stage == "qualified_ready_for_meeting" and not enquiry.qualified_at:
        enquiry.qualified_at = utcnow()
    if new_stage == "meeting_completed" and not enquiry.meeting_completed_at:
        enquiry.meeting_completed_at = utcnow()
    if new_stage == "closed":
        enquiry.disposition = disposition
        enquiry.closure_reason = closure_reason.strip()
        enquiry.closed_at = utcnow()
        enquiry.next_action = None
        enquiry.next_action_due = None
    enquiry.version += 1
    await session.flush()
    enquiry = await get_enquiry_by_id(session, enquiry.id)

    after_state = serialize_enquiry(enquiry)
    if proposal_message is not None:
        from apps.api.core.config import load_settings
        from apps.api.modules.proposal_notifications import queue_proposal_notification
        await queue_proposal_notification(session, load_settings(), enquiry, actor_id, proposal_message)

    await record_audit_event(
        session=session,
        actor_id=actor_id,
        actor_name=actor_name,
        client_surface=client_surface,
        operation="update_stage",
        entity_type="enquiry",
        entity_id=enquiry.id,
        before_state=before_state,
        after_state=after_state,
        correlation_id=corr_id,
    )
    from apps.api.modules.asana_lifecycle import queue_lifecycle
    await queue_lifecycle(session, enquiry)
    await session.commit()
    return after_state


async def get_audit_trail(session: AsyncSession, entity_id: str) -> List[Dict[str, Any]]:
    """Returns chronological audit events for an entity."""
    stmt = (
        select(AuditEvent)
        .where(or_(AuditEvent.entity_id == entity_id, AuditEvent.entity_id.in_(
            select(Enquiry.id).where(Enquiry.display_id == entity_id)
        )))
        .order_by(AuditEvent.timestamp.asc())
    )
    res = await session.execute(stmt)
    audits = res.scalars().all()
    return [serialize_audit(a) for a in audits]


async def record_contact_attempt(
    session: AsyncSession, enquiry_id: str, expected_version: int, actor_id: str,
    actor_name: str, channel: str, outcome: str, next_action: str,
    next_action_due: datetime, note: Optional[str] = None,
    client_surface: str = "ui", correlation_id: Optional[str] = None,
) -> Dict[str, Any]:
    if channel not in {"phone", "email", "whatsapp", "in_person"}:
        raise ValidationError("Unsupported contact channel.")
    if outcome not in {"reached", "no_answer", "invalid_contact"}:
        raise ValidationError("Unsupported contact outcome.")
    if not next_action or not next_action.strip() or not next_action_due or next_action_due.tzinfo is None:
        raise ValidationError("A next action with a timezone-aware due date is required.")
    enquiry = await get_enquiry_by_id(session, enquiry_id)
    if enquiry.archived_at:
        raise CrmServiceError("Archived enquiries cannot be changed")
    if enquiry.version != expected_version:
        raise StaleUpdateError(
            f"Stale update detected. Expected version {expected_version}, but current version is {enquiry.version}."
        )
    if enquiry.stage == "closed":
        raise ValidationError("Closed enquiries cannot receive contact attempts.")
    actor = await session.get(User, actor_id)
    if not actor or not actor.is_active:
        raise PermissionDeniedError("An active staff account is required.")
    before = serialize_enquiry(enquiry)
    attempt = ContactAttempt(enquiry_id=enquiry.id, actor_id=actor_id, channel=channel,
                             outcome=outcome, note=(note or "").strip() or None)
    session.add(attempt)
    if outcome == "reached" and not enquiry.first_contact_at:
        enquiry.first_contact_at = attempt.happened_at or utcnow()
    if enquiry.stage == "new":
        enquiry.stage = "contact_in_progress"
    enquiry.next_action = next_action.strip()
    enquiry.next_action_due = next_action_due
    enquiry.version += 1
    await session.flush()
    enquiry = await get_enquiry_by_id(session, enquiry.id)
    after = serialize_enquiry(enquiry)
    await record_audit_event(session, actor_id, actor_name, client_surface, "record_contact_attempt",
                             "enquiry", enquiry.id, before, after, correlation_id or str(uuid.uuid4()))
    from apps.api.modules.asana_lifecycle import queue_lifecycle
    await queue_lifecycle(session, enquiry)
    await session.commit()
    return after


async def list_contact_attempts(session: AsyncSession, enquiry_id: str) -> List[Dict[str, Any]]:
    enquiry = await get_enquiry_by_id(session, enquiry_id)
    if enquiry.archived_at:
        raise CrmServiceError("Archived enquiries cannot be changed")
    rows = (await session.execute(select(ContactAttempt).where(ContactAttempt.enquiry_id == enquiry.id)
                                  .order_by(ContactAttempt.happened_at.desc(), ContactAttempt.id))).scalars().all()
    return [{"id": a.id, "channel": a.channel, "outcome": a.outcome, "note": a.note,
             "actor_id": a.actor_id, "happened_at": a.happened_at.isoformat() if a.happened_at else None}
            for a in rows]


async def intake_metrics(session: AsyncSession, *, is_test: bool = False) -> Dict[str, Any]:
    """Counts unique CRM enquiries in one cohort; never uses Asana task counts."""
    current = utcnow()
    contactable = or_(Contact.primary_phone.is_not(None), Contact.primary_email.is_not(None))
    flags = {
        "active": Enquiry.stage != "closed",
        "closed": Enquiry.stage == "closed",
        "new": Enquiry.stage == "new",
        "unowned": Enquiry.owner_id.is_(None),
        "overdue": (Enquiry.stage != "closed") & Enquiry.next_action_due.is_not(None) & (Enquiry.next_action_due < current),
        "contactable": contactable,
        "contacted": Enquiry.first_contact_at.is_not(None),
        "assessed": or_(Enquiry.qualified_at.is_not(None), Enquiry.disposition == "closed_unqualified"),
        "qualified": Enquiry.qualified_at.is_not(None),
        "booked": Enquiry.meeting_at.is_not(None),
        "held": Enquiry.meeting_completed_at.is_not(None),
        "converted": Enquiry.disposition == "converted",
    }
    columns = [func.count(Enquiry.id).label("total")]
    columns += [func.sum(case((condition, 1), else_=0)).label(name) for name, condition in flags.items()]
    row = (await session.execute(select(*columns).outerjoin(Contact, Enquiry.contact_id == Contact.id)
                                 .where(Enquiry.is_test == is_test, Enquiry.archived_at.is_(None)))).one()
    counts = {key: int(value or 0) for key, value in row._mapping.items()}
    def rate(numerator: str, denominator: str) -> float | None:
        return round(counts[numerator] / counts[denominator], 4) if counts[denominator] else None
    return {"cohort": "synthetic" if is_test else "live", "counts": counts,
            "rates": {"contact": rate("contacted", "contactable"),
                      "qualification": rate("qualified", "assessed"),
                      "booking": rate("booked", "qualified"),
                      "attendance": rate("held", "booked"),
                      "conversion": rate("converted", "qualified")}}
