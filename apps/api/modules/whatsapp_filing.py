"""Durable, verified document filing into the authorised WhatsApp test folder."""
import base64
import hashlib
import re
from urllib.parse import urlsplit, quote

import httpx
from sqlalchemy import select

from apps.api.db.models import EnquiryDocument, ProviderLink
from apps.api.modules.provider_clients import SharePointClient, ProviderError


def enqueue_document(session, settings, document, content, mime_type):
    if not settings.sharepoint_whatsapp_sync_enabled:
        return
    from apps.api.modules.intake_service import _job
    extension = {"application/pdf": ".pdf", "image/jpeg": ".jpg", "image/png": ".png", "image/bmp": ".bmp"}.get(mime_type, ".bin")
    _job(session, f"whatsapp-file:{document.id}", "sharepoint", "file_whatsapp_document",
         document.enquiry_id, {"document_id": document.id,
         "content_base64": base64.b64encode(content).decode("ascii"), "extension": extension})


async def retrieve(client, path, limit=25_000_000):
    result = await client.composio.execute("SHARE_POINT_DOWNLOAD_FILE_BY_SERVER_RELATIVE_URL", {
        "site_name": client.site_name, "server_relative_url": path})
    content = result.get("content") if isinstance(result, dict) else None
    if not isinstance(content, dict) or not isinstance(content.get("s3url"), str):
        raise ProviderError("SharePoint did not return a downloadable file")
    location = urlsplit(content["s3url"])
    if (location.scheme != "https" or location.username or location.password or
            not (location.hostname or "").endswith((".amazonaws.com", ".r2.cloudflarestorage.com"))):
        raise ProviderError("Unexpected SharePoint download destination", retryable=False)
    data = bytearray()
    try:
        async with httpx.AsyncClient(timeout=60, follow_redirects=False) as transport:
            async with transport.stream("GET", content["s3url"]) as response:
                response.raise_for_status()
                async for chunk in response.aiter_bytes():
                    data.extend(chunk)
                    if len(data) > limit:
                        raise ProviderError("SharePoint file exceeds the download limit", retryable=False)
    except httpx.HTTPError:
        raise ProviderError("SharePoint file download failed") from None
    return bytes(data)


async def file_document(session, settings, job, enquiry):
    if not settings.sharepoint_whatsapp_sync_enabled or not (enquiry.is_test or (settings.whatsapp_public_intake_enabled and enquiry.source_channel == "whatsapp")):
        raise ProviderError("WhatsApp filing is not enabled for this enquiry", retryable=False)
    document = await session.get(EnquiryDocument, job.payload.get("document_id"))
    if not document or document.enquiry_id != enquiry.id or document.source_provider not in {"whatsapp", "refusal_inspection"}:
        raise ProviderError("Document does not belong to this enquiry", retryable=False)
    if document.state == "synced":
        return
    path = settings.sharepoint_campaign_test_path.strip("/")
    if (settings.sharepoint_site_name != "Masterdraft" or ".." in path or
            not path.startswith("Shared Documents/") or
            not path.endswith("/003-Mahad/Counsel Standard Campaign Testing")):
        raise ProviderError("WhatsApp filing destination is outside the approved folder", retryable=False)
    client = SharePointClient(settings.composio_api_key, settings.composio_sharepoint_account_id,
                              settings.sharepoint_site_name, path)
    drive, folder_id = settings.sharepoint_pilot_drive_id, settings.sharepoint_campaign_test_folder_id
    folder = await client.find_child(drive, settings.sharepoint_campaign_test_parent_id, "Counsel Standard Campaign Testing")
    if not folder or folder.get("id") != folder_id or "folder" not in folder:
        raise ProviderError("SharePoint folder identity does not match the approved parent", retryable=False)
    content = base64.b64decode(job.payload["content_base64"], validate=True)
    if hashlib.sha256(content).hexdigest() != document.sha256:
        raise ProviderError("Queued document checksum does not match", retryable=False)
    extension = job.payload.get("extension")
    if extension not in {".pdf", ".jpg", ".png", ".bmp", ".bin"}:
        raise ProviderError("Invalid document extension", retryable=False)
    reference = re.sub(r"[^A-Za-z0-9_-]", "_", enquiry.display_id)[:80]
    name = f"{reference}-{document.id}{extension}"
    # Use an exact deterministic path, not a bounded folder listing. Conflict
    # mode is fail: an existing object can only be recovered by verifying bytes.
    item = {}
    try:
        item = await client.upload_new_file(drive, folder_id, name, content, check_existing=False)
    except ProviderError:
        # Includes a lost response after a successful upload. Retrieval below
        # proves whether this exact original exists, without another upload.
        pass
    # A retry after an interrupted upload may reuse only a byte-identical file.
    downloaded = await retrieve(client, f"/sites/{client.site_name}/{path}/{name}")
    if downloaded != content:
        raise ProviderError("SharePoint file differs from the CRM original", retryable=False)
    document.sharepoint_drive_id = drive
    document.sharepoint_item_id = item.get("id")
    document.sharepoint_web_url = item.get("webUrl") or folder["webUrl"].rstrip("/") + "/" + quote(name, safe="")
    document.state, document.last_error = "synced", None
    from apps.api.modules.intake_service import _job, now
    link = await session.scalar(select(ProviderLink).where(ProviderLink.enquiry_id == enquiry.id,
        ProviderLink.provider == "sharepoint", ProviderLink.resource_type == "whatsapp_folder"))
    if not link:
        session.add(ProviderLink(enquiry_id=enquiry.id, provider="sharepoint", resource_type="whatsapp_folder",
            external_id=f"{folder_id}:{enquiry.id}", web_url=folder.get("webUrl"),
            snapshot={"drive_id": drive, "item_id": folder_id}, sync_state="synced", last_synced_at=now()))
    _job(session, f"asana-file:{document.id}", "asana", "sync_intake_summary", enquiry.id, {})
    job.payload = {k: v for k, v in job.payload.items() if k != "content_base64"}
    await session.commit()
