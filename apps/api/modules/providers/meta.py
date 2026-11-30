"""Meta Graph / WhatsApp Cloud API adapter for tenant-scoped firm connections."""

import httpx


async def exchange_embedded_signup_code(
    code: str,
    *,
    app_id: str,
    app_secret: str,
    graph_version: str = "v23.0",
) -> dict:
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(
            f"https://graph.facebook.com/{graph_version}/oauth/access_token",
            params={
                "client_id": app_id,
                "client_secret": app_secret,
                "code": code,
            },
        )
        response.raise_for_status()
        return response.json()


async def fetch_phone_number(
    waba_id: str,
    phone_number_id: str,
    token: str,
    *,
    graph_version: str = "v23.0",
) -> dict:
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(
            f"https://graph.facebook.com/{graph_version}/{phone_number_id}",
            headers={"Authorization": f"Bearer {token}"},
            params={"fields": "id,display_phone_number,verified_name,quality_rating"},
        )
        response.raise_for_status()
        return response.json()


async def subscribe_app(
    waba_id: str,
    token: str,
    *,
    graph_version: str = "v23.0",
) -> dict:
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(
            f"https://graph.facebook.com/{graph_version}/{waba_id}/subscribed_apps",
            headers={"Authorization": f"Bearer {token}"},
        )
        response.raise_for_status()
        return response.json()


async def send_message(
    phone_number_id: str,
    token: str,
    payload: dict,
    idempotency_hint: str,
    *,
    graph_version: str = "v23.0",
) -> dict:
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(
            f"https://graph.facebook.com/{graph_version}/{phone_number_id}/messages",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
                "X-Idempotency-Key": idempotency_hint,
            },
            json=payload,
        )
        response.raise_for_status()
        return response.json()


async def fetch_media_url(
    media_id: str,
    token: str,
    *,
    graph_version: str = "v23.0",
) -> dict:
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(
            f"https://graph.facebook.com/{graph_version}/{media_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        response.raise_for_status()
        return response.json()
