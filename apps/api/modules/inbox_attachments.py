"""Staff presentation of originals; extraction text remains agent-only."""
import base64
import hashlib
import re
from urllib.parse import urlsplit, unquote

from fastapi import HTTPException
from sqlalchemy import select
from apps.api.db.models import ProviderEvent, ProviderJob, EnquiryDocument

MIMES = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png", "image/bmp": ".bmp"}

def is_upload(row):
    return row.direction == "inbound" and row.kind in {"image", "document"}

async def present_messages(session, rows):
    ids = [r.provider_message_id for r in rows if is_upload(r)]
    events = (await session.scalars(select(ProviderEvent).where(
        ProviderEvent.provider == "whatsapp", ProviderEvent.resource_id.in_(ids)))).all() if ids else []
    payloads = {e.resource_id: e.payload for e in events}
    result = []
    for row in rows:
        item = {"id": row.id, "direction": row.direction, "kind": row.kind,
                "body": row.body, "state": row.state, "created_at": row.created_at}
        if is_upload(row):
            payload = payloads.get(row.provider_message_id, {})
            # Legacy payload.body may also contain OCR: never use it as a caption.
            item["body"] = payload.get("caption") if isinstance(payload.get("caption"), str) else None
            item["attachment"] = {"filename": filename(payload, row.kind),
                "mime_type": payload.get("mime_type"),
                "url": f"/api/agent-control/conversations/{row.conversation_id}/messages/{row.id}/attachment"}
        result.append(item)
    return result

def filename(payload, kind):
    name = payload.get("filename")
    if isinstance(name, str) and name.strip():
        return re.sub(r'[\\/\x00-\x1f]', '_', name)[:180]
    return ("WhatsApp image" if kind == "image" else "WhatsApp document") + MIMES.get(payload.get("mime_type"), "")

async def original_attachment(session, settings, conversation, message):
    event = await session.scalar(select(ProviderEvent).where(ProviderEvent.provider == "whatsapp",
        ProviderEvent.resource_id == message.provider_message_id))
    payload = event.payload if event else {}
    if (not event or payload.get("from") != conversation.wa_id or
            event.project_id != conversation.phone_number_id or payload.get("mime_type") not in MIMES):
        raise HTTPException(404, "Original attachment is unavailable")
    doc = await session.scalar(select(EnquiryDocument).where(EnquiryDocument.source_provider == "whatsapp",
        EnquiryDocument.source_id == event.resource_id, EnquiryDocument.enquiry_id == conversation.enquiry_id))
    content = None
    if doc:
        job = await session.scalar(select(ProviderJob).where(ProviderJob.job_key == f"whatsapp-file:{doc.id}",
            ProviderJob.enquiry_id == conversation.enquiry_id))
        if job and job.payload.get("content_base64"):
            content = base64.b64decode(job.payload["content_base64"], validate=True)
        elif doc.state == "synced" and doc.sharepoint_web_url:
            from apps.api.modules.provider_clients import SharePointClient
            from apps.api.modules.whatsapp_filing import retrieve
            path = unquote(urlsplit(doc.sharepoint_web_url).path)
            root = f"/sites/{settings.sharepoint_site_name}/{settings.sharepoint_campaign_test_path.strip('/')}"
            if not path.startswith(root + "/") or ".." in path.split("/"):
                raise HTTPException(409, "Stored attachment location needs review")
            client = SharePointClient(settings.composio_api_key, settings.composio_sharepoint_account_id,
                settings.sharepoint_site_name, settings.sharepoint_campaign_test_path)
            content = await retrieve(client, path)
    if content is None:
        from apps.api.modules.meta_client import download_media
        content = await download_media(settings, payload["media_id"])
    if doc and doc.sha256 and hashlib.sha256(content).hexdigest() != doc.sha256:
        raise HTTPException(409, "Attachment verification failed")
    return content, payload["mime_type"], filename(payload, message.kind)
