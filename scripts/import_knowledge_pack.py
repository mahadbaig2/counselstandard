"""Validate and stage SAK customer cards. Never approves or publishes knowledge.

Usage: python scripts/import_knowledge_pack.py PATH [--apply] [--embed-drafts]
PATH is an extracted pack directory. Secrets use the existing environment.
"""
import argparse
import asyncio
import hashlib
import json
import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def validate_pack(directory: Path) -> tuple[list[dict], int]:
    records = json.loads((directory / "03-Import/candidate-records.json").read_text(encoding="utf-8-sig"))
    if not isinstance(records, list):
        raise ValueError("Candidate manifest must be a list")
    selected, seen = [], set()
    for row in records:
        if row.get("entity") != "SAK_PK" or row.get("audience") != "customer":
            continue
        if row.get("state") != "draft" or row.get("approved_by"):
            raise ValueError("Importer accepts draft review packs only")
        title, source, content = (row.get(key) for key in ("title", "source_path", "content"))
        if not all(isinstance(v, str) and v.strip() for v in (title, source, content)):
            raise ValueError("Missing required card fields")
        if len(title) > 255 or len(source) > 1024 or len(content) > 100000 or not source.startswith("curated:sak-"):
            raise ValueError("Card exceeds the SAK import contract")
        if source in seen:
            raise ValueError("Duplicate canonical source path")
        seen.add(source)
        if hashlib.sha256(content.encode()).hexdigest() != row.get("content_sha256"):
            raise ValueError("Card content hash mismatch")
        selected.append(row)
    if not selected:
        raise ValueError("No SAK customer drafts")
    return selected, len(records) - len(selected)


async def apply(records, embed_drafts):
    from apps.api.core.config import load_settings
    from apps.api.db.session import AsyncSessionLocal
    from apps.api.db.models import ApprovedKnowledge
    from apps.api.modules.vector_knowledge import save_draft, ingest
    from apps.api.modules.crm_service import record_audit_event
    from sqlalchemy import select
    settings = load_settings()
    results = []
    for item in records:
        async with AsyncSessionLocal() as session:
            existing = await session.scalar(select(ApprovedKnowledge).where(ApprovedKnowledge.source_path == item["source_path"]))
            if existing and existing.state == "approved":
                raise ValueError("An active source uses this path; review the change before importing")
            row = await save_draft(session, item["title"], item["source_path"], item["content"])
            row.review_metadata = {key: item.get(key) for key in
                ("entity", "audience", "risk", "review_notes", "reviewed_on", "source_refs", "questions")}
            row.review_metadata["reviewed_on_is_research_date"] = True
            await session.flush()
            count = await ingest(session, settings, row) if embed_drafts else 0
            await record_audit_event(session, "system:knowledge-import", "Authorised draft pack import", "cli",
                "stage_knowledge_pack", "approved_knowledge", row.id, None,
                {"state": row.state, "source_path": row.source_path, "content_sha256": row.content_sha256,
                 "embedded_chunks": count, "activated": False}, str(uuid4()))
            await session.commit()
            if row.state != "draft":
                raise RuntimeError("Imported source is not held for review")
            results.append({"id": row.id, "source_path": row.source_path, "state": row.state, "chunks": count})
            print(json.dumps({"staged": len(results), "total": len(records), "state": row.state}), flush=True)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--embed-drafts", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    records, excluded = validate_pack(args.directory)
    print(json.dumps({"valid_sak_drafts": len(records), "excluded_other_entities": excluded, "apply": args.apply}))
    if args.apply:
        from dotenv import load_dotenv
        load_dotenv()
        if sys.platform == "win32":
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        results = asyncio.run(apply(records, args.embed_drafts))
        if args.report:
            args.report.write_text(json.dumps(results, indent=2), encoding="utf-8")
