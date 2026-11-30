"""Organisations, contact duplicate/merge proposals, enquiry timelines, and matter evidence."""

from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import or_, select, update

from apps.api.db.models import utcnow
from apps.api.db.workspace_crm import (
    WorkspaceContact, WorkspaceContactMergeProposal, WorkspaceConversation, WorkspaceCrmAudit,
    WorkspaceDocument, WorkspaceEnquiry, WorkspaceFollowupDraft,
    WorkspaceMatter, WorkspaceMatterEvidence, WorkspaceMessage, WorkspaceOrganisation,
)
from apps.api.routers.workspace_crm import (
    ContactResult, Identity, MatterResult, Session, ShortText, audit, scope,
)

router = APIRouter(prefix="/api/workspaces/{organization_id}", tags=["workspace CRM details"])


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


class OrganisationInput(BaseModel):
    name: ShortText
    registration_number: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None


class OrganisationUpdate(OrganisationInput):
    version: int = Field(ge=1)


class OrganisationResult(OrganisationInput):
    model_config = ConfigDict(from_attributes=True)
    id: str
    version: int


class MergeProposalInput(BaseModel):
    survivor_id: Annotated[str, StringConstraints(min_length=36, max_length=36)]
    merged_id: Annotated[str, StringConstraints(min_length=36, max_length=36)]
    survivor_version: int = Field(ge=1)
    merged_version: int = Field(ge=1)


class MergeProposalReview(BaseModel):
    decision: Literal["approved", "rejected"]


class MergeProposalResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    survivor_id: str
    merged_id: str
    survivor_version: int
    merged_version: int
    status: str
    created_by: str
    reviewed_by: str | None


class EvidenceLinkInput(BaseModel):
    document_id: Annotated[str, StringConstraints(min_length=36, max_length=36)]


@router.get("/organisations", response_model=list[OrganisationResult])
async def list_organisations(
    organization_id: str, session: Session, identity: Identity,
    query: str = Query("", max_length=255), offset: int = Query(0, ge=0),
):
    await scope(session, identity, organization_id, "firm:contacts:read")
    statement = select(WorkspaceOrganisation).where(WorkspaceOrganisation.organization_id == organization_id)
    if query.strip():
        term = query.strip()
        statement = statement.where(or_(
            WorkspaceOrganisation.name.icontains(term, autoescape=True),
            WorkspaceOrganisation.registration_number.icontains(term, autoescape=True),
        ))
    return (await session.scalars(statement.order_by(
        WorkspaceOrganisation.name, WorkspaceOrganisation.id,
    ).offset(offset).limit(50))).all()


@router.post("/organisations", response_model=OrganisationResult, status_code=201)
async def create_organisation(organization_id: str, data: OrganisationInput, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:contacts:write", write=True)
    org = WorkspaceOrganisation(organization_id=organization_id, **data.model_dump())
    session.add(org)
    await session.flush()
    audit(session, organization_id, identity, org.id, "organisation.created", {})
    await session.commit()
    return org


@router.patch("/organisations/{org_id}", response_model=OrganisationResult)
async def update_organisation(
    organization_id: str, org_id: str, data: OrganisationUpdate, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:contacts:write", write=True)
    predicate = (WorkspaceOrganisation.organization_id == organization_id, WorkspaceOrganisation.id == org_id)
    if await session.scalar(select(WorkspaceOrganisation.id).where(*predicate)) is None:
        raise HTTPException(404, "Organisation not found.")
    result = await session.execute(
        update(WorkspaceOrganisation).where(*predicate, WorkspaceOrganisation.version == data.version)
        .values(name=data.name, registration_number=data.registration_number, version=data.version + 1)
        .returning(WorkspaceOrganisation),
        execution_options={"populate_existing": True},
    )
    org = result.scalar_one_or_none()
    if org is None:
        raise HTTPException(409, "This organisation changed. Reload before saving.")
    audit(session, organization_id, identity, org.id, "organisation.updated", {"version": org.version})
    await session.commit()
    return org


@router.get("/contacts/{contact_id}/duplicates", response_model=list[ContactResult])
async def contact_duplicates(organization_id: str, contact_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:contacts:read")
    contact = await session.scalar(select(WorkspaceContact).where(
        WorkspaceContact.organization_id == organization_id, WorkspaceContact.id == contact_id,
    ))
    if contact is None:
        raise HTTPException(404, "Contact not found.")
    clauses = []
    if contact.normalized_email:
        clauses.append(WorkspaceContact.normalized_email == contact.normalized_email)
    if contact.normalized_phone:
        clauses.append(WorkspaceContact.normalized_phone == contact.normalized_phone)
    if not clauses:
        return []
    return (await session.scalars(select(WorkspaceContact).where(
        WorkspaceContact.organization_id == organization_id,
        WorkspaceContact.id != contact_id,
        WorkspaceContact.merged_into_id.is_(None),
        or_(*clauses),
    ).order_by(WorkspaceContact.created_at, WorkspaceContact.id).limit(25))).all()


@router.get("/contacts/merge-proposals", response_model=list[MergeProposalResult])
async def list_merge_proposals(organization_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:contacts:read")
    return (await session.scalars(select(WorkspaceContactMergeProposal).where(
        WorkspaceContactMergeProposal.organization_id == organization_id,
    ).order_by(WorkspaceContactMergeProposal.created_at.desc(), WorkspaceContactMergeProposal.id).limit(50))).all()


@router.post("/contacts/merge-proposals", response_model=MergeProposalResult, status_code=201)
async def create_merge_proposal(
    organization_id: str, data: MergeProposalInput, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:contacts:write", write=True)
    if data.survivor_id == data.merged_id:
        raise HTTPException(422, "Choose two different contacts to merge.")
    survivor = await session.scalar(select(WorkspaceContact).where(
        WorkspaceContact.organization_id == organization_id, WorkspaceContact.id == data.survivor_id,
    ))
    merged = await session.scalar(select(WorkspaceContact).where(
        WorkspaceContact.organization_id == organization_id, WorkspaceContact.id == data.merged_id,
    ))
    if survivor is None or merged is None:
        raise HTTPException(404, "Contact not found.")
    if survivor.merged_into_id is not None or merged.merged_into_id is not None:
        raise HTTPException(409, "One of these contacts has already been merged.")
    if survivor.version != data.survivor_version or merged.version != data.merged_version:
        raise HTTPException(409, "Contact versions changed. Reload before proposing a merge.")
    proposal = WorkspaceContactMergeProposal(
        organization_id=organization_id, created_by=identity.user_id, **data.model_dump(),
    )
    session.add(proposal)
    await session.flush()
    audit(session, organization_id, identity, proposal.id, "contact.merge_proposed", {
        "survivor_id": survivor.id, "merged_id": merged.id,
    })
    await session.commit()
    return proposal


@router.patch("/contacts/merge-proposals/{proposal_id}/review", response_model=MergeProposalResult)
async def review_merge_proposal(
    organization_id: str, proposal_id: str, data: MergeProposalReview, session: Session, identity: Identity,
):
    await scope(session, identity, organization_id, "firm:approvals:review", write=True)
    proposal = await session.scalar(select(WorkspaceContactMergeProposal).where(
        WorkspaceContactMergeProposal.organization_id == organization_id,
        WorkspaceContactMergeProposal.id == proposal_id,
    ))
    if proposal is None:
        raise HTTPException(404, "Merge proposal not found.")
    if proposal.status == data.decision:
        return proposal
    if proposal.status != "pending":
        raise HTTPException(409, "This merge proposal has already been reviewed.")
    now = utcnow()
    if data.decision == "approved":
        survivor = await session.scalar(select(WorkspaceContact).where(
            WorkspaceContact.organization_id == organization_id, WorkspaceContact.id == proposal.survivor_id,
        ))
        merged = await session.scalar(select(WorkspaceContact).where(
            WorkspaceContact.organization_id == organization_id, WorkspaceContact.id == proposal.merged_id,
        ))
        if (survivor is None or merged is None or survivor.merged_into_id is not None
                or merged.merged_into_id is not None
                or survivor.version != proposal.survivor_version
                or merged.version != proposal.merged_version):
            raise HTTPException(409, "Contact state changed. Submit a new merge proposal.")
        await session.execute(update(WorkspaceEnquiry).where(
            WorkspaceEnquiry.organization_id == organization_id,
            WorkspaceEnquiry.contact_id == merged.id,
        ).values(contact_id=survivor.id, version=WorkspaceEnquiry.version + 1))
        await session.execute(update(WorkspaceDocument).where(
            WorkspaceDocument.organization_id == organization_id,
            WorkspaceDocument.contact_id == merged.id,
        ).values(contact_id=survivor.id))
        merged.merged_into_id = survivor.id
        merged.version += 1
        survivor.version += 1
    proposal.status = data.decision
    proposal.reviewed_by = identity.user_id
    proposal.reviewed_at = now
    audit(session, organization_id, identity, proposal.id, "contact.merge_reviewed", {
        "decision": data.decision, "survivor_id": proposal.survivor_id, "merged_id": proposal.merged_id,
    })
    await session.commit()
    return proposal


@router.get("/enquiries/{enquiry_id}/timeline")
async def enquiry_timeline(organization_id: str, enquiry_id: str, session: Session, identity: Identity):
    permissions = await scope(session, identity, organization_id, "firm:enquiries:read")
    enquiry = await session.scalar(select(WorkspaceEnquiry).where(
        WorkspaceEnquiry.organization_id == organization_id, WorkspaceEnquiry.id == enquiry_id,
    ))
    if enquiry is None:
        raise HTTPException(404, "Enquiry not found.")

    matter = await session.scalar(select(WorkspaceMatter).where(
        WorkspaceMatter.organization_id == organization_id, WorkspaceMatter.enquiry_id == enquiry_id,
    ))
    doc_stmt = select(WorkspaceDocument).where(
        WorkspaceDocument.organization_id == organization_id, WorkspaceDocument.enquiry_id == enquiry_id,
    )
    if "firm:settings:write" not in permissions:
        doc_stmt = doc_stmt.where(WorkspaceDocument.access_category == "firm")
    docs = (await session.scalars(doc_stmt)).all()

    draft_stmt = select(WorkspaceFollowupDraft).where(
        WorkspaceFollowupDraft.organization_id == organization_id, WorkspaceFollowupDraft.enquiry_id == enquiry_id,
    )
    if "firm:approvals:review" not in permissions and "firm:settings:write" not in permissions:
        draft_stmt = draft_stmt.where(WorkspaceFollowupDraft.created_by == identity.user_id)
    drafts = (await session.scalars(draft_stmt)).all()

    entity_ids = [enquiry_id, *[d.id for d in docs], *[dr.id for dr in drafts]]
    if matter is not None:
        entity_ids.append(matter.id)
    audits = (await session.scalars(select(WorkspaceCrmAudit).where(
        WorkspaceCrmAudit.organization_id == organization_id,
        WorkspaceCrmAudit.entity_id.in_(entity_ids),
    ).order_by(WorkspaceCrmAudit.created_at, WorkspaceCrmAudit.id))).all()

    events = [{
        "timestamp": _utc(row.created_at),
        "kind": "audit",
        "action": row.action,
        "actor_id": row.actor_id,
        "record_id": row.entity_id,
        "details": row.changes,
    } for row in audits]
    for doc in docs:
        events.append({
            "timestamp": _utc(doc.created_at),
            "kind": "document",
            "action": "document.linked",
            "actor_id": doc.uploaded_by,
            "record_id": doc.id,
            "details": {"filename": doc.filename, "access_category": doc.access_category},
        })
    for draft in drafts:
        events.append({
            "timestamp": _utc(draft.created_at),
            "kind": "followup_draft",
            "action": f"followup.{draft.decision}",
            "actor_id": draft.reviewed_by or draft.created_by,
            "record_id": draft.id,
            "details": {"enquiry_version": draft.enquiry_version, "decision": draft.decision},
        })
    conv_ids = (await session.scalars(select(WorkspaceConversation.id).where(
        WorkspaceConversation.organization_id == organization_id,
        WorkspaceConversation.enquiry_id == enquiry_id,
    ))).all()
    if conv_ids:
        wa_messages = (await session.scalars(select(WorkspaceMessage).where(
            WorkspaceMessage.organization_id == organization_id,
            WorkspaceMessage.conversation_id.in_(conv_ids),
        ))).all()
        for msg in wa_messages:
            events.append({
                "timestamp": _utc(msg.created_at),
                "kind": "whatsapp_message",
                "action": f"whatsapp.{msg.direction}",
                "actor_id": msg.author_id or "contact",
                "record_id": msg.id,
                "details": {"status": msg.status, "template_name": msg.template_name},
            })
    events.sort(key=lambda item: (item["timestamp"], item["kind"], item["record_id"]))
    return events


def _matter_visible(matter: WorkspaceMatter | None, permissions: list[str], user_id: str) -> bool:
    if matter is None:
        return False
    if "firm:settings:write" not in permissions and "firm:matters:write" in permissions:
        return matter.responsible_user_id == user_id
    return True


@router.get("/matters/{matter_id}")
async def read_matter(organization_id: str, matter_id: str, session: Session, identity: Identity):
    permissions = await scope(session, identity, organization_id, "firm:enquiries:read")
    matter = await session.scalar(select(WorkspaceMatter).where(
        WorkspaceMatter.organization_id == organization_id, WorkspaceMatter.id == matter_id,
    ))
    if not _matter_visible(matter, permissions, identity.user_id):
        raise HTTPException(404, "Matter not found.")
    doc_stmt = select(WorkspaceDocument).join(
        WorkspaceMatterEvidence,
        (WorkspaceMatterEvidence.organization_id == WorkspaceDocument.organization_id)
        & (WorkspaceMatterEvidence.document_id == WorkspaceDocument.id),
    ).where(
        WorkspaceMatterEvidence.organization_id == organization_id,
        WorkspaceMatterEvidence.matter_id == matter_id,
    )
    if "firm:settings:write" not in permissions:
        doc_stmt = doc_stmt.where(WorkspaceDocument.access_category == "firm")
    evidence = (await session.scalars(doc_stmt.order_by(WorkspaceDocument.filename, WorkspaceDocument.id))).all()
    return {
        **MatterResult.model_validate(matter).model_dump(),
        "evidence": [{"id": doc.id, "filename": doc.filename, "sha256": doc.sha256,
                      "access_category": doc.access_category} for doc in evidence],
    }


@router.post("/matters/{matter_id}/evidence", status_code=201)
async def link_matter_evidence(
    organization_id: str, matter_id: str, data: EvidenceLinkInput, session: Session, identity: Identity,
):
    permissions = await scope(session, identity, organization_id, "firm:matters:write", write=True)
    matter = await session.scalar(select(WorkspaceMatter).where(
        WorkspaceMatter.organization_id == organization_id, WorkspaceMatter.id == matter_id,
    ))
    if not _matter_visible(matter, permissions, identity.user_id):
        raise HTTPException(404, "Matter not found.")
    doc_stmt = select(WorkspaceDocument).where(
        WorkspaceDocument.organization_id == organization_id, WorkspaceDocument.id == data.document_id,
    )
    if "firm:settings:write" not in permissions:
        doc_stmt = doc_stmt.where(WorkspaceDocument.access_category == "firm")
    doc = await session.scalar(doc_stmt)
    if doc is None:
        raise HTTPException(404, "Document not found.")
    existing = await session.get(WorkspaceMatterEvidence, (organization_id, matter_id, doc.id))
    if existing is None:
        session.add(WorkspaceMatterEvidence(
            organization_id=organization_id, matter_id=matter_id, document_id=doc.id, added_by=identity.user_id,
        ))
        audit(session, organization_id, identity, matter_id, "matter.evidence_linked", {"document_id": doc.id})
        await session.commit()
    return {"matter_id": matter_id, "document_id": doc.id, "filename": doc.filename}
