"""Single controlled outbound transport for approved pilot WhatsApp messages."""

from __future__ import annotations

import re
from urllib.parse import urlsplit

import httpx

from apps.api.core.config import Settings


class MetaSendError(Exception):
    """A send is uncertain and must not be automatically repeated."""

    rejected = False


class MetaRejectedError(MetaSendError):
    """Meta explicitly rejected the request; no message was accepted."""

    rejected = True


async def send_approved_text(settings: Settings, recipient: str, body: str) -> str:
    if (not settings.meta_outbound_enabled or
            not settings.whatsapp_recipient_allowed(recipient) or
            not settings.whatsapp_pilot_phone_number_id or
            not settings.meta_access_token or
            not settings.meta_graph_api_version or
            not re.fullmatch(r"v\d+\.\d+", settings.meta_graph_api_version) or
            not body.strip() or len(body) > 4000):
        raise MetaSendError("Meta outbound is not approved for this pilot message")
    return await _send_message(settings, recipient, {"type": "text", "text": {"body": body}})


async def send_approved_template(settings: Settings, recipient: str, name: str, language: str) -> str:
    """Only the configured, reviewed no-parameter website greeting is permitted."""
    if (not settings.website_intake_enabled or not settings.meta_outbound_enabled
            or not settings.whatsapp_recipient_allowed(recipient)
            or not settings.meta_access_token or not settings.whatsapp_pilot_phone_number_id
            or not re.fullmatch(r"v\d+\.\d+", settings.meta_graph_api_version or "")
            or name != settings.website_greeting_template
            or language != settings.website_greeting_language
            or not re.fullmatch(r"[a-z0-9_]{1,512}", name)
            or not re.fullmatch(r"[a-z]{2,3}(?:_[A-Z]{2})?", language)):
        raise MetaRejectedError("Website greeting is outside the configured pilot")
    return await _send_message(settings, recipient, {
        "type": "template", "template": {"name": name, "language": {"code": language}}})


async def _send_message(settings: Settings, recipient: str, content: dict) -> str:
    url = (f"https://graph.facebook.com/{settings.meta_graph_api_version}/"
           f"{settings.whatsapp_pilot_phone_number_id}/messages")
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(url,
                headers={"Authorization": f"Bearer {settings.meta_access_token}"},
                json={"messaging_product": "whatsapp", "recipient_type": "individual",
                      "to": recipient, **content})
            response.raise_for_status()
            result = response.json()
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in {400, 401, 403, 404}:
            raise MetaRejectedError("Meta rejected the message. Check the token and WhatsApp account settings, then retry.") from exc
        raise MetaSendError("Meta send outcome requires manual review") from exc
    except (httpx.HTTPError, ValueError) as exc:
        # Meta may have accepted a request whose response was lost. Review before retrying.
        raise MetaSendError("Meta send outcome requires manual review") from exc
    messages = result.get("messages") if isinstance(result, dict) else None
    message_id = messages[0].get("id") if isinstance(messages, list) and messages else None
    if not isinstance(message_id, str) or not message_id.startswith("wamid."):
        raise MetaSendError("Meta send response requires manual review")
    return message_id


async def download_media(settings: Settings, media_id: str) -> bytes:
    """Fetch Meta media only from the configured CDN host allowlist."""
    if (not settings.meta_access_token or not settings.meta_graph_api_version or
            not re.fullmatch(r"\d{1,30}", media_id)):
        raise MetaSendError("Meta media access is not configured")
    headers = {"Authorization": f"Bearer {settings.meta_access_token}"}
    url = f"https://graph.facebook.com/{settings.meta_graph_api_version}/{media_id}"
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
            metadata = await client.get(url, headers=headers)
            metadata.raise_for_status()
            media_url = metadata.json().get("url")
            parsed = urlsplit(media_url or "")
            allowed = [part.strip().lower() for part in settings.meta_media_host_suffixes.split(",") if part.strip()]
            host = (parsed.hostname or "").lower()
            if (parsed.scheme != "https" or parsed.username or parsed.password or not host or
                    not any(host == part.lstrip(".") or
                            (part.startswith(".") and host.endswith(part)) for part in allowed)):
                raise MetaSendError("Meta returned an unapproved media host")
            response = await client.get(media_url, headers=headers)
            response.raise_for_status()
            if len(response.content) > 7_000_000:
                raise MetaSendError("Meta media is too large for the OCR pilot")
            return response.content
    except (httpx.HTTPError, ValueError, TypeError) as exc:
        raise MetaSendError("Meta media download failed") from exc


async def upload_pdf(settings: Settings, content: bytes) -> str:
    if not settings.meta_outbound_enabled or not settings.meta_access_token or not content.startswith(b"%PDF"):
        raise MetaRejectedError("PDF upload is not configured")
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            f"https://graph.facebook.com/{settings.meta_graph_api_version}/{settings.whatsapp_pilot_phone_number_id}/media",
            headers={"Authorization": f"Bearer {settings.meta_access_token}"},
            data={"messaging_product": "whatsapp", "type": "application/pdf"},
            files={"file": ("demo-refusal-inspection.pdf", content, "application/pdf")})
        response.raise_for_status()
        media_id = response.json().get("id")
    if not isinstance(media_id, str) or not media_id.isdigit():
        raise MetaRejectedError("Meta did not return a document media ID")
    return media_id


async def send_document(settings: Settings, recipient: str, media_id: str, caption: str) -> str:
    if (not settings.meta_outbound_enabled or not settings.meta_access_token
            or not settings.whatsapp_recipient_allowed(recipient) or not media_id.isdigit()):
        raise MetaRejectedError("Document recipient is outside the authorised pilot")
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.post(
                f"https://graph.facebook.com/{settings.meta_graph_api_version}/{settings.whatsapp_pilot_phone_number_id}/messages",
                headers={"Authorization": f"Bearer {settings.meta_access_token}"},
                json={"messaging_product": "whatsapp", "to": recipient, "type": "document",
                      "document": {"id": media_id, "filename": "demo-refusal-inspection.pdf", "caption": caption}})
            response.raise_for_status()
            message_id = response.json()["messages"][0]["id"]
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in {400, 401, 403, 404}:
            raise MetaRejectedError("Meta rejected the inspection document") from exc
        raise MetaSendError("Document delivery outcome requires review") from exc
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise MetaSendError("Document delivery outcome requires review") from exc
    if not isinstance(message_id, str) or not message_id.startswith("wamid."):
        raise MetaSendError("Document delivery outcome requires review")
    return message_id
