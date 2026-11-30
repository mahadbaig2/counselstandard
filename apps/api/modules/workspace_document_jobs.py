"""Document text extraction and firm-scoped chunk indexing."""

from sqlalchemy import delete, select
from sqlalchemy.orm import undefer

from apps.api.core.config import load_settings
from apps.api.db.workspace_crm import (
    WorkspaceDocument, WorkspaceDocumentText, WorkspaceJob, WorkspaceKnowledgeChunk,
)


def chunk_text(text: str, *, size: int = 800, overlap: int = 120) -> list[str]:
    cleaned = text.strip()
    if not cleaned:
        return []
    chunks = []
    start = 0
    while start < len(cleaned):
        end = start + size
        chunks.append(cleaned[start:end])
        if end >= len(cleaned):
            break
        start = max(start + 1, end - overlap)
    return chunks


async def index_chunks(
    session,
    *,
    organization_id: str,
    source_type: str,
    source_id: str,
    version: int,
    text: str,
    access_category: str = "firm",
) -> None:
    await session.execute(delete(WorkspaceKnowledgeChunk).where(
        WorkspaceKnowledgeChunk.organization_id == organization_id,
        WorkspaceKnowledgeChunk.source_type == source_type,
        WorkspaceKnowledgeChunk.source_id == source_id,
    ))
    for piece in chunk_text(text):
        session.add(WorkspaceKnowledgeChunk(
            organization_id=organization_id,
            source_type=source_type,
            source_id=source_id,
            version=version,
            chunk_text=piece,
            access_category=access_category,
        ))


async def handle_document_extract(session, job: WorkspaceJob) -> str:
    payload = job.payload or {}
    org_id = job.organization_id
    doc = await session.scalar(
        select(WorkspaceDocument)
        .where(WorkspaceDocument.organization_id == org_id, WorkspaceDocument.id == payload.get("document_id"))
        .options(undefer(WorkspaceDocument.original))
    )
    if doc is None:
        return "succeeded"
    if doc.scan_status != "clean":
        job.last_error = "Document scan is not clean."
        return "blocked"

    source = "original"
    extracted = ""
    if doc.mime_type == "text/plain":
        extracted = doc.original.decode("utf-8", errors="replace")
    else:
        settings = load_settings()
        if not (settings.cpu_ocr_enabled or settings.baidu_ocr_enabled):
            job.last_error = "OCR is not configured for non-text documents."
            return "blocked"
        source = "ocr"
        from apps.api.modules import document_ocr
        result = await document_ocr.extract_text(doc.original, doc.mime_type, settings)
        extracted = str(result.get("text") or "")

    existing = await session.scalar(select(WorkspaceDocumentText).where(
        WorkspaceDocumentText.organization_id == org_id,
        WorkspaceDocumentText.document_id == doc.id,
        WorkspaceDocumentText.source == source,
    ))
    if existing is None:
        session.add(WorkspaceDocumentText(
            organization_id=org_id, document_id=doc.id, source=source, text=extracted,
        ))
    else:
        existing.text = extracted

    if extracted.strip():
        await index_chunks(
            session,
            organization_id=org_id,
            source_type="document",
            source_id=doc.id,
            version=doc.version,
            text=extracted,
            access_category=doc.access_category,
        )
    return "succeeded"
