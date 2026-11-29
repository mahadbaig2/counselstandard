"""Staff-only inbox, agent monitoring, and management approval controls."""

from __future__ import annotations

import base64
import binascii
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func, select, or_, case
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.core.config import load_settings
from apps.api.db.models import AgentApproval, AgentRun, ApprovedKnowledge, Contact, Enquiry, Conversation, ConversationMessage, ConversationRead, ProviderEvent, ProviderJob, User
from apps.api.db.session import get_db
from apps.api.modules.crm_service import record_audit_event
from apps.api.modules.knowledge_service import import_source
from apps.api.modules.vector_knowledge import save_draft, ingest, retrieve
from apps.api.modules.provider_clients import ProviderError
from apps.api.routers.crm import CurrentUserContext, require_permission

router = APIRouter(prefix="/api/agent-control", tags=["agent-control"])


def require_agent_control(request: Request):
    if not getattr(request.state, "demo_engine", None) and not load_settings().agent_control_enabled:
        raise HTTPException(503, "Agent control centre is not enabled")


class Decision(BaseModel):
    approved: bool
    note: str | None = Field(default=None, max_length=1000)


class RetryMessage(BaseModel):
    confirm_uncertain: bool = False


@router.post("/conversations/{conversation_id}/messages/{message_id}/retry")
async def retry_outbound(conversation_id: str, message_id: str, body: RetryMessage,
                         session: AsyncSession = Depends(get_db),
                         user: CurrentUserContext = Depends(require_permission("proposals:approve")),
                         _enabled: None = Depends(require_agent_control)):
    from apps.api.modules.inbox_service import retry_message
    return await retry_message(session, load_settings(), user, conversation_id, message_id, body.confirm_uncertain)


class KnowledgeSync(BaseModel):
    path: str = Field(min_length=1, max_length=1024)


class KnowledgeText(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    source_path: str = Field(min_length=1, max_length=1024)
    content: str = Field(min_length=1, max_length=100000)


class KnowledgeQuery(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    include_mock: bool = False


class StaffReply(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    request_id: UUID


class ReadCursor(BaseModel):
    message_id: str


class DocumentUpload(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    data: str = Field(min_length=1, max_length=2_666_668)


@router.post("/knowledge/preview-upload")
async def preview_upload(body: DocumentUpload,
                         _user: CurrentUserContext = Depends(require_permission("proposals:approve")),
                         _enabled: None = Depends(require_agent_control)):
    from apps.api.modules.knowledge_upload import preview_document
    from apps.api.modules.baidu_ocr import OCRFailure
    try:
        text = await preview_document(load_settings(), body.name, base64.b64decode(body.data, validate=True))
    except (ValueError, binascii.Error, OCRFailure) as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"title": body.name, "content": text, "state": "preview", "characters": len(text)}


@router.post("/conversations/{conversation_id}/reply")
async def reply(conversation_id: str, body: StaffReply, session: AsyncSession = Depends(get_db),
                user: CurrentUserContext = Depends(require_permission("enquiries:assign")),
                _enabled: None = Depends(require_agent_control)):
    from apps.api.modules.inbox_service import queue_staff_reply
    return await queue_staff_reply(session, load_settings(), user, conversation_id, body.body, str(body.request_id))


@router.post("/conversations/{conversation_id}/read")
async def mark_read(conversation_id: str, body: ReadCursor, session: AsyncSession = Depends(get_db),
                    user: CurrentUserContext = Depends(require_permission("enquiries:read")),
                    _enabled: None = Depends(require_agent_control)):
    message = await session.get(ConversationMessage, body.message_id)
    if not message or message.conversation_id != conversation_id or message.direction != "inbound":
        raise HTTPException(404, "Inbound message not found")
    # Serialize staff cursors and mark only the last message actually displayed.
    await session.execute(select(Conversation.id).where(Conversation.id == conversation_id).with_for_update())
    cursor = await session.get(ConversationRead, (conversation_id, user.id))
    stamp = message.created_at.replace(tzinfo=timezone.utc)
    if not cursor:
        session.add(ConversationRead(conversation_id=conversation_id, user_id=user.id, read_at=stamp))
    elif cursor.read_at.replace(tzinfo=timezone.utc) < stamp:
        cursor.read_at = stamp
    await session.commit()
    return {"read": True}


@router.post("/knowledge/text")
async def add_knowledge(body: KnowledgeText, session: AsyncSession = Depends(get_db),
                        user: CurrentUserContext = Depends(require_permission("proposals:approve")),
                        _enabled: None = Depends(require_agent_control)):
    try:
        row = await save_draft(session, body.title, body.source_path, body.content)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    await record_audit_event(session, user.id, user.name, "ui", "save_knowledge_draft",
                             "approved_knowledge", row.id, None, {"state": row.state}, str(uuid4()))
    await session.commit()
    return {"id": row.id, "state": row.state}


@router.post("/knowledge/search")
async def search_knowledge(body: KnowledgeQuery, session: AsyncSession = Depends(get_db),
                           _user: CurrentUserContext = Depends(require_permission("proposals:approve")),
                           _enabled: None = Depends(require_agent_control)):
    try:
        return await retrieve(session, load_settings(), body.query, is_test=body.include_mock)
    except Exception as exc:
        raise HTTPException(503, "Vector search unavailable; check embedding and database configuration") from exc


@router.get("/knowledge")
async def knowledge(session: AsyncSession = Depends(get_db),
                    _user: CurrentUserContext = Depends(require_permission("proposals:approve")),
                    _enabled: None = Depends(require_agent_control)):
    rows = (await session.execute(select(ApprovedKnowledge).order_by(
        ApprovedKnowledge.updated_at.desc()).limit(100))).scalars().all()
    return [{"id": row.id, "title": row.title, "source_path": row.source_path,
             "state": row.state, "content": row.content, "synced_at": row.synced_at,
             "approved_at": row.approved_at, "review_metadata": row.review_metadata} for row in rows]


@router.get("/knowledge/{knowledge_id}")
async def get_knowledge_item(
    knowledge_id: str,
    session: AsyncSession = Depends(get_db),
    _user: CurrentUserContext = Depends(require_permission("proposals:approve")),
    _enabled: None = Depends(require_agent_control),
):
    row = await session.get(ApprovedKnowledge, knowledge_id)
    if not row:
        raise HTTPException(404, "Knowledge source not found")
    return {
        "id": row.id,
        "title": row.title,
        "source_path": row.source_path,
        "state": row.state,
        "content": row.content,
        "synced_at": row.synced_at.isoformat() if row.synced_at else None,
        "approved_at": row.approved_at.isoformat() if row.approved_at else None,
        "review_metadata": row.review_metadata,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }



@router.post("/knowledge/sync")
async def sync_knowledge(body: KnowledgeSync, session: AsyncSession = Depends(get_db),
                         user: CurrentUserContext = Depends(require_permission("proposals:approve")),
                         _enabled: None = Depends(require_agent_control)):
    try:
        row = await import_source(session, load_settings(), body.path)
    except (ValueError, ProviderError) as exc:
        raise HTTPException(400, str(exc)) from exc
    await record_audit_event(session, user.id, user.name, "ui", "sync_knowledge_source",
                             "approved_knowledge", row.id, None,
                             {"state": row.state, "source_path": row.source_path}, str(uuid4()))
    await session.commit()
    return {"id": row.id, "state": row.state}


@router.post("/knowledge/{knowledge_id}/decision")
async def decide_knowledge(knowledge_id: str, decision: Decision,
                           session: AsyncSession = Depends(get_db),
                           user: CurrentUserContext = Depends(require_permission("proposals:approve")),
                           _enabled: None = Depends(require_agent_control)):
    stmt = select(ApprovedKnowledge).where(ApprovedKnowledge.id == knowledge_id)
    if session.bind and session.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    row = (await session.execute(stmt)).scalars().first()
    if not row or row.state != "draft":
        raise HTTPException(404, "Draft knowledge source not found")
    if decision.approved and load_settings().rag_enabled:
        try:
            await ingest(session, load_settings(), row)
        except Exception as exc:
            raise HTTPException(503, "Embedding failed; source remains unapproved. Retry when service is available.") from exc
    row.state = "approved" if decision.approved else "retired"
    row.approved_by = user.id if decision.approved else None
    row.approved_at = datetime.now(timezone.utc) if decision.approved else None
    await record_audit_event(session, user.id, user.name, "ui", "decide_knowledge_source",
                             "approved_knowledge", row.id, {"state": "draft"},
                             {"state": row.state, "source_path": row.source_path}, str(uuid4()))
    await session.commit()
    return {"id": row.id, "state": row.state}


@router.post("/knowledge/{knowledge_id}/index")
async def index_knowledge(knowledge_id: str, session: AsyncSession = Depends(get_db),
                          user: CurrentUserContext = Depends(require_permission("proposals:approve")),
                          _enabled: None = Depends(require_agent_control)):
    row = await session.get(ApprovedKnowledge, knowledge_id)
    if not row or row.state != "approved":
        raise HTTPException(404, "Approved knowledge source not found")
    try:
        count = await ingest(session, load_settings(), row)
    except Exception as exc:
        raise HTTPException(503, "Embedding failed; existing index was preserved") from exc
    await record_audit_event(session, user.id, user.name, "ui", "index_knowledge_source",
                             "approved_knowledge", row.id, None, {"chunks": count}, str(uuid4()))
    await session.commit()
    return {"id": row.id, "chunks": count}


@router.post("/knowledge/{knowledge_id}/retire")
async def retire_knowledge(knowledge_id: str, session: AsyncSession = Depends(get_db),
                           user: CurrentUserContext = Depends(require_permission("proposals:approve")),
                           _enabled: None = Depends(require_agent_control)):
    row = await session.get(ApprovedKnowledge, knowledge_id)
    if not row or row.state != "approved":
        raise HTTPException(404, "Approved knowledge source not found")
    row.state = "retired"
    await record_audit_event(session, user.id, user.name, "ui", "retire_knowledge_source",
                             "approved_knowledge", row.id, {"state": "approved"},
                             {"state": "retired", "source_path": row.source_path}, str(uuid4()))
    await session.commit()
    return {"id": row.id, "state": row.state}


@router.get("/overview")
async def overview(session: AsyncSession = Depends(get_db),
                   _user: CurrentUserContext = Depends(require_permission("metrics:read")),
                   _enabled: None = Depends(require_agent_control)):
    # One database round trip for independent dashboard counts.
    predicates = (
        ("open_conversations", Conversation, Conversation.status == "open"),
        ("pending_approvals", AgentApproval, AgentApproval.state == "pending"),
        ("failed_events", ProviderEvent, ProviderEvent.state.in_(["failed", "review", "blocked"])),
        ("failed_jobs", ProviderJob, ProviderJob.state.in_(["failed", "review", "blocked"])),
    )
    row = (await session.execute(select(*[
        select(func.count()).select_from(model).where(predicate).scalar_subquery().label(name)
        for name, model, predicate in predicates
    ]))).mappings().one()
    counts = dict(row)
    settings = load_settings()
    counts["agents_enabled"] = settings.agent_routing_enabled
    counts["meta_outbound_enabled"] = settings.meta_outbound_enabled
    counts["auto_reply_enabled"] = settings.agent_auto_reply_enabled
    counts["capabilities"] = {
        "public_whatsapp_intake": settings.whatsapp_public_intake_enabled,
        "checkpoints": settings.agent_checkpoint_enabled,
        "vector_knowledge": settings.rag_enabled,
        "mock_knowledge": settings.rag_mock_enabled,
        "cpu_ocr": settings.cpu_ocr_enabled,
        "baidu_ocr": settings.baidu_ocr_enabled,
        "sharepoint_sync": settings.sharepoint_sync_enabled or settings.sharepoint_whatsapp_sync_enabled,
        "asana_sync": settings.provider_sync_enabled,
        "meta_inbound": bool(settings.meta_webhook_app_secret and settings.whatsapp_pilot_phone_number_id),
    }
    counts["specialists"] = [{"name": name, "enabled": settings.agent_routing_enabled}
                              for name in ("reception", "refusal", "crm", "knowledge", "casework", "supervisor")]
    return counts


@router.get("/readiness")
async def readiness(session: AsyncSession = Depends(get_db),
                    _user: CurrentUserContext = Depends(require_permission("metrics:read")),
                    _enabled: None = Depends(require_agent_control)):
    settings = load_settings()
    jobs = (await session.execute(select(ProviderJob.provider, ProviderJob.state, func.count(),
        func.min(ProviderJob.created_at)).where(ProviderJob.state != "done").group_by(
        ProviderJob.provider, ProviderJob.state))).all()
    last_event = await session.scalar(select(func.max(ProviderEvent.created_at)).where(ProviderEvent.provider == "whatsapp"))
    last_delivery = await session.scalar(select(func.max(ConversationMessage.sent_at)).where(
        ConversationMessage.direction == "outbound", ConversationMessage.state.in_(["delivered", "read"])))
    current = datetime.now(timezone.utc)
    return {"checked_at": current, "last_inbound_at": last_event, "last_confirmed_delivery_at": last_delivery,
        "queue": [{"provider": provider, "state": state, "count": count,
                   "oldest_age_seconds": max(0, int((current - oldest.replace(tzinfo=timezone.utc)).total_seconds()))}
                  for provider, state, count, oldest in jobs],
        "checks": [
            {"name": "Durable processing", "ready": settings.provider_sync_enabled},
            {"name": "Automatic replies", "ready": settings.agent_auto_reply_enabled and settings.meta_outbound_enabled},
            {"name": "Meta credential configured (validity checked on send)", "ready": bool(settings.meta_access_token)},
            {"name": "Vector knowledge", "ready": settings.rag_enabled},
            {"name": "Real knowledge only", "ready": not settings.rag_mock_enabled},
            {"name": "Asana automatic work", "ready": settings.asana_work_auto_enabled},
        ], "manual_checks": ["Replace temporary Meta credentials before production rollout",
                               "Verify a recent database backup and complete an isolated restore drill",
                               "Approve company knowledge and retire mock sources before live intake"],
        "scope": "Restricted pilot; readiness checks do not authorise production sending"}


@router.get("/conversations")
async def conversations(session: AsyncSession = Depends(get_db),
                        _user: CurrentUserContext = Depends(require_permission("enquiries:read")),
                        _enabled: None = Depends(require_agent_control)):
    latest = select(case((ConversationMessage.direction == "inbound", case((ConversationMessage.kind.in_(["image", "document"]), "Attachment received"), else_=ConversationMessage.body)), else_=ConversationMessage.body)).where(ConversationMessage.conversation_id == Conversation.id).order_by(
        ConversationMessage.created_at.desc(), ConversationMessage.id.desc()).limit(1).correlate(Conversation).scalar_subquery()
    read_at = select(ConversationRead.read_at).where(ConversationRead.conversation_id == Conversation.id,
        ConversationRead.user_id == _user.id).correlate(Conversation).scalar_subquery()
    unread = select(func.count()).select_from(ConversationMessage).where(
        ConversationMessage.conversation_id == Conversation.id, ConversationMessage.direction == "inbound",
        or_(read_at.is_(None), ConversationMessage.created_at > read_at)).correlate(Conversation).scalar_subquery()
    rows = (await session.execute(select(Conversation, Enquiry, Contact, latest, unread, User.name)
            .outerjoin(Enquiry, Conversation.enquiry_id == Enquiry.id)
            .outerjoin(Contact, Enquiry.contact_id == Contact.id)
            .outerjoin(User, Conversation.assigned_user_id == User.id)
            .where(Conversation.archived_at.is_(None)).order_by(Conversation.updated_at.desc()).limit(100))).all()
    return [{"id": row.id, "enquiry_id": row.enquiry_id, "status": row.status,
             "assigned_user_id": row.assigned_user_id, "is_test": row.is_test,
             "contact_name": contact.full_name if contact else None,
             "display_id": enquiry.display_id if enquiry else None,
             "stage": enquiry.stage if enquiry else None,
             "next_action": enquiry.next_action if enquiry else None,
             "last_message": preview, "unread_count": count, "assigned_name": assigned_name,
             "intake_data": row.intake_data,
             "updated_at": row.updated_at} for row, enquiry, contact, preview, count, assigned_name in rows]


@router.get("/conversations/{conversation_id}/messages")
async def messages(conversation_id: str, session: AsyncSession = Depends(get_db),
                   _user: CurrentUserContext = Depends(require_permission("enquiries:read")),
                   _enabled: None = Depends(require_agent_control)):
    conversation = await session.get(Conversation, conversation_id)
    if not conversation or conversation.archived_at:
        raise HTTPException(404, "Conversation not found")
    rows = (await session.execute(select(ConversationMessage).where(
        ConversationMessage.conversation_id == conversation_id).order_by(
        ConversationMessage.created_at.desc()).limit(100))).scalars().all()
    from apps.api.modules.inbox_attachments import present_messages
    return await present_messages(session, list(reversed(rows)))


@router.get("/enquiries/{enquiry_id}/conversation")
async def enquiry_conversation(enquiry_id: str, session: AsyncSession = Depends(get_db),
                               _user: CurrentUserContext = Depends(require_permission("enquiries:read")),
                               _enabled: None = Depends(require_agent_control)):
    from apps.api.modules.conversation_intake import FIELD_LABELS, conversation_progress
    enquiry = await session.get(Enquiry, enquiry_id)
    if not enquiry:
        raise HTTPException(404, "Enquiry not found")
    conversation = await session.scalar(select(Conversation).where(Conversation.enquiry_id == enquiry_id).order_by(Conversation.updated_at.desc()).limit(1))
    if not conversation:
        return None
    contact = await session.get(Contact, enquiry.contact_id) if enquiry.contact_id else None
    data = conversation.intake_data or {}
    summary, suggested = conversation_progress(data)
    rows = (await session.scalars(select(ConversationMessage).where(ConversationMessage.conversation_id == conversation.id)
        .order_by(ConversationMessage.created_at.desc()).limit(100))).all()
    from apps.api.modules.inbox_attachments import present_messages
    return {"id": conversation.id, "status": conversation.status, "stage": enquiry.stage,
            "assigned_user_id": conversation.assigned_user_id,
            "contact_name": contact.full_name if contact else None, "display_id": enquiry.display_id,
            "summary": summary, "next_action": enquiry.next_action, "suggested_next_action": suggested,
            "updated_at": conversation.updated_at,
            "facts": [{"label": label, "value": data[key]} for key, label in FIELD_LABELS.items() if data.get(key)],
            "messages": await present_messages(session, list(reversed(rows)))}


@router.post("/conversations/{conversation_id}/handoff")
async def handoff(conversation_id: str, session: AsyncSession = Depends(get_db),
                  user: CurrentUserContext = Depends(require_permission("enquiries:assign")),
                  _enabled: None = Depends(require_agent_control)):
    stmt = select(Conversation).where(Conversation.id == conversation_id)
    if session.bind and session.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    row = (await session.execute(stmt)).scalars().first()
    if not row or row.archived_at or not load_settings().whatsapp_record_allowed(row.is_test):
        raise HTTPException(404, "Pilot conversation not found")
    before = {"status": row.status, "assigned_user_id": row.assigned_user_id}
    row.status = "human"
    row.assigned_user_id = user.id
    row.updated_at = datetime.now(timezone.utc)
    pending = (await session.execute(select(AgentApproval).where(
        AgentApproval.conversation_id == row.id, AgentApproval.state == "pending"))).scalars().all()
    for approval in pending:
        approval.state = "rejected"
        approval.decided_by = user.id
        approval.decided_at = row.updated_at
        approval.decision_note = "Superseded by human takeover"
    await record_audit_event(session, user.id, user.name, "ui", "take_over_conversation",
                             "conversation", row.id, before,
                             {"status": row.status, "assigned_user_id": row.assigned_user_id}, str(uuid4()))
    await session.commit()
    return {"id": row.id, "status": row.status, "assigned_user_id": row.assigned_user_id}


@router.post("/conversations/{conversation_id}/release")
async def release(conversation_id: str, session: AsyncSession = Depends(get_db),
                  user: CurrentUserContext = Depends(require_permission("enquiries:assign")),
                  _enabled: None = Depends(require_agent_control)):
    row = await session.get(Conversation, conversation_id)
    if not row or row.archived_at or not load_settings().whatsapp_record_allowed(row.is_test) or row.status != "human":
        raise HTTPException(404, "Human-owned pilot conversation not found")
    if row.assigned_user_id != user.id and "proposals:approve" not in user.permissions:
        raise HTTPException(403, "Only the owner or management may release this conversation")
    before = {"status": row.status, "assigned_user_id": row.assigned_user_id}
    row.status = "open"
    row.updated_at = datetime.now(timezone.utc)
    await record_audit_event(session, user.id, user.name, "ui", "release_conversation",
                             "conversation", row.id, before,
                             {"status": row.status, "assigned_user_id": row.assigned_user_id}, str(uuid4()))
    await session.commit()
    return {"id": row.id, "status": row.status}


@router.get("/runs")
async def runs(session: AsyncSession = Depends(get_db),
               _user: CurrentUserContext = Depends(require_permission("metrics:read")),
               _enabled: None = Depends(require_agent_control)):
    rows = (await session.execute(select(AgentRun).order_by(AgentRun.created_at.desc()).limit(100))).scalars().all()
    return [{"id": row.id, "conversation_id": row.conversation_id, "specialist": row.specialist,
             "state": row.state, "summary": row.summary, "created_at": row.created_at} for row in rows]


@router.get("/approvals")
async def approvals(session: AsyncSession = Depends(get_db),
                    _user: CurrentUserContext = Depends(require_permission("proposals:approve")),
                    _enabled: None = Depends(require_agent_control)):
    rows = (await session.execute(select(AgentApproval, AgentRun.specialist).outerjoin(
        AgentRun, AgentRun.id == AgentApproval.run_id).where(AgentApproval.state == "pending").order_by(
        AgentApproval.requested_at).limit(100))).all()
    return [{"id": row.id, "conversation_id": row.conversation_id,
             "draft": row.draft, "kind": "internal_draft",
             "requested_at": row.requested_at} for row, specialist in rows]


@router.post("/approvals/{approval_id}/decision")
async def decide(approval_id: str, decision: Decision,
                 session: AsyncSession = Depends(get_db),
                 user: CurrentUserContext = Depends(require_permission("proposals:approve")),
                 _enabled: None = Depends(require_agent_control)):
    settings = load_settings()
    stmt = select(AgentApproval).where(AgentApproval.id == approval_id)
    if session.bind and session.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    row = (await session.execute(stmt)).scalars().first()
    if not row:
        raise HTTPException(404, "Approval not found")
    if row.state != "pending":
        raise HTTPException(409, "Approval already decided")
    run = await session.get(AgentRun, row.run_id)
    # Refusal and casework output remains internal, including older drafts
    # created before the separate approval kind existed.
    external = False  # Specialist drafts are internal; staff use the chat composer for reviewed customer copy.
    if decision.approved and external and not settings.meta_outbound_enabled:
        raise HTTPException(503, "Pilot outbound messaging is disabled")
    conversation = await session.get(Conversation, row.conversation_id)
    if not conversation or not settings.whatsapp_record_allowed(conversation.is_test) or not conversation.enquiry_id or conversation.status != "open":
        raise HTTPException(409, "Approval is not linked to a synthetic enquiry")
    if decision.approved and external and (not settings.whatsapp_recipient_allowed(conversation.wa_id) or
                              conversation.phone_number_id != settings.whatsapp_pilot_phone_number_id):
        raise HTTPException(403, "Recipient is outside the approved pilot")
    row.state = "approved" if decision.approved else "rejected"
    row.decided_by = user.id
    row.decided_at = datetime.now(timezone.utc)
    row.decision_note = decision.note
    if run:
        run.state = ("send_queued" if external else "reviewed") if decision.approved else "rejected"
    if decision.approved and external:
        message = ConversationMessage(conversation_id=conversation.id, direction="outbound",
                                      kind="text", body=row.draft, state="approved", actor_id=user.id)
        session.add(message)
        await session.flush()
        session.add(ProviderJob(job_key=f"meta-approved:{row.id}", provider="meta",
                                operation="send_approved_text", enquiry_id=conversation.enquiry_id,
                                payload={"message_id": message.id}))
    await record_audit_event(session, user.id, user.name, "ui", "decide_agent_draft",
                             "agent_approval", row.id, {"state": "pending"},
                             {"state": row.state, "run_id": row.run_id}, str(uuid4()))
    await session.commit()
    return {"id": row.id, "state": row.state}


@router.get("/conversations/{conversation_id}/messages/{message_id}/attachment")
async def attachment(conversation_id: str, message_id: str, session: AsyncSession = Depends(get_db),
                     _user: CurrentUserContext = Depends(require_permission("enquiries:read")),
                     _enabled: None = Depends(require_agent_control)):
    from fastapi.responses import Response
    from urllib.parse import quote
    from apps.api.modules.inbox_attachments import original_attachment, is_upload
    from apps.api.modules.provider_clients import ProviderError
    from apps.api.modules.meta_client import MetaSendError
    conversation = await session.get(Conversation, conversation_id)
    message = await session.get(ConversationMessage, message_id)
    if (not conversation or conversation.archived_at or not message or
            message.conversation_id != conversation.id or not is_upload(message)):
        raise HTTPException(404, "Attachment not found")
    try:
        content, mime, name = await original_attachment(session, load_settings(), conversation, message)
    except (ProviderError, MetaSendError):
        raise HTTPException(503, "Original file could not be retrieved. Please try again or ask the sender to resend it.") from None
    return Response(content, media_type=mime, headers={
        "Content-Disposition": "inline; filename*=UTF-8''" + quote(name, safe=""),
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})
