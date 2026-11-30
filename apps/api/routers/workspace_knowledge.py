"""Firm knowledge drafts, approval and revision history."""

from datetime import date, datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, StringConstraints, computed_field, model_validator
from sqlalchemy import case, or_, select

from apps.api.db.workspace_crm import WorkspaceKnowledge
from apps.api.modules.workspace_document_jobs import index_chunks
from apps.api.routers.workspace_crm import Identity, Session, ShortText, audit, scope

router = APIRouter(prefix="/api/workspaces/{organization_id}/knowledge", tags=["firm knowledge"])
Category = Literal["policy", "service", "response_template"]


class KnowledgeDraft(BaseModel):
    title: ShortText
    category: Category
    source_reference: ShortText
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20000)]
    supersedes_id: Annotated[str, StringConstraints(min_length=36, max_length=36)] | None = None


class KnowledgeApproval(BaseModel):
    effective_on: date
    review_due_on: date

    @model_validator(mode="after")
    def check_dates(self):
        today = datetime.now(timezone.utc).date()
        if self.effective_on > today or self.review_due_on <= max(today, self.effective_on):
            raise ValueError("Use a current effective date and a future review date.")
        return self


class KnowledgeResult(KnowledgeDraft):
    model_config = ConfigDict(from_attributes=True)
    id: str
    version: int
    state: str
    reviewed_by: str | None
    effective_on: date | None
    review_due_on: date | None

    @computed_field
    @property
    def needs_review(self) -> bool:
        return self.state == "approved" and self.review_due_on is not None and self.review_due_on <= datetime.now(timezone.utc).date()


async def find_entry(session, organization_id, entry_id):
    return await session.scalar(select(WorkspaceKnowledge).where(
        WorkspaceKnowledge.organization_id == organization_id, WorkspaceKnowledge.id == entry_id,
    ))


@router.get("", response_model=list[KnowledgeResult])
async def knowledge(organization_id: str, session: Session, identity: Identity,
                    offset: Annotated[int, Query(ge=0)] = 0,
                    query: Annotated[str, Query(max_length=120)] = ""):
    permissions = await scope(session, identity, organization_id, "firm:enquiries:read")
    statement = select(WorkspaceKnowledge).where(WorkspaceKnowledge.organization_id == organization_id)
    term = query.strip()
    if term or "firm:settings:write" not in permissions:
        statement = statement.where(WorkspaceKnowledge.state == "approved")
    if term:
        title_match = WorkspaceKnowledge.title.icontains(term, autoescape=True)
        statement = statement.where(
            WorkspaceKnowledge.effective_on <= datetime.now(timezone.utc).date(),
            or_(title_match, WorkspaceKnowledge.body.icontains(term, autoescape=True),
                WorkspaceKnowledge.source_reference.icontains(term, autoescape=True)),
        ).order_by(case((title_match, 0), else_=1))
    return (await session.scalars(statement.order_by(
        WorkspaceKnowledge.title, WorkspaceKnowledge.version.desc(), WorkspaceKnowledge.id,
    ).offset(offset).limit(25))).all()


@router.post("", response_model=KnowledgeResult, status_code=201)
async def draft(organization_id: str, data: KnowledgeDraft, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write", write=True)
    version = 1
    if data.supersedes_id:
        previous = await find_entry(session, organization_id, data.supersedes_id)
        if previous is None:
            raise HTTPException(404, "Knowledge entry not found.")
        successor = await session.scalar(select(WorkspaceKnowledge.id).where(
            WorkspaceKnowledge.organization_id == organization_id,
            WorkspaceKnowledge.supersedes_id == previous.id,
        ))
        if previous.state != "approved" or successor:
            raise HTTPException(409, "Only a current approved entry with no draft can be revised.")
        version = previous.version + 1
    entry = WorkspaceKnowledge(
        organization_id=organization_id, created_by=identity.user_id, version=version, **data.model_dump(),
    )
    session.add(entry)
    await session.flush()
    audit(session, organization_id, identity, entry.id, "knowledge.drafted", {"version": version})
    await session.commit()
    return entry


@router.patch("/{entry_id}/approve", response_model=KnowledgeResult)
async def approve(organization_id: str, entry_id: str, data: KnowledgeApproval, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write", write=True)
    entry = await find_entry(session, organization_id, entry_id)
    if entry is None:
        raise HTTPException(404, "Knowledge entry not found.")
    if entry.state != "draft":
        raise HTTPException(409, "Only a draft can be approved.")
    if entry.supersedes_id:
        previous = await find_entry(session, organization_id, entry.supersedes_id)
        previous.state = "superseded"
    entry.state = "approved"
    entry.reviewed_by = identity.user_id
    entry.effective_on = data.effective_on
    entry.review_due_on = data.review_due_on
    await index_chunks(
        session,
        organization_id=organization_id,
        source_type="knowledge",
        source_id=entry.id,
        version=entry.version,
        text=f"{entry.title}\n{entry.source_reference}\n{entry.body}",
        access_category="firm",
    )
    audit(session, organization_id, identity, entry.id, "knowledge.approved", {"version": entry.version})
    await session.commit()
    return entry
