"""Immutable follow-up drafts and version-bound human review."""

from datetime import timedelta, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import and_, select

from apps.api.db.models import utcnow
from apps.api.db.workspace_crm import WorkspaceEnquiry, WorkspaceFollowupDraft
from apps.api.routers.workspace_crm import Identity, Session, active_assignee, audit, scope

router = APIRouter(prefix="/api/workspaces/{organization_id}/follow-up-drafts", tags=["firm follow-up drafts"])


class DraftInput(BaseModel):
    enquiry_id: Annotated[str, StringConstraints(min_length=36, max_length=36)]
    enquiry_version: int = Field(ge=1)
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=12000)]


class ReviewInput(BaseModel):
    decision: Literal["approved", "rejected"]


def snapshot(draft, current_version):
    expiry = draft.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    return {
        "id": draft.id,
        "enquiry_id": draft.enquiry_id,
        "enquiry_version": draft.enquiry_version,
        "body": draft.body,
        "decision": draft.decision,
        "created_by": draft.created_by,
        "reviewed_by": draft.reviewed_by,
        "expires_at": expiry,
        "stale": current_version != draft.enquiry_version or expiry <= utcnow(),
    }


def base_query(organization_id):
    return select(WorkspaceFollowupDraft, WorkspaceEnquiry.version).join(WorkspaceEnquiry, and_(
        WorkspaceEnquiry.organization_id == WorkspaceFollowupDraft.organization_id,
        WorkspaceEnquiry.id == WorkspaceFollowupDraft.enquiry_id,
    )).where(WorkspaceFollowupDraft.organization_id == organization_id)


@router.get("")
async def drafts(organization_id: str, session: Session, identity: Identity,
                 offset: Annotated[int, Query(ge=0)] = 0):
    permissions = await scope(session, identity, organization_id, "firm:enquiries:read")
    if ("firm:enquiries:write" not in permissions
            and "firm:approvals:review" not in permissions
            and "firm:settings:write" not in permissions):
        raise HTTPException(403, "You do not have permission for this action.")
    query = base_query(organization_id)
    if "firm:approvals:review" not in permissions and "firm:settings:write" not in permissions:
        query = query.where(WorkspaceFollowupDraft.created_by == identity.user_id)
    rows = await session.execute(query.order_by(
        WorkspaceFollowupDraft.created_at.desc(), WorkspaceFollowupDraft.id,
    ).offset(offset).limit(50))
    return [snapshot(draft, version) for draft, version in rows]


@router.post("", status_code=201)
async def create_draft(organization_id: str, data: DraftInput, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:enquiries:write", write=True)
    enquiry = await session.scalar(select(WorkspaceEnquiry).where(
        WorkspaceEnquiry.organization_id == organization_id, WorkspaceEnquiry.id == data.enquiry_id,
    ))
    if enquiry is None:
        raise HTTPException(404, "Enquiry not found.")
    if enquiry.version != data.enquiry_version or enquiry.stage == "closed":
        raise HTTPException(409, "Reload an open enquiry before submitting a draft.")
    draft = WorkspaceFollowupDraft(
        organization_id=organization_id, created_by=identity.user_id,
        expires_at=utcnow() + timedelta(days=2), **data.model_dump(),
    )
    session.add(draft)
    await session.flush()
    audit(session, organization_id, identity, draft.id, "followup.drafted", {
        "enquiry_id": enquiry.id, "enquiry_version": enquiry.version,
    })
    await session.commit()
    return snapshot(draft, enquiry.version)


@router.patch("/{draft_id}/review")
async def review(organization_id: str, draft_id: str, data: ReviewInput, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:approvals:review", write=True)
    row = (await session.execute(base_query(organization_id).where(WorkspaceFollowupDraft.id == draft_id))).one_or_none()
    if row is None:
        raise HTTPException(404, "Draft not found.")
    draft, current_version = row
    if draft.decision == data.decision:
        return snapshot(draft, current_version)
    if draft.decision != "pending":
        raise HTTPException(409, "This draft has already been reviewed.")
    if data.decision == "approved" and (snapshot(draft, current_version)["stale"] or
                                         not await active_assignee(session, organization_id, draft.created_by)):
        raise HTTPException(409, "The enquiry, author access, or review window changed. Submit a new draft.")
    draft.decision = data.decision
    draft.reviewed_by = identity.user_id
    draft.reviewed_at = utcnow()
    audit(session, organization_id, identity, draft.id, "followup.reviewed", {"decision": data.decision})
    await session.commit()
    return snapshot(draft, current_version)
