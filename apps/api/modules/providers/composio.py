"""Per-firm Composio v3.1 REST adapter (never reads global account or pilot resource IDs)."""

import httpx

COMPOSIO_BASE = "https://backend.composio.dev/api/v3.1"
ALLOWED_TOOL_PREFIXES = ("ASANA_", "SHARE_POINT_")


async def create_connection_link(
    *,
    api_key: str,
    user_id: str,
    auth_config_id: str,
    callback_url: str,
) -> dict:
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(
            f"{COMPOSIO_BASE}/connected_accounts/link",
            headers={"x-api-key": api_key, "Content-Type": "application/json"},
            json={
                "user_id": user_id,
                "auth_config_id": auth_config_id,
                "callback_url": callback_url,
            },
        )
        response.raise_for_status()
        return response.json()


async def get_connected_account(*, api_key: str, connected_account_id: str) -> dict:
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(
            f"{COMPOSIO_BASE}/connected_accounts/{connected_account_id}",
            headers={"x-api-key": api_key},
        )
        response.raise_for_status()
        return response.json()


async def execute_tool(
    *,
    api_key: str,
    slug: str,
    connected_account_id: str,
    user_id: str,
    arguments: dict,
) -> dict | list | str:
    if not slug or not slug.startswith(ALLOWED_TOOL_PREFIXES):
        raise ValueError("Unsupported Composio tool slug.")
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{COMPOSIO_BASE}/tools/execute/{slug}",
            headers={"x-api-key": api_key, "Content-Type": "application/json"},
            json={
                "connected_account_id": connected_account_id,
                "entity_id": user_id,
                "arguments": arguments,
            },
        )
        response.raise_for_status()
        body = response.json()
        if isinstance(body, dict) and body.get("successful") is False:
            raise RuntimeError(f"Composio tool {slug} failed.")
        return body.get("data", body) if isinstance(body, dict) else body


async def delete_connected_account(*, api_key: str, connected_account_id: str) -> dict:
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.delete(
            f"{COMPOSIO_BASE}/connected_accounts/{connected_account_id}",
            headers={"x-api-key": api_key},
        )
        response.raise_for_status()
        return response.json() if response.content else {"deleted": True}
