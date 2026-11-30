"""Verified Neon identity for the persistent firm workspace."""

import hashlib
import os
import re
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from pydantic import BaseModel

from apps.api.core.demo_workspace import neon_session

SESSION_COOKIE = "__Secure-neon-auth.session_token"


class WorkspaceIdentity(BaseModel):
    user_id: str
    name: str
    email: str | None = None


async def workspace_identity(request: Request) -> WorkspaceIdentity:
    auth_url = os.environ.get("NEON_WORKSPACE_AUTH_URL", "").rstrip("/")
    if os.environ.get("FIRM_WORKSPACES_ENABLED") != "true" or not auth_url:
        raise HTTPException(503, "Persistent firm workspaces are unavailable.")
    if request.headers.get("authorization") != "NeonWorkspaceSession":
        raise HTTPException(401, "Sign in to open your firm workspace.")
    parsed = urlsplit(auth_url)
    if parsed.scheme != "https" or not parsed.hostname or not parsed.hostname.endswith(".neon.tech"):
        raise HTTPException(503, "Firm sign-in is unavailable.")
    cookie = request.cookies.get(SESSION_COOKIE)
    if not cookie or not re.fullmatch(r"[A-Za-z0-9._%+=/-]+", cookie):
        raise HTTPException(401, "Sign in to open your firm workspace.")
    session = await neon_session(auth_url, f"{SESSION_COOKIE}={cookie}")
    user = session.get("user") if isinstance(session, dict) else None
    if not isinstance(user, dict) or not isinstance(user.get("id"), str) or not user["id"]:
        raise HTTPException(401, "Sign in to open your firm workspace.")
    if user.get("emailVerified") is not True:
        raise HTTPException(403, "Verify your email to open a firm workspace.")

    key = hashlib.sha256(f"{auth_url}\n{user['id']}".encode()).hexdigest()[:48]
    name = str(user.get("name") or "Workspace member").strip()[:255] or "Workspace member"
    email = user.get("email")
    return WorkspaceIdentity(user_id=f"neon-{key}", name=name, email=email.strip().lower() if isinstance(email, str) else None)
