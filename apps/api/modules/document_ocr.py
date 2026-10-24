"""Bounded, no-GPU document extraction with optional Baidu escalation."""

from __future__ import annotations

import asyncio
import io
import os
import subprocess

import pypdfium2 as pdfium
from PIL import Image, UnidentifiedImageError

from apps.api.core.config import Settings
from apps.api.modules.baidu_ocr import MIME_TYPES, OCRFailure

MAX_BYTES = 7_000_000
MAX_PIXELS = 16_000_000
PDF_RENDER_SCALE = 1.5


def _ocr_image(image: bytes, languages: str) -> str:
    try:
        process_env = {**os.environ, "OMP_THREAD_LIMIT": "1"}
        completed = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", languages],
            input=image, capture_output=True, timeout=45, check=False, env=process_env,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise OCRFailure("Local OCR could not complete; staff review required") from exc
    if completed.returncode:
        raise OCRFailure("Local OCR failed; staff review required")
    return completed.stdout.decode("utf-8", errors="replace").strip()[:20_000]


def _image_as_png(content: bytes) -> bytes:
    try:
        with Image.open(io.BytesIO(content)) as image:
            if image.width * image.height > MAX_PIXELS:
                raise OCRFailure("Image exceeds OCR size limit")
            image.load()
            output = io.BytesIO()
            image.convert("RGB").save(output, format="PNG")
            return output.getvalue()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
        raise OCRFailure("Invalid OCR image") from exc


def _extract_local(settings: Settings, content: bytes, mime_type: str) -> dict:
    pages: list[dict] = []
    truncated = False
    if mime_type == "application/pdf":
        try:
            document = pdfium.PdfDocument(content)
        except (pdfium.PdfiumError, ValueError) as exc:
            raise OCRFailure("Invalid OCR PDF") from exc
        try:
            if len(document) == 0:
                raise OCRFailure("PDF cannot be read")
            truncated = len(document) > settings.baidu_ocr_max_pages
            for index in range(min(len(document), settings.baidu_ocr_max_pages)):
                page = document[index]
                try:
                    text_page = page.get_textpage()
                    try:
                        native_text = text_page.get_text_bounded().strip()
                    finally:
                        text_page.close()
                    if len(native_text) >= 30:
                        text = native_text
                    elif settings.cpu_ocr_enabled:
                        width, height = page.get_size()
                        if width * height * PDF_RENDER_SCALE**2 > MAX_PIXELS:
                            raise OCRFailure("PDF page exceeds OCR size limit")
                        bitmap = page.render(scale=PDF_RENDER_SCALE)
                        try:
                            image = io.BytesIO()
                            bitmap.to_pil().convert("RGB").save(image, format="PNG")
                        finally:
                            bitmap.close()
                        text = _ocr_image(image.getvalue(), settings.cpu_ocr_languages) or native_text
                    else:
                        text = native_text
                    pages.append({"page": index + 1, "lines": text[:20_000].splitlines()})
                finally:
                    page.close()
        except pdfium.PdfiumError as exc:
            raise OCRFailure("PDF could not be read; staff review required") from exc
        finally:
            document.close()
    elif settings.cpu_ocr_enabled:
        text = _ocr_image(_image_as_png(content), settings.cpu_ocr_languages)
        pages.append({"page": 1, "lines": text.splitlines()})
    text = "\n".join(line for page in pages for line in page["lines"])[:20_000]
    if not text.strip():
        raise OCRFailure("No document text detected; staff review required")
    return {"text": text, "pages": pages, "truncated": truncated}


async def extract_text(settings: Settings, content: bytes, mime_type: str) -> dict:
    if mime_type not in MIME_TYPES or not content or len(content) > MAX_BYTES:
        raise OCRFailure("Unsupported or oversized OCR input")
    if mime_type == "application/pdf" and not content.startswith(b"%PDF-"):
        raise OCRFailure("PDF signature does not match")
    if settings.cpu_ocr_enabled or mime_type == "application/pdf":
        try:
            return await asyncio.to_thread(_extract_local, settings, content, mime_type)
        except OCRFailure:
            if not settings.baidu_ocr_enabled:
                raise
    if settings.baidu_ocr_enabled:
        from apps.api.modules.baidu_ocr import extract_text as extract_baidu
        return await extract_baidu(settings, content, mime_type)
    raise OCRFailure("Document extraction is not configured")
