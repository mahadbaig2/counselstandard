"""Tenant-owned CRM records served only through the workspace API."""

import uuid

from sqlalchemy import Boolean, Column, Date, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, JSON, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import deferred

from apps.api.db.models import utcnow
from apps.api.db.session import Base


class WorkspaceOrganisation(Base):
    __tablename__ = "workspace_organisations"
    __table_args__ = (UniqueConstraint("organization_id", "id"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    name = Column(String(255), nullable=False)
    registration_number = Column(String(100))
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceContact(Base):
    __tablename__ = "workspace_contacts"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        ForeignKeyConstraint(["organization_id", "organisation_id"], ["workspace_organisations.organization_id", "workspace_organisations.id"]),
        ForeignKeyConstraint(["organization_id", "merged_into_id"], ["workspace_contacts.organization_id", "workspace_contacts.id"]),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    version = Column(Integer, nullable=False, default=1)
    full_name = Column(String(255), nullable=False)
    email = Column(String(255))
    phone = Column(String(50))
    organisation_id = Column(String(36))
    preferred_channel = Column(String(30))
    consent_whatsapp = Column(Boolean, nullable=False, default=False)
    consent_email = Column(Boolean, nullable=False, default=False)
    consent_updated_at = Column(DateTime(timezone=True))
    opted_out_at = Column(DateTime(timezone=True))
    normalized_email = Column(String(255))
    normalized_phone = Column(String(50))
    merged_into_id = Column(String(36))
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceContactMergeProposal(Base):
    __tablename__ = "workspace_contact_merge_proposals"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "survivor_id"], ["workspace_contacts.organization_id", "workspace_contacts.id"]),
        ForeignKeyConstraint(["organization_id", "merged_id"], ["workspace_contacts.organization_id", "workspace_contacts.id"]),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    survivor_id = Column(String(36), nullable=False)
    merged_id = Column(String(36), nullable=False)
    survivor_version = Column(Integer, nullable=False)
    merged_version = Column(Integer, nullable=False)
    status = Column(String(20), nullable=False, default="pending")
    created_by = Column(String(64), ForeignKey("users.id"), nullable=False)
    reviewed_by = Column(String(64), ForeignKey("users.id"))
    reviewed_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceEnquiry(Base):
    __tablename__ = "workspace_enquiries"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "contact_id"], ["workspace_contacts.organization_id", "workspace_contacts.id"]),
        ForeignKeyConstraint(["organization_id", "service_id"], ["workspace_services.organization_id", "workspace_services.id"]),
        UniqueConstraint("organization_id", "request_key"),
        UniqueConstraint("organization_id", "website_submission_id"),
        UniqueConstraint("organization_id", "id"),
        Index("ix_workspace_enquiries_firm_created", "organization_id", "created_at"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    contact_id = Column(String(36), nullable=False)
    original_request = Column(Text, nullable=False)
    source_channel = Column(String(50), nullable=False, default="staff_entry")
    website_submission_id = Column(String(100))
    website_source_url = Column(String(2048))
    website_consent_text = Column(Text)
    stage = Column(String(40), nullable=False, default="new")
    next_action = Column(String(255))
    assigned_user_id = Column(String(64), ForeignKey("users.id"))
    due_at = Column(DateTime(timezone=True))
    service_id = Column(String(36))
    priority = Column(String(20), nullable=False, default="normal")
    blocker = Column(Text)
    awaiting_client = Column(Boolean, nullable=False, default=False)
    first_response_at = Column(DateTime(timezone=True))
    version = Column(Integer, nullable=False, default=1)
    request_key = Column(String(128), nullable=False)
    request_hash = Column(String(64), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceCrmAudit(Base):
    __tablename__ = "workspace_crm_audit"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False, index=True)
    entity_id = Column(String(36), nullable=False)
    actor_id = Column(String(64), ForeignKey("users.id"), nullable=False)
    action = Column(String(50), nullable=False)
    changes = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceInvitation(Base):
    __tablename__ = "workspace_invitations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False, index=True)
    created_by = Column(String(64), ForeignKey("users.id"), nullable=False)
    email = Column(String(255), nullable=False)
    role_id = Column(String(64), ForeignKey("roles.id"), nullable=False)
    token_digest = Column(String(64), nullable=False, unique=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True))
    accepted_at = Column(DateTime(timezone=True))
    accepted_by = Column(String(64), ForeignKey("users.id"))


class WorkspaceMatter(Base):
    __tablename__ = "workspace_matters"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "enquiry_id"], ["workspace_enquiries.organization_id", "workspace_enquiries.id"]),
        UniqueConstraint("organization_id", "enquiry_id"),
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "reference"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), nullable=False)
    enquiry_id = Column(String(36), nullable=False)
    responsible_user_id = Column(String(64), ForeignKey("users.id"), nullable=False)
    reference = Column(String(255), nullable=False)
    evidence_reference = Column(String(255))
    handoff_note = Column(Text)
    status = Column(String(40), nullable=False, default="pending_review")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceMatterEvidence(Base):
    __tablename__ = "workspace_matter_evidence"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "matter_id"], ["workspace_matters.organization_id", "workspace_matters.id"]),
        ForeignKeyConstraint(["organization_id", "document_id"], ["workspace_documents.organization_id", "workspace_documents.id"]),
    )

    organization_id = Column(String(64), primary_key=True)
    matter_id = Column(String(36), primary_key=True)
    document_id = Column(String(36), primary_key=True)
    added_by = Column(String(64), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceWebsiteIntake(Base):
    __tablename__ = "workspace_website_intake"

    organization_id = Column(String(64), ForeignKey("organizations.id"), primary_key=True)
    token_digest = Column(String(64), nullable=False)
    consent_text = Column(Text, nullable=False)
    version = Column(Integer, nullable=False)
    enabled = Column(Boolean, nullable=False)
    assigned_user_id = Column(String(64), ForeignKey("users.id"))


class WorkspaceKnowledge(Base):
    __tablename__ = "workspace_knowledge"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "supersedes_id"),
        ForeignKeyConstraint(["organization_id", "supersedes_id"], ["workspace_knowledge.organization_id", "workspace_knowledge.id"]),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    title = Column(String(255), nullable=False)
    category = Column(String(40), nullable=False)
    source_reference = Column(String(255), nullable=False)
    body = Column(Text, nullable=False)
    version = Column(Integer, nullable=False)
    supersedes_id = Column(String(36))
    created_by = Column(String(64), ForeignKey("users.id"), nullable=False)
    reviewed_by = Column(String(64), ForeignKey("users.id"))
    effective_on = Column(Date)
    review_due_on = Column(Date)
    state = Column(String(20), nullable=False, default="draft")


class WorkspaceDocument(Base):
    __tablename__ = "workspace_documents"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        ForeignKeyConstraint(["organization_id", "contact_id"], ["workspace_contacts.organization_id", "workspace_contacts.id"]),
        ForeignKeyConstraint(["organization_id", "enquiry_id"], ["workspace_enquiries.organization_id", "workspace_enquiries.id"]),
        ForeignKeyConstraint(["organization_id", "matter_id"], ["workspace_matters.organization_id", "workspace_matters.id"]),
        ForeignKeyConstraint(["organization_id", "supersedes_id"], ["workspace_documents.organization_id", "workspace_documents.id"]),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    filename = Column(String(255), nullable=False)
    mime_type = Column(String(100), nullable=False, default="text/plain")
    original = deferred(Column(LargeBinary, nullable=False))
    sha256 = Column(String(64), nullable=False)
    uploaded_by = Column(String(64), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    access_category = Column(String(20), nullable=False)
    version = Column(Integer, nullable=False, default=1)
    supersedes_id = Column(String(36))
    scan_status = Column(String(20), nullable=False, default="pending")
    contact_id = Column(String(36))
    enquiry_id = Column(String(36))
    matter_id = Column(String(36))


class WorkspaceAlert(Base):
    __tablename__ = "workspace_alerts"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        ForeignKeyConstraint(["organization_id", "enquiry_id"], ["workspace_enquiries.organization_id", "workspace_enquiries.id"]),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), nullable=False)
    enquiry_id = Column(String(36), nullable=True)
    recipient_id = Column(String(64), ForeignKey("users.id"))
    kind = Column(String(40), nullable=False)
    detail = Column(String(500))
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceAlertReceipt(Base):
    __tablename__ = "workspace_alert_receipts"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "alert_id"], ["workspace_alerts.organization_id", "workspace_alerts.id"]),
    )

    organization_id = Column(String(64), primary_key=True)
    alert_id = Column(String(36), primary_key=True)
    user_id = Column(String(64), ForeignKey("users.id"), primary_key=True)


class WorkspaceFollowupDraft(Base):
    __tablename__ = "workspace_followup_drafts"
    __table_args__ = (
        ForeignKeyConstraint(["organization_id", "enquiry_id"], ["workspace_enquiries.organization_id", "workspace_enquiries.id"]),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), nullable=False)
    enquiry_id = Column(String(36), nullable=False)
    enquiry_version = Column(Integer, nullable=False)
    body = Column(Text, nullable=False)
    created_by = Column(String(64), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    reviewed_by = Column(String(64), ForeignKey("users.id"))
    reviewed_at = Column(DateTime(timezone=True))
    decision = Column(String(20), nullable=False, default="pending")


class WorkspaceAiSettings(Base):
    __tablename__ = "workspace_ai_settings"

    organization_id = Column(String(64), ForeignKey("organizations.id"), primary_key=True)
    enabled = Column(Boolean, nullable=False)
    ai_monthly_budget = Column(Integer, nullable=False, default=1000)


class WorkspaceDocumentText(Base):
    __tablename__ = "workspace_document_text"
    __table_args__ = (
        UniqueConstraint("organization_id", "document_id", "source"),
        ForeignKeyConstraint(["organization_id", "document_id"], ["workspace_documents.organization_id", "workspace_documents.id"]),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    document_id = Column(String(36), nullable=False)
    source = Column(String(20), nullable=False)
    text = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceKnowledgeChunk(Base):
    __tablename__ = "workspace_knowledge_chunks"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    source_type = Column(String(20), nullable=False)
    source_id = Column(String(36), nullable=False)
    version = Column(Integer, nullable=False, default=1)
    chunk_text = Column(Text, nullable=False)
    access_category = Column(String(20), nullable=False, default="firm")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceAgentRun(Base):
    __tablename__ = "workspace_agent_runs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    actor_id = Column(String(64), ForeignKey("users.id"), nullable=False)
    kind = Column(String(40), nullable=False)
    model = Column(String(128), nullable=False)
    input_tokens = Column(Integer, nullable=False, default=0)
    output_tokens = Column(Integer, nullable=False, default=0)
    cost_estimate = Column(Integer, nullable=False, default=0)
    latency_ms = Column(Integer, nullable=False, default=0)
    outcome = Column(String(20), nullable=False)
    error = Column(String(500))
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceSubscription(Base):
    __tablename__ = "workspace_subscriptions"

    organization_id = Column(String(64), ForeignKey("organizations.id"), primary_key=True)
    plan = Column(String(20), nullable=False, default="trial")
    status = Column(String(20), nullable=False, default="active")
    seats = Column(Integer, nullable=False, default=10)
    whatsapp_numbers = Column(Integer, nullable=False, default=1)
    ai_monthly_budget = Column(Integer, nullable=False, default=1000)
    period_start = Column(DateTime(timezone=True))
    period_end = Column(DateTime(timezone=True))
    invoice_reference = Column(String(128))
    managed_by = Column(String(128))
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceSupportGrant(Base):
    __tablename__ = "workspace_support_grants"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    granted_by = Column(String(64), ForeignKey("users.id"), nullable=False)
    support_user_id = Column(String(128), nullable=False)
    scope = Column(String(20), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceService(Base):
    __tablename__ = "workspace_services"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "code"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    code = Column(String(64), nullable=False)
    name = Column(String(255), nullable=False)
    active = Column(Boolean, nullable=False, default=True)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceTemplate(Base):
    __tablename__ = "workspace_templates"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "supersedes_id"),
        ForeignKeyConstraint(["organization_id", "supersedes_id"], ["workspace_templates.organization_id", "workspace_templates.id"]),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    name = Column(String(255), nullable=False)
    channel = Column(String(20), nullable=False)
    body = Column(Text, nullable=False)
    meta_template_name = Column(String(128))
    language = Column(String(20), nullable=False, default="en")
    version = Column(Integer, nullable=False, default=1)
    supersedes_id = Column(String(36))
    approved_by = Column(String(64), ForeignKey("users.id"))
    approved_at = Column(DateTime(timezone=True))
    created_by = Column(String(64), ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceExport(Base):
    __tablename__ = "workspace_exports"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    requested_by = Column(String(64), ForeignKey("users.id"), nullable=False)
    status = Column(String(20), nullable=False, default="ready")
    payload = Column(JSON, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceClosureRequest(Base):
    __tablename__ = "workspace_closure_requests"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    requested_by = Column(String(64), ForeignKey("users.id"), nullable=False)
    reason = Column(Text)
    status = Column(String(20), nullable=False, default="requested")
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceProviderConnection(Base):
    __tablename__ = "workspace_provider_connections"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "provider", "external_account_id"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    provider = Column(String(40), nullable=False)
    status = Column(String(30), nullable=False, default="not_started")
    external_account_id = Column(String(255))
    encrypted_credentials = deferred(Column(LargeBinary))
    scopes = Column(JSON, nullable=False, default=list)
    expires_at = Column(DateTime(timezone=True))
    last_verified_at = Column(DateTime(timezone=True))
    last_error = Column(Text)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceResourceGrant(Base):
    __tablename__ = "workspace_resource_grants"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "connection_id", "resource_type", "external_id"),
        ForeignKeyConstraint(
            ["organization_id", "connection_id"],
            ["workspace_provider_connections.organization_id", "workspace_provider_connections.id"],
        ),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), nullable=False)
    connection_id = Column(String(36), nullable=False)
    resource_type = Column(String(40), nullable=False)
    external_id = Column(String(255), nullable=False)
    display_name = Column(String(255), nullable=False)
    capabilities = Column(JSON, nullable=False, default=list)
    revoked_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceProviderEvent(Base):
    __tablename__ = "workspace_provider_events"
    __table_args__ = (UniqueConstraint("provider", "event_key"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    provider = Column(String(40), nullable=False)
    event_key = Column(String(255), nullable=False)
    payload = Column(JSON, nullable=False)
    state = Column(String(20), nullable=False, default="received")
    received_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceJob(Base):
    __tablename__ = "workspace_jobs"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key"),
        ForeignKeyConstraint(
            ["organization_id", "connection_id"],
            ["workspace_provider_connections.organization_id", "workspace_provider_connections.id"],
        ),
        ForeignKeyConstraint(
            ["organization_id", "grant_id"],
            ["workspace_resource_grants.organization_id", "workspace_resource_grants.id"],
        ),
        Index("ix_workspace_jobs_org_state", "organization_id", "state", "next_attempt_at"),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    kind = Column(String(60), nullable=False)
    payload = Column(JSON, nullable=False)
    idempotency_key = Column(String(255), nullable=False)
    state = Column(String(20), nullable=False, default="pending")
    attempts = Column(Integer, nullable=False, default=0)
    max_attempts = Column(Integer, nullable=False, default=5)
    next_attempt_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    last_error = Column(Text)
    connection_id = Column(String(36))
    grant_id = Column(String(36))
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceWhatsappRouting(Base):
    __tablename__ = "workspace_whatsapp_routing"

    phone_number_id = Column(String(100), primary_key=True)
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    connection_id = Column(String(36), nullable=False)
    waba_id = Column(String(100), nullable=False)
    active = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceConversation(Base):
    __tablename__ = "workspace_conversations"
    __table_args__ = (
        UniqueConstraint("organization_id", "id"),
        UniqueConstraint("organization_id", "connection_id", "wa_id"),
        ForeignKeyConstraint(
            ["organization_id", "connection_id"],
            ["workspace_provider_connections.organization_id", "workspace_provider_connections.id"],
        ),
        ForeignKeyConstraint(["organization_id", "contact_id"], ["workspace_contacts.organization_id", "workspace_contacts.id"]),
        ForeignKeyConstraint(["organization_id", "enquiry_id"], ["workspace_enquiries.organization_id", "workspace_enquiries.id"]),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    connection_id = Column(String(36), nullable=False)
    contact_id = Column(String(36), nullable=False)
    enquiry_id = Column(String(36))
    wa_id = Column(String(64), nullable=False)
    assigned_user_id = Column(String(64), ForeignKey("users.id"))
    human_takeover = Column(Boolean, nullable=False, default=False)
    contact_match = Column(String(20), nullable=False, default="matched")
    last_inbound_at = Column(DateTime(timezone=True))
    unread_count = Column(Integer, nullable=False, default=0)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceMessage(Base):
    __tablename__ = "workspace_messages"
    __table_args__ = (
        UniqueConstraint("organization_id", "provider_message_id"),
        UniqueConstraint("organization_id", "idempotency_key"),
        ForeignKeyConstraint(
            ["organization_id", "conversation_id"],
            ["workspace_conversations.organization_id", "workspace_conversations.id"],
        ),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), nullable=False)
    conversation_id = Column(String(36), nullable=False)
    direction = Column(String(10), nullable=False)
    body = Column(Text)
    media = Column(JSON)
    provider_message_id = Column(String(255))
    status = Column(String(20), nullable=False, default="queued")
    author_id = Column(String(64), ForeignKey("users.id"))
    template_name = Column(String(128))
    idempotency_key = Column(String(255))
    error = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceConversationNote(Base):
    __tablename__ = "workspace_conversation_notes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "conversation_id"],
            ["workspace_conversations.organization_id", "workspace_conversations.id"],
        ),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), nullable=False)
    conversation_id = Column(String(36), nullable=False)
    author_id = Column(String(64), ForeignKey("users.id"), nullable=False)
    body = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceTaskLink(Base):
    __tablename__ = "workspace_task_links"
    __table_args__ = (
        UniqueConstraint("organization_id", "idempotency_key"),
        ForeignKeyConstraint(["organization_id", "enquiry_id"], ["workspace_enquiries.organization_id", "workspace_enquiries.id"]),
        ForeignKeyConstraint(["organization_id", "matter_id"], ["workspace_matters.organization_id", "workspace_matters.id"]),
        ForeignKeyConstraint(["organization_id", "connection_id"], ["workspace_provider_connections.organization_id", "workspace_provider_connections.id"]),
        ForeignKeyConstraint(["organization_id", "grant_id"], ["workspace_resource_grants.organization_id", "workspace_resource_grants.id"]),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    enquiry_id = Column(String(36))
    matter_id = Column(String(36))
    connection_id = Column(String(36), nullable=False)
    grant_id = Column(String(36), nullable=False)
    external_id = Column(String(255), nullable=False, default="")
    permalink_url = Column(String(2048))
    status = Column(String(20), nullable=False, default="pending")
    idempotency_key = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)


class WorkspaceDocumentFiling(Base):
    __tablename__ = "workspace_document_filings"
    __table_args__ = (
        UniqueConstraint("organization_id", "document_id", "grant_id"),
        ForeignKeyConstraint(["organization_id", "document_id"], ["workspace_documents.organization_id", "workspace_documents.id"]),
        ForeignKeyConstraint(["organization_id", "connection_id"], ["workspace_provider_connections.organization_id", "workspace_provider_connections.id"]),
        ForeignKeyConstraint(["organization_id", "grant_id"], ["workspace_resource_grants.organization_id", "workspace_resource_grants.id"]),
    )

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(64), ForeignKey("organizations.id"), nullable=False)
    document_id = Column(String(36), nullable=False)
    connection_id = Column(String(36), nullable=False)
    grant_id = Column(String(36), nullable=False)
    external_reference = Column(String(500))
    sha256 = Column(String(64), nullable=False)
    version = Column(Integer, nullable=False, default=1)
    filing_state = Column(String(20), nullable=False, default="pending")
    last_error = Column(Text)
    created_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
