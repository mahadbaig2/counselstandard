"""Synthetic documents exercise the production OCR routing and safety bounds."""

import asyncio
import io

import pytest
fitz = pytest.importorskip("fitz")
from PIL import Image

from apps.api.core.config import Settings
from apps.api.modules import document_ocr
from apps.api.modules.baidu_ocr import OCRFailure


def settings(*, cpu=True, baidu=False):
    return Settings(secret_key="synthetic-secret", mcp_auth_token="synthetic-token",
                    agent_control_enabled=True, cpu_ocr_enabled=cpu,
                    baidu_ocr_enabled=baidu,
                    baidu_ocr_worker_url="https://ocr.example.test" if baidu else None,
                    baidu_ocr_worker_token="synthetic-token" if baidu else None)


def pdf_with_text(value: str) -> bytes:
    pdf = fitz.open()
    pdf.new_page().insert_text((72, 72), value)
    content = pdf.tobytes()
    pdf.close()
    return content


def test_selectable_pdf_uses_no_ocr_engine(monkeypatch):
    monkeypatch.setattr(document_ocr, "_ocr_image", lambda *_: pytest.fail("unnecessary OCR"))
    result = asyncio.run(document_ocr.extract_text(
        settings(), pdf_with_text("A synthetic client document with selectable text."),
        "application/pdf"))
    assert "selectable text" in result["text"]
    assert result["pages"][0]["page"] == 1


def test_scanned_pdf_and_image_use_cpu_engine(monkeypatch):
    calls = []

    def fake_ocr(image, languages):
        calls.append((image[:8], languages))
        return "Synthetic scanned text"

    monkeypatch.setattr(document_ocr, "_ocr_image", fake_ocr)
    pdf = fitz.open()
    pdf.new_page()
    pdf_bytes = pdf.tobytes()
    pdf.close()
    scanned = asyncio.run(document_ocr.extract_text(settings(), pdf_bytes, "application/pdf"))
    image = io.BytesIO()
    Image.new("RGB", (50, 30), "white").save(image, format="JPEG")
    photographed = asyncio.run(document_ocr.extract_text(settings(), image.getvalue(), "image/jpeg"))
    assert scanned["text"] == photographed["text"] == "Synthetic scanned text"
    assert calls == [(b"\x89PNG\r\n\x1a\n", "eng"), (b"\x89PNG\r\n\x1a\n", "eng")]


def test_invalid_or_blank_document_requires_review(monkeypatch):
    with pytest.raises(OCRFailure, match="PDF signature"):
        asyncio.run(document_ocr.extract_text(settings(), b"not a PDF", "application/pdf"))
    monkeypatch.setattr(document_ocr, "_ocr_image", lambda *_: "")
    pdf = fitz.open()
    pdf.new_page()
    blank = pdf.tobytes()
    pdf.close()
    with pytest.raises(OCRFailure, match="staff review"):
        asyncio.run(document_ocr.extract_text(settings(), blank, "application/pdf"))


def test_baidu_can_handle_image_when_cpu_disabled(monkeypatch):
    async def fake_remote(_settings, _content, _mime):
        return {"text": "remote synthetic", "pages": [], "truncated": False}

    from apps.api.modules import baidu_ocr
    monkeypatch.setattr(baidu_ocr, "extract_text", fake_remote)
    result = asyncio.run(document_ocr.extract_text(settings(cpu=False, baidu=True),
                                                   b"synthetic-image", "image/png"))
    assert result["text"] == "remote synthetic"


def test_cpu_ocr_requires_control_centre_and_known_languages():
    with pytest.raises(ValueError, match="control-centre"):
        Settings(secret_key="synthetic-secret", mcp_auth_token="synthetic-token",
                 cpu_ocr_enabled=True)
    with pytest.raises(ValueError, match="CPU_OCR_LANGUAGES"):
        Settings(secret_key="synthetic-secret", mcp_auth_token="synthetic-token",
                 agent_control_enabled=True, cpu_ocr_enabled=True,
                 cpu_ocr_languages="eng;rm")
