"""Tenant document upload, magic-byte validation, scanning, versioning, and authorized downloads."""

import base64
import binascii
import hashlib
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import undefer

from apps.api.core.config import load_settings
from apps.api.db.workspace_crm import (
    WorkspaceContact, WorkspaceDocument, WorkspaceDocumentText, WorkspaceEnquiry, WorkspaceMatter,
)
from apps.api.modules.providers import scanner as scanner_provider
from apps.api.modules.workspace_jobs import enqueue
from apps.api.routers.workspace_crm import Identity, Session, ShortText, audit, scope

router = APIRouter(prefix="/api/workspaces/{organization_id}/documents", tags=["firm documents"])
Access = Literal["firm", "owner"]
RecordType = Literal["contact", "enquiry", "matter"]
MODELS = {"contact": WorkspaceContact, "enquiry": WorkspaceEnquiry, "matter": WorkspaceMatter}
MAX_BYTES = 10 * 1024 * 1024
ALLOWED_EXTS = (".txt", ".pdf", ".docx", ".png", ".jpg", ".jpeg")


def _detect_mime_from_magic(raw: bytes, filename: str) -> str:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        if not raw.startswith(b"%PDF-"):
            raise HTTPException(422, "File content does not match PDF format.")
        return "application/pdf"
    if lower.endswith(".png"):
        if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
            raise HTTPException(422, "File content does not match PNG format.")
        return "image/png"
    if lower.endswith((".jpg", ".jpeg")):
        if not raw.startswith(b"\xff\xd8\xff"):
            raise HTTPException(422, "File content does not match JPEG format.")
        return "image/jpeg"
    if lower.endswith(".docx"):
        if not raw.startswith(b"PK\x03\x04"):
            raise HTTPException(422, "File content does not match DOCX format.")
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    try:
        text = raw.decode("utf-8")
    except UnicodeError:
        raise HTTPException(422, "Upload a valid UTF-8 text file.") from None
    if not text.strip() or "\x00" in text:
        raise HTTPException(422, "Upload a non-empty UTF-8 text file.")
    return "text/plain"


class DocumentUpload(BaseModel):
    filename: ShortText
    original_base64: str = Field(max_length=((MAX_BYTES + 2) // 3) * 4)
    access_category: Access
    record_type: RecordType | None = None
    record_id: str | None = Field(default=None, min_length=36, max_length=36)
    supersedes_id: str | None = Field(default=None, min_length=36, max_length=36)

    @model_validator(mode="after")
    def validate_metadata(self):
        if (self.record_type is None) != (self.record_id is None):
            raise ValueError("Choose a record type and an ID together.")
        if not self.filename.lower().endswith(ALLOWED_EXTS) or any(
            char in "/\\" or ord(char) < 32 for char in self.filename
        ):
            raise ValueError("Upload a .txt, .pdf, .docx, .png, or .jpeg file with a valid filename.")
        return self


class DocumentResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    filename: str
    mime_type: str
    sha256: str
    uploaded_by: str
    access_category: Access
    version: int
    supersedes_id: str | None
    scan_status: str
    contact_id: str | None
    enquiry_id: str | None
    matter_id: str | None


@router.get("", response_model=list[DocumentResult])
async def documents(organization_id: str, session: Session, identity: Identity,
                    offset: Annotated[int, Query(ge=0)] = 0):
    permissions = await scope(session, identity, organization_id, "firm:enquiries:read")
    statement = select(WorkspaceDocument).where(WorkspaceDocument.organization_id == organization_id)
    if "firm:settings:write" not in permissions:
        statement = statement.where(WorkspaceDocument.access_category == "firm")
    return (await session.scalars(statement.order_by(
        WorkspaceDocument.created_at.desc(), WorkspaceDocument.id,
    ).offset(offset).limit(50))).all()


@router.post("", response_model=DocumentResult, status_code=201)
async def upload(organization_id: str, data: DocumentUpload, session: Session, identity: Identity):
    permissions = await scope(session, identity, organization_id, "firm:enquiries:write", write=True)
    if data.access_category == "owner" and "firm:settings:write" not in permissions:
        raise HTTPException(403, "Only firm owners can add owner-only documents.")
    try:
        original = base64.b64decode(data.original_base64, validate=True)
    except binascii.Error:
        raise HTTPException(422, "Upload a valid base64-encoded file.") from None
    if not original or len(original) > MAX_BYTES:
        raise HTTPException(422, "Upload a non-empty file up to 10 MB.")

    mime_type = _detect_mime_from_magic(original, data.filename)

    version = 1
    if data.supersedes_id:
        previous = await session.scalar(select(WorkspaceDocument).where(
            WorkspaceDocument.organization_id == organization_id,
            WorkspaceDocument.id == data.supersedes_id,
        ))
        if previous is None:
            raise HTTPException(404, "Previous document version not found.")
        version = previous.version + 1

    link = {}
    if data.record_type:
        record = MODELS[data.record_type]
        if await session.scalar(select(record.id).where(record.id == data.record_id,
                                                        record.organization_id == organization_id)) is None:
            raise HTTPException(404, "Linked record not found.")
        link[data.record_type + "_id"] = data.record_id

    settings = load_settings()
    scan_status = await scanner_provider.scan_bytes(original, data.filename, scanner_url=settings.scanner_url)
    if scan_status == "rejected":
        raise HTTPException(422, "Document failed security scanning and was rejected.")

    item = WorkspaceDocument(
        organization_id=organization_id,
        filename=data.filename,
        mime_type=mime_type,
        original=original,
        uploaded_by=identity.user_id,
        access_category=data.access_category,
        sha256=hashlib.sha256(original).hexdigest(),
        version=version,
        supersedes_id=data.supersedes_id,
        scan_status=scan_status,
        **link,
    )
    session.add(item)
    await session.flush()
    if scan_status == "clean":
        await enqueue(
            session, organization_id, "document.extract", {"document_id": item.id},
            idempotency_key=f"doc:extract:{item.id}",
        )
    audit(session, organization_id, identity, item.id, "document.uploaded", {
        "access_category": data.access_category, "mime_type": mime_type,
        "version": version, "scan_status": scan_status,
    })
    await session.commit()
    return item


@router.get("/{document_id}/original")
async def download(organization_id: str, document_id: str, session: Session, identity: Identity):
    permissions = await scope(session, identity, organization_id, "firm:enquiries:read")
    statement = select(WorkspaceDocument).where(
        WorkspaceDocument.organization_id == organization_id, WorkspaceDocument.id == document_id,
    )
    if "firm:settings:write" not in permissions:
        statement = statement.where(WorkspaceDocument.access_category == "firm")
    item = await session.scalar(statement.options(undefer(WorkspaceDocument.original)))
    if item is None:
        raise HTTPException(404, "Document not found.")
    if item.scan_status == "rejected":
        raise HTTPException(409, "This document was rejected by security scanning.")
    return Response(item.original, media_type="application/octet-stream", headers={
        "Content-Disposition": "attachment; filename*=UTF-8''" + quote(item.filename, safe=""),
        "X-Content-Type-Options": "nosniff",
    })


@router.get("/{document_id}/text")
async def extracted_text(organization_id: str, document_id: str, session: Session, identity: Identity):
    permissions = await scope(session, identity, organization_id, "firm:enquiries:read")
    statement = select(WorkspaceDocument).where(
        WorkspaceDocument.organization_id == organization_id, WorkspaceDocument.id == document_id,
    )
    if "firm:settings:write" not in permissions:
        statement = statement.where(WorkspaceDocument.access_category == "firm")
    item = await session.scalar(statement)
    if item is None:
        raise HTTPException(404, "Document not found.")
    if item.scan_status != "clean":
        raise HTTPException(409, "Document preview and indexing are unavailable until malware scan is clean.")
    text_row = await session.scalar(select(WorkspaceDocumentText).where(
        WorkspaceDocumentText.organization_id == organization_id,
        WorkspaceDocumentText.document_id == document_id,
    ).order_by(WorkspaceDocumentText.created_at.desc()))
    return {
        "document_id": item.id,
        "version": item.version,
        "scan_status": item.scan_status,
        "source": text_row.source if text_row else None,
        "text": text_row.text if text_row else None,
    }
