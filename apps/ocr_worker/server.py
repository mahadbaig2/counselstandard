"""Token-protected Transformers inference for baidu/Unlimited-OCR."""

from __future__ import annotations

import asyncio
import base64
import binascii
import hmac
import io
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

SUPPORTED = {"image/jpeg", "image/png", "image/bmp", "application/pdf"}
MAX_BYTES = 7_000_000
MAX_PIXELS = 16_000_000


class ExtractRequest(BaseModel):
    mime_type: str
    content_base64: str
    max_pages: int = Field(ge=1, le=20)


def decode_pages(request: ExtractRequest) -> tuple[list[bytes], bool]:
    if request.mime_type not in SUPPORTED or len(request.content_base64) > MAX_BYTES * 4 // 3 + 8:
        raise ValueError("Unsupported or oversized document")
    try:
        content = base64.b64decode(request.content_base64, validate=True)
    except binascii.Error as exc:
        raise ValueError("Invalid document encoding") from exc
    if not content or len(content) > MAX_BYTES:
        raise ValueError("Unsupported or oversized document")
    if request.mime_type != "application/pdf":
        from PIL import Image, UnidentifiedImageError
        try:
            with Image.open(io.BytesIO(content)) as image:
                if image.width * image.height > MAX_PIXELS:
                    raise ValueError("Image exceeds OCR size limit")
                output = io.BytesIO()
                image.convert("RGB").save(output, format="PNG")
        except (UnidentifiedImageError, Image.DecompressionBombError) as exc:
            raise ValueError("Invalid image") from exc
        return [output.getvalue()], False
    if not content.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF")
    import fitz
    try:
        document = fitz.open(stream=content, filetype="pdf")
        try:
            if document.is_encrypted or document.page_count == 0:
                raise ValueError("PDF cannot be read")
            truncated = document.page_count > request.max_pages
            pages = []
            for index in range(min(document.page_count, request.max_pages)):
                page = document.load_page(index)
                if page.rect.width * page.rect.height * 1.5 * 1.5 > MAX_PIXELS:
                    raise ValueError("PDF page exceeds OCR size limit")
                pages.append(page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False).tobytes("png"))
            return pages, truncated
        finally:
            document.close()
    except (fitz.FileDataError, fitz.EmptyFileError) as exc:
        raise ValueError("PDF cannot be read") from exc


def load_model():
    import torch
    from transformers import AutoProcessor, AutoModel

    if not torch.cuda.is_available():
        raise RuntimeError("Unlimited-OCR worker requires a CUDA GPU")
    if not torch.cuda.is_bf16_supported():
        raise RuntimeError("Unlimited-OCR worker requires a GPU with BF16 support")
    model_id = os.environ.get("BAIDU_OCR_MODEL_ID", "baidu/Unlimited-OCR")
    revision = os.environ.get("BAIDU_OCR_MODEL_REVISION")
    if model_id != "baidu/Unlimited-OCR" or not revision:
        raise RuntimeError("Pin BAIDU_OCR_MODEL_REVISION to a reviewed model commit")
    processor = AutoProcessor.from_pretrained(model_id, revision=revision, trust_remote_code=True)
    model = AutoModel.from_pretrained(model_id, revision=revision, trust_remote_code=True,
                                      use_safetensors=True, device_map="auto",
                                      torch_dtype=torch.bfloat16)
    model.eval()
    return processor, model


def infer_page(processor, model, image_bytes: bytes) -> str:
    import torch
    image_url = "data:image/png;base64," + base64.b64encode(image_bytes).decode("ascii")
    messages = [{"role": "user", "content": [
        {"type": "image", "url": image_url},
        {"type": "text", "text": "Transcribe all visible document text in reading order. Do not add or interpret content."},
    ]}]
    inputs = processor.apply_chat_template(messages, add_generation_prompt=True,
                                           tokenize=True, return_dict=True, return_tensors="pt").to(model.device)
    with torch.inference_mode():
        outputs = model.generate(**inputs, max_new_tokens=4096)
    answer = processor.decode(outputs[0][inputs["input_ids"].shape[-1]:])
    return answer.strip()[:20_000]


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not os.environ.get("OCR_WORKER_TOKEN"):
        raise RuntimeError("OCR_WORKER_TOKEN is required")
    app.state.processor, app.state.model = await asyncio.to_thread(load_model)
    app.state.inference_lock = asyncio.Lock()
    yield


app = FastAPI(title="Counsel Standard OCR worker", docs_url=None, redoc_url=None, lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ready"}


@app.post("/extract")
async def extract(request: ExtractRequest, authorization: str | None = Header(None)):
    token = os.environ.get("OCR_WORKER_TOKEN", "")
    if not token or not authorization or not hmac.compare_digest(authorization, "Bearer " + token):
        raise HTTPException(401, "Unauthorised")
    try:
        pages, truncated = decode_pages(request)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    results = []
    async with app.state.inference_lock:
        for number, image in enumerate(pages, start=1):
            try:
                answer = await asyncio.to_thread(infer_page, app.state.processor, app.state.model, image)
            except Exception as exc:
                raise HTTPException(503, "OCR inference failed") from exc
            results.append({"page": number, "lines": answer.splitlines()})
    return {"pages": results, "truncated": truncated,
            "text": "\n".join(line for page in results for line in page["lines"])[:20_000]}
