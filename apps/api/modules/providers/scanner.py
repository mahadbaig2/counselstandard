"""Document malware scanner adapter."""

import httpx


async def scan_bytes(data: bytes, filename: str, *, scanner_url: str | None) -> str:
    if filename.lower().endswith(".txt"):
        return "clean"
    if not scanner_url:
        return "pending"
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(
            scanner_url,
            files={"file": (filename, data)},
        )
        response.raise_for_status()
        body = response.json()
        status = str(body.get("status") or "pending")
        return status if status in ("clean", "rejected", "pending") else "pending"
