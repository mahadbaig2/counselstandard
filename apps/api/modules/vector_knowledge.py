"""Private Supabase pgvector retrieval. Approval and content versions gate every read."""
from __future__ import annotations

import hashlib
import json
import math
from uuid import uuid4

import httpx
from sqlalchemy import select, text

from apps.api.core.config import Settings
from apps.api.db.models import ApprovedKnowledge


def chunks(content: str) -> list[str]:
    # Bounded overlapping windows retain material beyond the first page.
    return [content[start:start + 1400].strip() for start in range(0, len(content), 1200)
            if content[start:start + 1400].strip()]


def embedding_inputs(source: ApprovedKnowledge, content: list[str]) -> list[str]:
    # Customer question aliases improve recall for terse questions. These hints
    # affect vector ranking only: retrieved/quoted text remains the answer body.
    # Never embed source URLs, internal review notes or commercial registers.
    metadata = source.review_metadata or {}
    questions = metadata.get("questions", [])
    hints = "\n".join(q[:200] for q in questions[:10] if isinstance(q, str)) if isinstance(questions, list) else ""
    prefix = f"Topic: {source.title}\nCustomer questions:\n{hints}\nAnswer:\n" if hints else ""
    return [prefix + body for body in content]


async def embed(settings: Settings, texts: list[str]) -> list[list[float]]:
    if not settings.rag_enabled or not settings.embedding_api_key:
        raise ValueError("Vector knowledge is not configured")
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(settings.embedding_api_url,
            headers={"Authorization": f"Bearer {settings.embedding_api_key}"},
            json={"model": settings.embedding_model, "input": texts, "dimensions": 1536})
        if not response.is_success:
            raise ValueError("Embedding provider is unavailable; no source was approved")
        data = response.json()
    rows = sorted(data.get("data", []), key=lambda row: row.get("index", -1))
    vectors = [row.get("embedding", []) for row in rows]
    if len(vectors) != len(texts) or any(len(v) != 1536 or any(
            not isinstance(n, (float, int)) or not math.isfinite(n) for n in v) for v in vectors):
        raise ValueError("Embedding dimensions or response are invalid")
    return vectors


async def ingest(session, settings: Settings, source: ApprovedKnowledge) -> int:
    if session.bind.dialect.name != "postgresql":
        raise ValueError("Vector ingestion requires the Supabase PostgreSQL database")
    digest = source.content_sha256
    content = chunks(source.content)
    inputs = embedding_inputs(source, content)
    vectors = []
    for start in range(0, len(content), 16):
        vectors.extend(await embed(settings, inputs[start:start + 16]))
    # Only replace the index after all embedding calls succeeded. Caller commits
    # atomically with approval. Concurrent source edits must be retried.
    await session.flush()  # Preserve new review metadata before refreshing the locked source.
    await session.refresh(source, with_for_update=True)
    if source.content_sha256 != digest:
        raise ValueError("Source changed during embedding; retry approval")
    await session.execute(text("DELETE FROM knowledge_private.chunks WHERE source_id = :id"), {"id": source.id})
    for ordinal, (body, vector) in enumerate(zip(content, vectors)):
        await session.execute(text("""INSERT INTO knowledge_private.chunks
            (id, source_id, content_sha256, ordinal, content, embedding, model, is_mock)
            VALUES (:id,:source,:digest,:ordinal,:body,CAST(:vector AS extensions.vector),:model,:mock)"""),
            {"id": str(uuid4()), "source": source.id, "digest": digest, "ordinal": ordinal,
             "body": body, "vector": json.dumps(vector), "model": settings.embedding_model,
             "mock": source.source_path.startswith("mock:")})
    return len(content)


async def retrieve(session, settings: Settings, query: str, *, is_test: bool = False) -> list[dict]:
    if not settings.rag_enabled:
        return []
    from apps.api.modules.reply_policy import service_overview_requested
    from apps.api.modules.conversation_intake import fee_question
    exact_path = "website:counsel-services-overview" if service_overview_requested(query) else "curated:counsel-fees" if fee_question(query) else None
    if not exact_path:
        import re
        if re.search(r"\bproperty\b", query, re.I):
            exact_path = "website:counsel-page-commercial-law-property-title-due-diligence"
        elif re.search(r"\brefusals?\b", query, re.I) and re.search(r"\b(help|service|work|how)\b", query, re.I):
            exact_path = "website:counsel-page-uk-refusals-uk-visit-visa-refusal-assistance"
    if exact_path:
        overview = await session.scalar(select(ApprovedKnowledge).where(
            ApprovedKnowledge.source_path == exact_path, ApprovedKnowledge.state == "approved"))
        if overview:
            return [{"id": overview.id, "source_id": overview.id, "content": overview.content,
                     "content_sha256": overview.content_sha256, "is_mock": False, "title": overview.title,
                     "source_path": overview.source_path, "similarity": 1.0}]
    vector = (await embed(settings, [query[:5000]]))[0]
    rows = (await session.execute(text("""SELECT c.id, c.source_id, c.content,
        c.content_sha256, c.is_mock, k.title, k.source_path,
        1 - (c.embedding OPERATOR(extensions.<=>) CAST(:vector AS extensions.vector)) AS similarity
        FROM knowledge_private.chunks c JOIN public.approved_knowledge k ON k.id = c.source_id
        WHERE k.state = 'approved' AND k.content_sha256 = c.content_sha256 AND c.model = :model
          AND (NOT c.is_mock OR :allow_mock)
          AND 1 - (c.embedding OPERATOR(extensions.<=>) CAST(:vector AS extensions.vector)) >= :threshold
        ORDER BY c.embedding OPERATOR(extensions.<=>) CAST(:vector AS extensions.vector) LIMIT 4"""),
        {"vector": json.dumps(vector), "model": settings.embedding_model,
         "allow_mock": is_test and settings.rag_mock_enabled, "threshold": settings.rag_min_similarity})).mappings().all()
    return [dict(row) for row in rows]


async def evidence_current(session, sources: list[dict]) -> bool:
    for source in sources:
        row = await session.scalar(select(ApprovedKnowledge).where(
            ApprovedKnowledge.id == source["source_id"], ApprovedKnowledge.state == "approved",
            ApprovedKnowledge.content_sha256 == source["content_sha256"]))
        if not row:
            return False
    return True


async def save_draft(session, title: str, path: str, content: str) -> ApprovedKnowledge:
    content = content.strip()
    if not content:
        raise ValueError("Knowledge text must not be empty")
    digest = hashlib.sha256(content.encode()).hexdigest()
    row = await session.scalar(select(ApprovedKnowledge).where(ApprovedKnowledge.source_path == path))
    if row and row.content_sha256 == digest:
        return row
    if not row:
        row = ApprovedKnowledge(title=title, source_path=path, content=content, content_sha256=digest)
        session.add(row)
    else:
        row.title, row.content, row.content_sha256 = title, content, digest
    row.state, row.approved_by, row.approved_at = "draft", None, None
    await session.flush()
    return row
