"""Management-approved, read-only SharePoint knowledge for agent drafts."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.api.core.config import Settings
from apps.api.db.models import ApprovedKnowledge
from apps.api.modules.provider_clients import SharePointClient


def allowed_paths(settings: Settings) -> set[str]:
    try:
        paths = json.loads(settings.knowledge_sharepoint_paths)
    except ValueError as exc:
        raise ValueError("KNOWLEDGE_SHAREPOINT_PATHS must be a JSON array") from exc
    if (not isinstance(paths, list) or len(paths) > 50 or
            not all(isinstance(path, str) and path.startswith("/") and
                    path.lower().endswith((".md", ".txt")) for path in paths)):
        raise ValueError("KNOWLEDGE_SHAREPOINT_PATHS must list exact text-document paths")
    return set(paths)


async def import_source(session: AsyncSession, settings: Settings, path: str) -> ApprovedKnowledge:
    if path not in allowed_paths(settings):
        raise ValueError("Knowledge source is not in the approved path allowlist")
    if not settings.composio_api_key or not settings.composio_sharepoint_account_id:
        raise ValueError("Composio SharePoint connection is not configured")
    client = SharePointClient(settings.composio_api_key, settings.composio_sharepoint_account_id,
                              settings.sharepoint_site_name or "", "")
    text = await client.read_approved_text(path)
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    row = (await session.execute(select(ApprovedKnowledge).where(
        ApprovedKnowledge.source_path == path))).scalars().first()
    if row and row.content_sha256 == digest:
        row.synced_at = datetime.now(timezone.utc)
        return row
    if not row:
        row = ApprovedKnowledge(title=path.rsplit("/", 1)[-1], source_path=path,
                                content=text, content_sha256=digest, state="draft")
        session.add(row)
    else:
        row.content = text
        row.content_sha256 = digest
        row.state = "draft"
        row.approved_by = None
        row.approved_at = None
    row.synced_at = datetime.now(timezone.utc)
    await session.flush()
    return row


async def relevant_approved_text(session: AsyncSession, message: str) -> list[str]:
    rows = (await session.execute(select(ApprovedKnowledge).where(
        ApprovedKnowledge.state == "approved").limit(100))).scalars().all()
    query_terms = set(re.findall(r"[a-zA-Z]{4,}", message.lower()))
    ranked = []
    for row in rows:
        title_terms = set(re.findall(r"[a-zA-Z]{4,}", row.title.lower()))
        body_terms = set(re.findall(r"[a-zA-Z]{4,}", row.content[:3000].lower()))
        score = len(query_terms & title_terms) * 3 + len(query_terms & body_terms)
        if score:
            ranked.append((score, row))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return [f"Approved SharePoint source: {row.source_path}\n{row.content[:2500]}"
            for _, row in ranked[:3]]
