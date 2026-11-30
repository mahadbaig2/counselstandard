"""Supabase OAuth resource server. Identity mappings are administrator-owned."""

import json
import os
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import urlsplit
from uuid import UUID

import httpx
import jwt
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import create_async_engine
from fastapi import APIRouter, Header, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from apps.api.db.connection import connection_options
from apps.api.db.models import Role, StaffAccount, User
from apps.api.db.session import AsyncSessionLocal

router = APIRouter(tags=["authentication"])


def resource_url():
    value = os.environ.get("MCP_PUBLIC_URL", "")
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.netloc or parsed.path != "/mcp" or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise HTTPException(503, "MCP_PUBLIC_URL must be a canonical HTTPS URL.")
    return value


def project_url():
    value = os.environ.get("SUPABASE_URL", "").rstrip("/")
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.netloc or parsed.path or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise HTTPException(503, "SUPABASE_URL must be an HTTPS project origin.")
    return value


def challenge(detail="Sign in with your staff account."):
    authenticate = "Bearer"
    if os.environ.get("MCP_PUBLIC_URL"):
        origin = resource_url().rsplit("/", 1)[0]
        authenticate = f'Bearer resource_metadata="{origin}/.well-known/oauth-protected-resource/mcp"'
    return HTTPException(401, detail, headers={
        "WWW-Authenticate": authenticate,
        "Cache-Control": "no-store",
    })


def admin_mapping(name):
    try:
        value = json.loads(os.environ.get(name, "{}"))
        if not isinstance(value, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in value.items()):
            raise ValueError()
        return value
    except (ValueError, TypeError):
        raise HTTPException(503, f"Invalid administrator configuration: {name}.")


@lru_cache(maxsize=4)
def jwks_client(url):
    # Fixed administrator-controlled URL, never a URL supplied in a JWT header.
    return jwt.PyJWKClient(url, cache_jwk_set=True, lifespan=300, timeout=10)


async def verify_claims(token, audience):
    issuer = project_url() + "/auth/v1"
    try:
        key = await run_in_threadpool(jwks_client(issuer + "/.well-known/jwks.json").get_signing_key_from_jwt, token)
        return jwt.decode(token, key.key, algorithms=["ES256", "RS256"], audience=audience,
                          issuer=issuer, options={"require": ["exp", "iat", "sub", "iss", "aud"]})
    except (jwt.PyJWTError, ValueError):
        raise challenge("Invalid or expired staff access token.")


@dataclass
class StaffIdentity:
    id: str
    name: str
    permissions: list[str]
    surface: str = "web_ui"
    role_id: str = ""
    onboarding_complete: bool = True


@lru_cache(maxsize=1)
def auth_database_engine(database_url):
    url, options = connection_options(database_url)
    if url.get_backend_name() != "postgresql":
        raise ValueError("The staff session database must be PostgreSQL.")
    return create_async_engine(url, **options)


async def active_supabase_session(session, session_id, user_id):
    statement = text(
        "SELECT EXISTS (SELECT 1 FROM auth.sessions "
        "WHERE id = CAST(:sid AS uuid) AND user_id = CAST(:uid AS uuid) "
        "AND (not_after IS NULL OR not_after > now()))"
    )
    params = {"sid": session_id, "uid": user_id}
    auth_database_url = os.environ.get("SUPABASE_AUTH_DATABASE_URL")
    if auth_database_url:
        async with auth_database_engine(auth_database_url).connect() as connection:
            return await connection.scalar(statement, params)
    if (session.bind.url.host or "").endswith(".neon.tech"):
        raise ValueError("The separate staff session database is not configured.")
    return await session.scalar(statement, params)


async def resolve_staff(token, oauth=True, allow_onboarding=False):
    claims = await verify_claims(token, resource_url() if oauth else "authenticated")
    if claims.get("role") != "authenticated" or claims.get("is_anonymous"):
        raise challenge("A staff sign-in is required.")
    client_id = claims.get("client_id")
    clients = admin_mapping("MCP_OAUTH_CLIENTS")
    if oauth and (not client_id or client_id not in clients):
        raise HTTPException(403, "This OAuth client has not been approved by the maintainer.")
    # Check the live Supabase session as well as signature/expiry. Revocation is
    # immediate for sensitive operations, rather than waiting for JWT expiration.
    async with AsyncSessionLocal() as session:
        account = await session.scalar(select(StaffAccount).where(StaffAccount.auth_user_id == claims["sub"]))
        # Existing deployments retain access during the one-time binding migration.
        staff_id = account.user_id if account else admin_mapping("SUPABASE_STAFF_MAPPING").get(claims["sub"])
        if not staff_id:
            raise HTTPException(403, "This account has not been assigned a Counsel Standard staff role.")
        if account and account.status != "ready":
            raise HTTPException(403, "Your account setup is incomplete. Ask management to retry setup.")
        if account and not account.onboarded_at and not allow_onboarding:
            raise HTTPException(403, "Complete onboarding in the CRM before using your assistant.")
        session_id = claims.get("session_id")
        if not session_id:
            raise challenge("A live staff session is required.")
        if session.bind.dialect.name == "postgresql":
            try:
                UUID(session_id)
                UUID(claims["sub"])
            except (ValueError, TypeError, AttributeError):
                raise challenge("Invalid staff session.")
            try:
                active = await active_supabase_session(session, session_id, claims["sub"])
            except (SQLAlchemyError, ValueError):
                raise HTTPException(503, "Staff session verification is unavailable. Contact the maintainer.")
            if not active:
                raise challenge("This staff session has been revoked.")
        user = await session.get(User, staff_id)
        if not user or not user.is_active:
            raise challenge("This staff account is inactive.")
        role = await session.get(Role, user.role_id)
        return StaffIdentity(user.id, user.name, role.permissions if role else [], clients.get(client_id, "web_ui"),
                             user.role_id, not account or account.onboarded_at is not None)


@router.get("/.well-known/oauth-protected-resource")
@router.get("/.well-known/oauth-protected-resource/mcp")
async def protected_resource():
    return {"resource": resource_url(), "authorization_servers": [project_url() + "/auth/v1"],
            "scopes_supported": ["openid", "email", "profile"], "bearer_methods_supported": ["header"]}


@router.get("/.well-known/oauth-authorization-server")
async def authorization_metadata():
    # Delegate the authoritative metadata; do not invent authorization/token URLs.
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            response = await client.get(project_url() + "/.well-known/oauth-authorization-server/auth/v1")
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict) or data.get("issuer") != project_url() + "/auth/v1":
                raise ValueError()
            return data
        except (httpx.HTTPError, ValueError):
            raise HTTPException(503, "Enable the Supabase OAuth server and check its discovery settings.")


@router.get("/api/auth/config")
async def browser_config():
    key = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
    test_auth = os.environ.get("ENVIRONMENT") == "test" and os.environ.get("ALLOW_TEST_AUTH") == "true"
    if test_auth:
        from fastapi.responses import JSONResponse
        return JSONResponse({"testAuthEnabled": True}, headers={"Cache-Control": "no-store"})
    if not key.startswith("sb_publishable_"):
        raise HTTPException(503, "Staff sign-in is awaiting its Supabase publishable key configuration.")
    from fastapi.responses import JSONResponse
    return JSONResponse({"url": project_url(), "publishableKey": key}, headers={"Cache-Control": "no-store"})


@router.get("/api/auth/staff")
async def consent_staff(authorization: str | None = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise challenge()
    staff = await resolve_staff(authorization[7:], oauth=False)
    supported = {"enquiries:read", "enquiries:write", "enquiries:assign", "contacts:read"}
    from fastapi.responses import JSONResponse
    return JSONResponse({"id": staff.id, "name": staff.name,
                         "permissions": [p for p in staff.permissions if p in supported]},
                        headers={"Cache-Control": "no-store"})
