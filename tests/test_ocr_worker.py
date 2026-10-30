"""Document bounds and PDF rendering before the GPU model is called."""

import base64
import io

import pytest
fitz = pytest.importorskip("fitz")
from PIL import Image

from apps.ocr_worker.server import ExtractRequest, decode_pages


def test_worker_renders_pdf_and_caps_page_count():
    pdf = fitz.open()
    pdf.new_page().insert_text((72, 72), "First synthetic page")
    pdf.new_page().insert_text((72, 72), "Second synthetic page")
    content = pdf.tobytes()
    pdf.close()
    pages, truncated = decode_pages(ExtractRequest(
        mime_type="application/pdf", content_base64=base64.b64encode(content).decode(), max_pages=1))
    assert len(pages) == 1 and pages[0].startswith(b"\x89PNG")
    assert truncated is True


def test_worker_converts_image_to_png_and_rejects_invalid_content():
    image = Image.new("RGB", (20, 20), "white")
    data = io.BytesIO()
    image.save(data, format="JPEG")
    pages, truncated = decode_pages(ExtractRequest(
        mime_type="image/jpeg", content_base64=base64.b64encode(data.getvalue()).decode(), max_pages=2))
    assert pages[0].startswith(b"\x89PNG") and not truncated
    with pytest.raises(ValueError, match="Invalid document encoding"):
        decode_pages(ExtractRequest(mime_type="image/png", content_base64="not-base64", max_pages=1))
