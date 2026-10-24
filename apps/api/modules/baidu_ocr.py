"""Railway's bounded client for the isolated Unlimited-OCR GPU worker."""

from __future__ import annotations

import base64
from urllib.parse import urlsplit

import httpx

from apps.api.core.config import Settings

MIME_TYPES = {"image/jpeg", "image/png", "image/bmp", "application/pdf"}


class OCRFailure(Exception):
    pass


async def extract_text(settings: Settings, content: bytes, mime_type: str) -> dict:
    if not settings.baidu_ocr_enabled or not settings.baidu_ocr_worker_token:
        raise OCRFailure("Unlimited-OCR worker is not configured")
    if mime_type not in MIME_TYPES or not content or len(content) > 7_000_000:
        raise OCRFailure("Unsupported or oversized OCR input")
    if mime_type == "application/pdf" and not content.startswith(b"%PDF-"):
        raise OCRFailure("PDF signature does not match")
    parsed = urlsplit(settings.baidu_ocr_worker_url or "")
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or
            parsed.password or parsed.query or parsed.fragment or parsed.path not in {"", "/"}):
        raise OCRFailure("OCR worker URL must be an HTTPS origin")
    try:
        async with httpx.AsyncClient(timeout=180, follow_redirects=False) as client:
            response = await client.post(f"{parsed.scheme}://{parsed.netloc}/extract",
                headers={"Authorization": f"Bearer {settings.baidu_ocr_worker_token}"},
                json={"mime_type": mime_type,
                      "content_base64": base64.b64encode(content).decode("ascii"),
                      "max_pages": settings.baidu_ocr_max_pages})
            response.raise_for_status()
            result = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise OCRFailure("Unlimited-OCR worker request failed") from exc
    if (not isinstance(result, dict) or not isinstance(result.get("text"), str) or
            not isinstance(result.get("pages"), list) or not isinstance(result.get("truncated"), bool)):
        raise OCRFailure("Unlimited-OCR worker returned an invalid result")
    return {"text": result["text"][:20_000], "pages": result["pages"][:settings.baidu_ocr_max_pages],
            "truncated": result["truncated"]}
