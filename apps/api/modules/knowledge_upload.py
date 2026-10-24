"""Bounded document-to-text preview. Uploaded material is never auto-approved."""
import asyncio
import io
import zipfile
from pathlib import PurePath
from xml.etree import ElementTree

from apps.api.modules.document_ocr import extract_text

MAX_UPLOAD = 2_000_000


def text_document(name: str, data: bytes) -> str:
    suffix = PurePath(name).suffix.lower()
    if suffix in {".txt", ".md", ".csv"}:
        return data.decode("utf-8-sig")
    if suffix == ".docx":
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(item.file_size for item in archive.infolist()) > 10_000_000:
                raise ValueError("Expanded Word document exceeds 10 MB")
            xml = archive.read("word/document.xml")
            if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
                raise ValueError("Unsupported Word XML")
            root = ElementTree.fromstring(xml)
            ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            return "\n".join("".join(node.itertext()) for paragraph in root.iter(ns + "p")
                             for node in [paragraph] if node is not None)
    raise ValueError("Use TXT, Markdown, CSV, DOCX or PDF")


async def preview_document(settings, name: str, data: bytes) -> str:
    if not data or len(data) > MAX_UPLOAD:
        raise ValueError("Choose a document no larger than 2 MB")
    if PurePath(name).suffix.lower() == ".pdf":
        result = await extract_text(settings, data, "application/pdf")
        if result.get("truncated") or len(result["text"]) >= 20_000:
            raise ValueError("PDF exceeds the extraction limit; split it into shorter topic documents")
        content = result["text"]
    else:
        try:
            content = await asyncio.to_thread(text_document, name, data)
        except (UnicodeError, zipfile.BadZipFile, KeyError, ElementTree.ParseError) as exc:
            raise ValueError("Document could not be read; export it as UTF-8 text") from exc
    content = content.strip()
    if not content or len(content) > 100_000:
        raise ValueError("Document must contain between 1 and 100,000 characters; split long sources")
    return content
