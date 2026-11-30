"""HTTP email notification adapter (Resend-compatible JSON API)."""

import httpx


async def send_email(
    *,
    api_url: str,
    api_key: str,
    from_email: str,
    to_email: str,
    subject: str,
    text_body: str,
) -> dict:
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(
            api_url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "from": from_email,
                "to": [to_email],
                "subject": subject,
                "text": text_body,
            },
        )
        response.raise_for_status()
        return response.json() if response.content else {"ok": True}
