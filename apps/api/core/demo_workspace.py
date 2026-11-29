"""Access to isolated fictional CRM workspaces for verified Neon users."""
import asyncio
import hashlib
import os
import re
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import jwt
from fastapi import HTTPException
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.concurrency import run_in_threadpool

from apps.api.core.oauth import jwks_client

DEMO_USER = "usr-test-kashif-001"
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


async def authorize_demo(request, token):
    auth_url = os.environ.get("NEON_DEMO_AUTH_URL", "").rstrip("/")
    if os.environ.get("ENVIRONMENT") != "staging" or not auth_url:
        raise HTTPException(403, "Hosted demo access is disabled.")
    parsed = urlsplit(auth_url)
    if parsed.scheme != "https" or not parsed.hostname or not parsed.hostname.endswith(".neon.tech"):
        raise HTTPException(503, "Demo sign-in is unavailable.")
    try:
        key = await run_in_threadpool(
            jwks_client(auth_url + "/.well-known/jwks.json").get_signing_key_from_jwt, token
        )
        claims = jwt.decode(
            token, key.key, algorithms=["EdDSA"], issuer=f"https://{parsed.netloc}",
            options={"require": ["iss", "sub", "exp"], "verify_aud": False},
        )
    except jwt.PyJWTError as error:
        raise HTTPException(401, "Sign in again to open your demo workspace.") from error
    if not claims.get("sub") or claims.get("emailVerified") is not True:
        raise HTTPException(403, "Verify your email to open the demo workspace.")
    routes = READ_ROUTES if request.method in ("GET", "HEAD") else WRITE_ROUTES.get(request.method)
    if not routes or not routes.fullmatch(request.url.path):
        raise HTTPException(403, "This action is unavailable in the fictional workspace.")
    return hashlib.sha256(claims["sub"].encode()).hexdigest()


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
