"""Access to isolated fictional CRM workspaces for verified Neon users."""
import asyncio
import hashlib
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine




DEMO_USER = "usr-test-manager-001"
directory = tempfile.TemporaryDirectory(prefix="counsel-demo-")
initialization_lock = asyncio.Lock()

READ_ROUTES = re.compile(
    r"/api/(?:me|profile|firms|metrics/intake|services|users|reviews|contacts(?:/[^/]+)?"
    r"|enquiries(?:/[^/]+(?:/(?:audit|contact-attempts|documents))?)?"
    r"|integrations/(?:queue|enquiries/[^/]+)|agent-control/(?:overview|readiness|runs|approvals|knowledge(?:/[^/]+)?"
    r"|conversations(?:/[^/]+/messages)?|enquiries/[^/]+/conversation))"
)
WRITE_ROUTES = {
    "POST": re.compile(r"/api/(?:assistant/chat|enquiries(?:/[^/]+/contact-attempt)?|agent-control/conversations/[^/]+/read)"),
    "PATCH": re.compile(r"/api/enquiries/[^/]+/(?:assign|next-action|stage)"),
}


async def neon_session(auth_url, cookie):
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            response = await client.get(auth_url + "/get-session", headers={"Cookie": cookie})
        if response.status_code in (401, 403):
            return None
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise HTTPException(503, "Neon session verification is temporarily unavailable.") from error


async def authorize_demo(request):
    auth_url = os.environ.get("NEON_DEMO_AUTH_URL", "").rstrip("/")
    if os.environ.get("ENVIRONMENT") != "staging" or not auth_url:
        raise HTTPException(403, "Hosted demo access is disabled.")
    parsed = urlsplit(auth_url)
    if parsed.scheme != "https" or not parsed.hostname or not parsed.hostname.endswith(".neon.tech"):
        raise HTTPException(503, "Demo sign-in is unavailable.")
    routes = READ_ROUTES if request.method in ("GET", "HEAD") else WRITE_ROUTES.get(request.method)
    if not routes or not routes.fullmatch(request.url.path):
        raise HTTPException(403, "This action is unavailable in the fictional workspace.")
    name = "__Secure-neon-auth.session_token"
    value = request.cookies.get(name)
    if not value or not re.fullmatch(r"[A-Za-z0-9._%+=/-]+", value):
        raise HTTPException(401, "Sign in again to open your demo workspace.")
    session = await neon_session(auth_url, f"{name}={value}")
    user = session.get("user") if isinstance(session, dict) else None
    if not isinstance(user, dict) or not isinstance(user.get("id"), str) or not user["id"]:
        raise HTTPException(401, "Sign in again to open your demo workspace.")
    if user.get("emailVerified") is not True:
        raise HTTPException(403, "Verify your email to open the demo workspace.")
    return hashlib.sha256(user["id"].encode()).hexdigest()


async def seed_demo_sections(factory):
    from sqlalchemy import select
    from apps.api.db.models import ApprovedKnowledge, Conversation, ConversationMessage, Enquiry

    async with factory() as session:
        enquiry = await session.scalar(select(Enquiry).order_by(Enquiry.display_id).limit(1))
        if enquiry:
            conversation = Conversation(
                contact_id=enquiry.contact_id, enquiry_id=enquiry.id,
                phone_number_id="fictional-demo", wa_id="fictional-contact", is_test=True,
            )
            session.add(conversation)
            await session.flush()
            session.add(ConversationMessage(
                conversation_id=conversation.id, direction="inbound", body=enquiry.original_request,
            ))
        content = "Review the fictional enquiry and arrange a qualification call before requesting documents."
        session.add(ApprovedKnowledge(
            title="Fictional enquiry intake checklist", source_path="demo/intake-checklist",
            content=content, content_sha256=hashlib.sha256(content.encode()).hexdigest(), state="draft",
        ))
        await session.commit()


async def demo_database(subject):
    from apps.api.db.init_db import init_db

    filename = Path(directory.name) / f"{subject}.db"
    async with initialization_lock:
        if not filename.exists():
            if sum(1 for _ in Path(directory.name).glob("*.db")) >= 100:
                raise HTTPException(503, "The fictional workspace is at capacity.")
            pending = filename.with_suffix(".pending")
            bootstrap = create_async_engine(URL.create("sqlite+aiosqlite", database=str(pending)))
            try:
                factory = async_sessionmaker(bootstrap)
                await init_db(seed=True, database_engine=bootstrap, session_factory=factory)
                await seed_demo_sections(factory)
            finally:
                await bootstrap.dispose()
            pending.replace(filename)
    return create_async_engine(URL.create("sqlite+aiosqlite", database=str(filename)))
