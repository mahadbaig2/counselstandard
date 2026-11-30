"""Firm data export, supervised CSV contact import, and workspace closure requests."""

import csv
import io
import json
import re
from datetime import timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select

from apps.api.db.models import FirmSettingsAudit, utcnow
from apps.api.db.workspace_crm import (
    WorkspaceClosureRequest, WorkspaceContact, WorkspaceCrmAudit, WorkspaceDocument,
    WorkspaceEnquiry, WorkspaceExport, WorkspaceMatter, WorkspaceMessage, WorkspaceOrganisation,
)
from apps.api.routers.workspace_crm import (
    Identity, Session, audit, normalize_email, normalize_phone, scope,
)

router = APIRouter(prefix="/api/workspaces/{organization_id}", tags=["firm data operations"])
MAX_CSV_BYTES = 1_048_576
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class CsvDryRunInput(BaseModel):
    csv_text: str = Field(min_length=1, max_length=MAX_CSV_BYTES)


class CsvCommitInput(CsvDryRunInput):
    confirmed_rows: list[int] = Field(default_factory=list, max_length=5000)


class ClosureRequestInput(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None


def _utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _iso(value):
    if value is None:
        return None
    return _utc(value).isoformat()


@router.get("/exports")
async def list_exports(organization_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write")
    rows = (await session.scalars(select(WorkspaceExport).where(
        WorkspaceExport.organization_id == organization_id,
    ).order_by(WorkspaceExport.created_at.desc(), WorkspaceExport.id).limit(20))).all()
    now = utcnow()
    return [{
        "id": row.id,
        "status": row.status,
        "requested_by": row.requested_by,
        "created_at": _utc(row.created_at),
        "expires_at": _utc(row.expires_at),
        "expired": _utc(row.expires_at) <= now,
    } for row in rows]


@router.post("/exports", status_code=201)
async def create_export(organization_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write", write=True)
    orgs = (await session.scalars(select(WorkspaceOrganisation).where(
        WorkspaceOrganisation.organization_id == organization_id,
    ))).all()
    contacts = (await session.scalars(select(WorkspaceContact).where(
        WorkspaceContact.organization_id == organization_id,
    ))).all()
    enquiries = (await session.scalars(select(WorkspaceEnquiry).where(
        WorkspaceEnquiry.organization_id == organization_id,
    ))).all()
    matters = (await session.scalars(select(WorkspaceMatter).where(
        WorkspaceMatter.organization_id == organization_id,
    ))).all()
    docs = (await session.scalars(select(WorkspaceDocument).where(
        WorkspaceDocument.organization_id == organization_id,
    ))).all()
    messages = (await session.scalars(select(WorkspaceMessage).where(
        WorkspaceMessage.organization_id == organization_id,
    ).order_by(WorkspaceMessage.created_at, WorkspaceMessage.id))).all()
    crm_audit = (await session.scalars(select(WorkspaceCrmAudit).where(
        WorkspaceCrmAudit.organization_id == organization_id,
    ).order_by(WorkspaceCrmAudit.created_at, WorkspaceCrmAudit.id))).all()
    settings_audit = (await session.scalars(select(FirmSettingsAudit).where(
        FirmSettingsAudit.organization_id == organization_id,
    ).order_by(FirmSettingsAudit.created_at, FirmSettingsAudit.id))).all()

    now = utcnow()
    payload = {
        "organization_id": organization_id,
        "exported_at": now.isoformat(),
        "organisations": [{
            "id": row.id, "name": row.name, "registration_number": row.registration_number,
            "version": row.version, "created_at": _iso(row.created_at),
        } for row in orgs],
        "contacts": [{
            "id": row.id, "full_name": row.full_name, "email": row.email, "phone": row.phone,
            "organisation_id": row.organisation_id, "preferred_channel": row.preferred_channel,
            "consent_whatsapp": row.consent_whatsapp, "consent_email": row.consent_email,
            "opted_out_at": _iso(row.opted_out_at), "merged_into_id": row.merged_into_id,
            "version": row.version, "created_at": _iso(row.created_at),
        } for row in contacts],
        "enquiries": [{
            "id": row.id, "contact_id": row.contact_id, "original_request": row.original_request,
            "source_channel": row.source_channel, "stage": row.stage, "priority": row.priority,
            "next_action": row.next_action, "assigned_user_id": row.assigned_user_id,
            "due_at": _iso(row.due_at), "service_id": row.service_id, "blocker": row.blocker,
            "awaiting_client": row.awaiting_client, "first_response_at": _iso(row.first_response_at),
            "version": row.version, "created_at": _iso(row.created_at),
        } for row in enquiries],
        "matters": [{
            "id": row.id, "enquiry_id": row.enquiry_id, "responsible_user_id": row.responsible_user_id,
            "reference": row.reference, "evidence_reference": row.evidence_reference,
            "handoff_note": row.handoff_note, "status": row.status, "created_at": _iso(row.created_at),
        } for row in matters],
        "documents": [{
            "id": row.id, "filename": row.filename, "sha256": row.sha256,
            "access_category": row.access_category, "uploaded_by": row.uploaded_by,
            "contact_id": row.contact_id, "enquiry_id": row.enquiry_id, "matter_id": row.matter_id,
            "created_at": _iso(row.created_at),
        } for row in docs],
        "messages": [{
            "id": row.id, "conversation_id": row.conversation_id, "direction": row.direction,
            "body": row.body, "status": row.status, "template_name": row.template_name,
            "created_at": _iso(row.created_at),
        } for row in messages],
        "audit": [
            *[{
                "id": row.id, "kind": "crm", "entity_id": row.entity_id, "actor_id": row.actor_id,
                "action": row.action, "changes": row.changes, "created_at": _iso(row.created_at),
            } for row in crm_audit],
            *[{
                "id": row.id, "kind": "settings", "entity_id": row.organization_id, "actor_id": row.actor_id,
                "action": "firm.settings_updated", "changes": row.after_state, "created_at": _iso(row.created_at),
            } for row in settings_audit],
        ],
    }
    export_row = WorkspaceExport(
        organization_id=organization_id,
        requested_by=identity.user_id,
        status="ready",
        payload=payload,
        expires_at=now + timedelta(hours=24),
    )
    session.add(export_row)
    await session.flush()
    audit(session, organization_id, identity, export_row.id, "export.created", {
        "contacts": len(contacts), "enquiries": len(enquiries), "matters": len(matters), "documents": len(docs),
    })
    await session.commit()
    return {
        "id": export_row.id,
        "status": export_row.status,
        "expires_at": _utc(export_row.expires_at),
    }


@router.get("/exports/{export_id}")
async def download_export(organization_id: str, export_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write", write=True)
    export_row = await session.scalar(select(WorkspaceExport).where(
        WorkspaceExport.organization_id == organization_id, WorkspaceExport.id == export_id,
    ))
    if export_row is None:
        raise HTTPException(404, "Export not found.")
    if _utc(export_row.expires_at) <= utcnow():
        raise HTTPException(410, "This export has expired. Generate a new export.")
    audit(session, organization_id, identity, export_row.id, "export.downloaded", {})
    await session.commit()
    return Response(
        content=json.dumps(export_row.payload, indent=2),
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="firm-export-{export_row.id}.json"',
            "X-Content-Type-Options": "nosniff",
        },
    )


async def _parse_and_validate_csv(session, organization_id: str, csv_text: str):
    if len(csv_text.encode("utf-8")) > MAX_CSV_BYTES:
        raise HTTPException(413, "CSV exceeds the 1 MB limit.")
    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames or "full_name" not in [f.strip() for f in reader.fieldnames if f]:
        raise HTTPException(422, "CSV must include a full_name header.")

    existing_contacts = (await session.scalars(select(WorkspaceContact).where(
        WorkspaceContact.organization_id == organization_id,
        WorkspaceContact.merged_into_id.is_(None),
    ))).all()
    by_email: dict[str, list[str]] = {}
    by_phone: dict[str, list[str]] = {}
    for contact in existing_contacts:
        if contact.normalized_email:
            by_email.setdefault(contact.normalized_email, []).append(contact.id)
        if contact.normalized_phone:
            by_phone.setdefault(contact.normalized_phone, []).append(contact.id)

    seen_emails: set[str] = set()
    seen_phones: set[str] = set()
    rows = []
    for index, raw in enumerate(reader):
        clean = {str(k).strip(): (v or "").strip() for k, v in raw.items() if k is not None}
        full_name = clean.get("full_name", "")
        email = clean.get("email", "") or None
        phone = clean.get("phone", "") or None
        organisation = clean.get("organisation", "") or None
        reasons: list[str] = []
        status = "new"
        dup_ids: list[str] = []

        if not full_name or len(full_name) > 255:
            status = "invalid"
            reasons.append("full_name must be between 1 and 255 characters.")
        if email and (len(email) > 255 or not EMAIL_RE.fullmatch(email)):
            status = "invalid"
            reasons.append("Invalid email address.")
        if phone and len(phone) > 50:
            status = "invalid"
            reasons.append("Phone exceeds 50 characters.")

        norm_email = normalize_email(email)
        norm_phone = normalize_phone(phone)
        if status != "invalid":
            if norm_email:
                if norm_email in by_email:
                    dup_ids.extend(by_email[norm_email])
                    reasons.append("Matches existing contact email.")
                if norm_email in seen_emails:
                    reasons.append("Duplicate email in CSV.")
                seen_emails.add(norm_email)
            if norm_phone:
                if norm_phone in by_phone:
                    dup_ids.extend(by_phone[norm_phone])
                    reasons.append("Matches existing contact phone.")
                if norm_phone in seen_phones:
                    reasons.append("Duplicate phone in CSV.")
                seen_phones.add(norm_phone)
            if reasons:
                status = "duplicate_candidate"

        rows.append({
            "row_index": index,
            "status": status,
            "reasons": reasons,
            "duplicate_contact_ids": sorted(set(dup_ids)),
            "full_name": full_name,
            "email": email,
            "phone": phone,
            "organisation": organisation,
            "normalized_email": norm_email,
            "normalized_phone": norm_phone,
        })
    return rows


@router.post("/imports/contacts:dry-run")
async def dry_run_contact_import(organization_id: str, data: CsvDryRunInput, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write")
    rows = await _parse_and_validate_csv(session, organization_id, data.csv_text)
    return {
        "rows": [{
            "row_index": row["row_index"],
            "status": row["status"],
            "reasons": row["reasons"],
            "duplicate_contact_ids": row["duplicate_contact_ids"],
            "full_name": row["full_name"],
            "email": row["email"],
            "phone": row["phone"],
            "organisation": row["organisation"],
        } for row in rows],
    }


@router.post("/imports/contacts:commit", status_code=201)
async def commit_contact_import(organization_id: str, data: CsvCommitInput, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:settings:write", write=True)
    rows = await _parse_and_validate_csv(session, organization_id, data.csv_text)
    selected = set(data.confirmed_rows)

    existing_orgs = {
        org.name.strip().lower(): org.id
        for org in (await session.scalars(select(WorkspaceOrganisation).where(
            WorkspaceOrganisation.organization_id == organization_id,
        ))).all()
    }
    inserted_ids: list[str] = []
    failed_rows: list[dict] = []
    skipped_count = 0

    for row in rows:
        if row["row_index"] not in selected:
            skipped_count += 1
            continue
        if row["status"] == "invalid":
            failed_rows.append({"row_index": row["row_index"], "reasons": row["reasons"]})
            continue
        org_id = None
        if row["organisation"]:
            key = row["organisation"].strip().lower()
            org_id = existing_orgs.get(key)
            if org_id is None:
                org = WorkspaceOrganisation(organization_id=organization_id, name=row["organisation"][:255])
                session.add(org)
                await session.flush()
                org_id = org.id
                existing_orgs[key] = org_id
        contact = WorkspaceContact(
            organization_id=organization_id,
            full_name=row["full_name"],
            email=row["email"],
            phone=row["phone"],
            organisation_id=org_id,
            normalized_email=row["normalized_email"],
            normalized_phone=row["normalized_phone"],
        )
        session.add(contact)
        await session.flush()
        inserted_ids.append(contact.id)

    audit(session, organization_id, identity, organization_id, "contacts.imported", {
        "inserted_count": len(inserted_ids),
        "skipped_count": skipped_count,
        "failed_count": len(failed_rows),
    })
    await session.commit()
    return {
        "inserted_count": len(inserted_ids),
        "skipped_count": skipped_count,
        "failed_rows": failed_rows,
        "contact_ids": inserted_ids,
    }


@router.get("/closure-request")
async def get_closure_requests(organization_id: str, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:billing:manage")
    rows = (await session.scalars(select(WorkspaceClosureRequest).where(
        WorkspaceClosureRequest.organization_id == organization_id,
    ).order_by(WorkspaceClosureRequest.created_at.desc()))).all()
    return [{
        "id": row.id,
        "status": row.status,
        "reason": row.reason,
        "requested_by": row.requested_by,
        "created_at": _utc(row.created_at),
    } for row in rows]


@router.post("/closure-request", status_code=201)
async def request_closure(organization_id: str, data: ClosureRequestInput, session: Session, identity: Identity):
    await scope(session, identity, organization_id, "firm:billing:manage", write=True)
    row = WorkspaceClosureRequest(
        organization_id=organization_id, requested_by=identity.user_id, reason=data.reason,
    )
    session.add(row)
    await session.flush()
    audit(session, organization_id, identity, row.id, "firm.closure_requested", {"status": row.status})
    await session.commit()
    return {
        "id": row.id,
        "status": row.status,
        "reason": row.reason,
        "created_at": _utc(row.created_at),
    }
