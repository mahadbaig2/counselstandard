"""
Counsel Standard Relational Database Models (SQLAlchemy Declarative)
Canonical schemas for Users, Roles, Contacts, Enquiries, Services, and Audit Events.
"""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, Index, text
from sqlalchemy.orm import relationship

from apps.api.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(String(64), primary_key=True)
    name = Column(String(255), nullable=False)
    jurisdiction = Column(String(10), default="PK")
    currency = Column(String(10), default="PKR")
    is_test = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    timezone = Column(String(100), nullable=False, default="UTC", server_default="UTC")
    locale = Column(String(35), nullable=False, default="en", server_default="en")
    settings_version = Column(Integer, nullable=False, default=1, server_default="1")
    suspended_at = Column(DateTime(timezone=True), nullable=True)
    country = Column(String(2), nullable=True)
    business_hours = Column(JSON, nullable=False, default=dict, server_default="{}")
    default_assignee = Column(String(64), ForeignKey("users.id"), nullable=True)
    auto_ack_enabled = Column(Boolean, nullable=False, default=False, server_default="false")
    auto_ack_template_id = Column(String(36), nullable=True)


class FirmSettingsAudit(Base):
    __tablename__ = "firm_settings_audit"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False, index=True)
    actor_id = Column(String(64), nullable=False)
    before_state = Column(JSON, nullable=False)
    after_state = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class Role(Base):
    __tablename__ = "roles"

    id = Column(String(64), primary_key=True)  # e.g. "role-management", "role-intake"
    name = Column(String(100), nullable=False)
    permissions = Column(JSON, default=list)  # list of permission strings e.g. ["enquiries:read", "enquiries:write"]


class User(Base):
    __tablename__ = "users"

    id = Column(String(64), primary_key=True)
    name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    role_id = Column(String(64), ForeignKey("roles.id"), nullable=False)
    is_active = Column(Boolean, default=True)
    is_test = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    role = relationship("Role")


class FirmMembership(Base):
    __tablename__ = "firm_memberships"

    user_id = Column(String(64), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    organization_id = Column(String(64), ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True, index=True)
    role_id = Column(String(64), ForeignKey("roles.id"), nullable=False)
    email_notifications = Column(Boolean, nullable=False, default=False, server_default="false")
    notification_email = Column(String(255), nullable=True)


class FirmRegistration(Base):
    __tablename__ = "firm_registrations"

    user_id = Column(String(64), ForeignKey("users.id"), primary_key=True)
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False, unique=True)
    acknowledgement_version = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class StaffAccount(Base):
    """Private, administrator-owned binding shared by the web API and MCP."""
    __tablename__ = "staff_accounts"

    user_id = Column(String(64), ForeignKey("users.id"), primary_key=True)
    auth_user_id = Column(String(36), unique=True, nullable=False)
    normalized_email = Column(String(255), unique=True, nullable=False)
    request_key = Column(String(128), unique=True, nullable=True)
    status = Column(String(20), nullable=False, default="pending")
    delivery = Column(String(20), nullable=True)
    last_error = Column(String(255), nullable=True)
    provisioning_until = Column(DateTime(timezone=True), nullable=True)
    timezone = Column(String(100), nullable=False, default="Asia/Karachi")
    onboarded_at = Column(DateTime(timezone=True), nullable=True)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Contact(Base):
    __tablename__ = "contacts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    display_id = Column(String(64), unique=True, nullable=False, index=True)  # e.g. "TEST-CON-0001"
    full_name = Column(String(255), nullable=False, index=True)
    primary_phone = Column(String(50), nullable=True, index=True)
    primary_email = Column(String(255), nullable=True, index=True)
    preferred_language = Column(String(10), default="en")
    relationship_type = Column(String(50), default="prospect")  # prospect, client, partner
    is_test = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    channels = relationship("ContactChannel", back_populates="contact", cascade="all, delete-orphan")
    enquiries = relationship("Enquiry", back_populates="contact")


class ContactChannel(Base):
    __tablename__ = "contact_channels"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    contact_id = Column(String(36), ForeignKey("contacts.id"), nullable=False)
    channel_type = Column(String(50), nullable=False)  # phone, email, whatsapp
    value = Column(String(255), nullable=False, index=True)
    is_primary = Column(Boolean, default=False)

    contact = relationship("Contact", back_populates="channels")


class Service(Base):
    __tablename__ = "services"

    id = Column(String(64), primary_key=True)
    code = Column(String(50), unique=True, nullable=False)  # e.g. "CONSULT-01"
    name = Column(String(255), nullable=False)
    category = Column(String(100), default="legal_consultation")
    standard_fee = Column(Integer, default=0)
    currency = Column(String(10), default="PKR")
    is_active = Column(Boolean, default=True)
    is_test = Column(Boolean, default=False)


class Enquiry(Base):
    __tablename__ = "enquiries"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    display_id = Column(String(64), unique=True, nullable=False, index=True)  # e.g. "TEST-ENQ-0001"
    contact_id = Column(String(36), ForeignKey("contacts.id"), nullable=False)
    service_id = Column(String(64), ForeignKey("services.id"), nullable=True)
    source_channel = Column(String(50), default="web_form")  # web_form, whatsapp, staff_entry, ai_client, asana_form
    original_request = Column(Text, nullable=False)
    extracted_summary = Column(Text, nullable=True)
    confirmed_facts = Column(JSON, default=dict)  # structured facts confirmed by staff
    stage = Column(String(50), default="new", nullable=False, index=True)  # new, identity_review, awaiting_info, assessment, meeting_requested
    disposition = Column(String(30), nullable=True)  # converted, closed_unqualified, withdrawn
    closure_reason = Column(Text, nullable=True)
    qualification_summary = Column(Text, nullable=True)
    meeting_at = Column(DateTime(timezone=True), nullable=True)
    meeting_outcome = Column(Text, nullable=True)
    management_decision = Column(Text, nullable=True)
    decision_outcome = Column(String(20), nullable=True)  # approved, declined, more_information
    first_contact_at = Column(DateTime(timezone=True), nullable=True)
    qualified_at = Column(DateTime(timezone=True), nullable=True)
    meeting_completed_at = Column(DateTime(timezone=True), nullable=True)
    closed_at = Column(DateTime(timezone=True), nullable=True)
    priority = Column(String(20), default="medium")  # low, medium, high, urgent
    owner_id = Column(String(64), ForeignKey("users.id"), nullable=True)
    next_action = Column(String(255), nullable=True)
    next_action_due = Column(DateTime(timezone=True), nullable=True)
    version = Column(Integer, default=1, nullable=False)  # Optimistic concurrency lock
    archived_at = Column(DateTime(timezone=True), nullable=True)
    is_test = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    contact = relationship("Contact", back_populates="enquiries")
    service = relationship("Service")
    owner = relationship("User")


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    actor_id = Column(String(64), nullable=False)
    actor_name = Column(String(255), nullable=False)
    client_surface = Column(String(50), nullable=False)  # ui, api, claude_mcp, chatgpt_mcp
    operation = Column(String(100), nullable=False)  # create_enquiry, assign_owner, set_next_action, etc.
    entity_type = Column(String(50), nullable=False)  # enquiry, contact
    entity_id = Column(String(64), nullable=False, index=True)
    before_state = Column(JSON, nullable=True)
    after_state = Column(JSON, nullable=True)
    correlation_id = Column(String(64), nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), default=utcnow, index=True)


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"

    key = Column(String(128), primary_key=True)
    operation = Column(String(100), nullable=False)
    response_json = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class ProviderEvent(Base):
    """Verified, compact incoming provider event; processed separately from HTTP receipt."""
    __tablename__ = "provider_events"
    __table_args__ = (UniqueConstraint("provider", "event_key", name="uq_provider_event_key"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    provider = Column(String(30), nullable=False)
    event_key = Column(String(160), nullable=False)
    resource_id = Column(String(100), nullable=False)
    project_id = Column(String(100), nullable=True)
    payload = Column(JSON, nullable=False)
    state = Column(String(24), nullable=False, default="pending")
    attempts = Column(Integer, nullable=False, default=0)
    claimed_at = Column(DateTime(timezone=True), nullable=True)
    next_attempt_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    processed_at = Column(DateTime(timezone=True), nullable=True)


class ProviderLink(Base):
    __tablename__ = "provider_links"
    __table_args__ = (
        UniqueConstraint("provider", "resource_type", "external_id", name="uq_provider_external_id"),
        UniqueConstraint("enquiry_id", "provider", "resource_type", name="uq_enquiry_provider_resource"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    enquiry_id = Column(String(36), ForeignKey("enquiries.id"), nullable=False, index=True)
    provider = Column(String(30), nullable=False)
    resource_type = Column(String(30), nullable=False)
    external_id = Column(String(150), nullable=False)
    web_url = Column(Text, nullable=True)
    snapshot = Column(JSON, nullable=False, default=dict)
    sync_state = Column(String(24), nullable=False, default="pending")
    last_error = Column(String(500), nullable=True)
    last_synced_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class ProviderJob(Base):
    __tablename__ = "provider_jobs"
    __table_args__ = (UniqueConstraint("job_key", name="uq_provider_job_key"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    job_key = Column(String(160), nullable=False)
    provider = Column(String(30), nullable=False)
    operation = Column(String(50), nullable=False)
    enquiry_id = Column(String(36), ForeignKey("enquiries.id"), nullable=False, index=True)
    payload = Column(JSON, nullable=False, default=dict)
    state = Column(String(24), nullable=False, default="pending")
    attempts = Column(Integer, nullable=False, default=0)
    claimed_at = Column(DateTime(timezone=True), nullable=True)
    next_attempt_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class ProviderWebhook(Base):
    """Private Asana webhook handshake secret; never exposed through the Data API."""
    __tablename__ = "provider_webhooks"

    provider = Column(String(30), primary_key=True)
    project_id = Column(String(100), primary_key=True)
    secret = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class EnquiryDocument(Base):
    __tablename__ = "enquiry_documents"
    __table_args__ = (UniqueConstraint("source_provider", "source_id", name="uq_document_source"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    enquiry_id = Column(String(36), ForeignKey("enquiries.id"), nullable=False, index=True)
    source_provider = Column(String(30), nullable=False)
    source_id = Column(String(150), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_size_bytes = Column(Integer, default=0, nullable=False)
    mime_type = Column(String(100), default="application/pdf", nullable=False)
    sha256 = Column(String(64), nullable=True)
    sharepoint_drive_id = Column(String(200), nullable=True)
    sharepoint_item_id = Column(String(200), nullable=True)
    sharepoint_web_url = Column(Text, nullable=True)
    state = Column(String(24), nullable=False, default="received")
    extraction_state = Column(String(24), nullable=False, default="ready")
    filing_state = Column(String(24), nullable=False, default="waiting")
    report_state = Column(String(24), nullable=False, default="ready")
    extracted_text = Column(Text, nullable=True)
    assessment_text = Column(Text, nullable=True)
    report_text = Column(Text, nullable=True)
    pages_data = Column(JSON, nullable=True, default=list)
    last_error = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class ContactAttempt(Base):
    __tablename__ = "contact_attempts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    enquiry_id = Column(String(36), ForeignKey("enquiries.id"), nullable=False, index=True)
    actor_id = Column(String(64), ForeignKey("users.id"), nullable=False)
    channel = Column(String(30), nullable=False)
    outcome = Column(String(30), nullable=False)
    note = Column(Text, nullable=True)
    happened_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class Conversation(Base):
    """One WhatsApp thread per business number and sender."""
    __tablename__ = "conversations"
    __table_args__ = (Index("uq_conversation_whatsapp_active", "phone_number_id", "wa_id", unique=True,
        postgresql_where=text("archived_at IS NULL"), sqlite_where=text("archived_at IS NULL")),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    contact_id = Column(String(36), ForeignKey("contacts.id"), nullable=True, index=True)
    enquiry_id = Column(String(36), ForeignKey("enquiries.id"), nullable=True, index=True)
    phone_number_id = Column(String(100), nullable=False)
    wa_id = Column(String(50), nullable=False)
    archived_at = Column(DateTime(timezone=True), nullable=True)
    intake_data = Column(JSON, nullable=False, default=dict)
    status = Column(String(24), nullable=False, default="open")
    assigned_user_id = Column(String(64), ForeignKey("users.id"), nullable=True)
    is_test = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class ConversationRead(Base):
    """Per-staff inbox cursor; viewing a thread never marks it read for colleagues."""
    __tablename__ = "conversation_reads"
    conversation_id = Column(String(36), ForeignKey("conversations.id"), primary_key=True)
    user_id = Column(String(64), ForeignKey("users.id"), primary_key=True)
    read_at = Column(DateTime(timezone=True), nullable=False)


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"
    __table_args__ = (UniqueConstraint("provider_message_id", name="uq_conversation_provider_message"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    conversation_id = Column(String(36), ForeignKey("conversations.id"), nullable=False, index=True)
    provider_message_id = Column(String(160), nullable=True)
    direction = Column(String(12), nullable=False)
    kind = Column(String(24), nullable=False, default="text")
    body = Column(Text, nullable=True)
    state = Column(String(24), nullable=False, default="received")
    actor_id = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    sent_at = Column(DateTime(timezone=True), nullable=True)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    __table_args__ = (UniqueConstraint("source_event_id", name="uq_agent_run_source_event"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    source_event_id = Column(String(36), ForeignKey("provider_events.id"), nullable=False)
    conversation_id = Column(String(36), ForeignKey("conversations.id"), nullable=False, index=True)
    enquiry_id = Column(String(36), ForeignKey("enquiries.id"), nullable=True)
    specialist = Column(String(32), nullable=False)
    state = Column(String(24), nullable=False, default="pending")
    summary = Column(Text, nullable=True)
    last_error = Column(String(500), nullable=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class AgentApproval(Base):
    __tablename__ = "agent_approvals"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id = Column(String(36), ForeignKey("agent_runs.id"), nullable=False, index=True)
    conversation_id = Column(String(36), ForeignKey("conversations.id"), nullable=False, index=True)
    kind = Column(String(32), nullable=False)
    draft = Column(Text, nullable=False)
    state = Column(String(24), nullable=False, default="pending")
    requested_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    decided_by = Column(String(64), ForeignKey("users.id"), nullable=True)
    decided_at = Column(DateTime(timezone=True), nullable=True)
    decision_note = Column(Text, nullable=True)


class ApprovedKnowledge(Base):
    """SharePoint-sourced text that management must explicitly approve."""
    __tablename__ = "approved_knowledge"
    __table_args__ = (UniqueConstraint("source_path", name="uq_approved_knowledge_path"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String(255), nullable=False)
    source_path = Column(String(1024), nullable=False)
    content = Column(Text, nullable=False)
    content_sha256 = Column(String(64), nullable=False)
    review_metadata = Column(JSON, nullable=False, default=dict)
    state = Column(String(24), nullable=False, default="draft")
    approved_by = Column(String(64), ForeignKey("users.id"), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    synced_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class PushSubscription(Base):
    __tablename__ = "push_subscriptions"
    id = Column(String(64), primary_key=True)
    user_id = Column(String(64), ForeignKey("users.id"), nullable=False)
    subscription = Column(JSON, nullable=False)
    last_checked_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
