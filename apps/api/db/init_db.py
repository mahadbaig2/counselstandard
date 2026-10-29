"""
Database Initialization & Fixture Seeding
Creates tables and seeds fictional baseline data for Milestone P01.
"""

import json
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import hashlib
from datetime import datetime, timezone
from apps.api.db.models import (ApprovedKnowledge, Contact, ContactChannel, Conversation,
                                ConversationMessage, Enquiry, Organization, Role, Service, User)
from apps.api.db.session import AsyncSessionLocal, Base, engine, settings


async def init_db(fixtures_path: str = "fixtures/pilot_fictional_records.json", seed: bool | None = None):
    """Creates tables and seeds pilot fixtures."""
    async with engine.begin() as conn:
        # Hosted schema changes are managed through versioned Supabase migrations.
        # Local SQLite remains self-initializing for tests and development.
        if engine.dialect.name == "sqlite":
            await conn.run_sync(Base.metadata.create_all)

    if not (settings.seed_fixtures if seed is None else seed):
        return

    # Seed fixtures if file exists
    path = Path(fixtures_path)
    if not path.exists():
        return

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    async with AsyncSessionLocal() as session:
        # Do not mix legacy pilot fixtures into an already-seeded Alder Legal database
        if await session.get(Organization, "org-alder-legal-001"):
            return

        # 1. Seed Roles
        for r in data.get("roles", []):
            existing = await session.get(Role, r["id"])
            if not existing:
                session.add(Role(id=r["id"], name=r["name"], permissions=r.get("permissions", [])))

        # 2. Seed Organizations
        for o in data.get("organizations", []):
            existing = await session.get(Organization, o["id"])
            if not existing:
                session.add(Organization(
                    id=o["id"],
                    name=o["name"],
                    jurisdiction=o.get("jurisdiction", "PK"),
                    currency=o.get("currency", "PKR"),
                    is_test=o.get("is_test", True),
                ))

        # 3. Seed Users
        for u in data.get("users", []):
            existing = await session.get(User, u["id"])
            if not existing:
                session.add(User(
                    id=u["id"],
                    name=u["name"],
                    email=u["email"],
                    role_id=u["role_id"],
                    is_active=u.get("is_active", True),
                    is_test=u.get("is_test", True),
                ))

        # 4. Seed Services
        for s in data.get("services", []):
            existing = await session.get(Service, s["id"])
            if not existing:
                session.add(Service(
                    id=s["id"],
                    code=s["code"],
                    name=s["name"],
                    category=s.get("category", "legal_consultation"),
                    standard_fee=s.get("standard_fee", 0),
                    currency=s.get("currency", "PKR"),
                    is_active=s.get("is_active", True),
                    is_test=s.get("is_test", True),
                ))

        # 5. Seed Contacts
        for c in data.get("contacts", []):
            existing = await session.get(Contact, c["id"])
            if not existing:
                contact = Contact(
                    id=c["id"],
                    display_id=c["display_id"],
                    full_name=c["full_name"],
                    primary_phone=c.get("primary_phone"),
                    primary_email=c.get("primary_email"),
                    preferred_language=c.get("preferred_language", "en"),
                    relationship_type=c.get("relationship_type", "prospect"),
                    is_test=c.get("is_test", True),
                )
                session.add(contact)
                if c.get("primary_phone"):
                    session.add(ContactChannel(
                        contact_id=c["id"],
                        channel_type="phone",
                        value=c["primary_phone"],
                        is_primary=True,
                    ))
                if c.get("primary_email"):
                    session.add(ContactChannel(
                        contact_id=c["id"],
                        channel_type="email",
                        value=c["primary_email"],
                        is_primary=False,
                    ))

        # 6. Seed Enquiries
        for e in data.get("enquiries", []):
            existing = await session.get(Enquiry, e["id"])
            if not existing:
                session.add(Enquiry(
                    id=e["id"],
                    display_id=e["display_id"],
                    contact_id=e["contact_id"],
                    service_id=e.get("service_id"),
                    source_channel=e.get("source_channel", "web_form"),
                    original_request=e["original_request"],
                    stage=e.get("stage", "new"),
                    owner_id=e.get("owner_id"),
                    next_action=e.get("next_action"),
                    priority=e.get("priority", "medium"),
                    version=e.get("version", 1),
                    is_test=e.get("is_test", True),
                ))

        # 7. Seed Conversations
        for conv in data.get("conversations", []):
            existing = await session.get(Conversation, conv["id"])
            if not existing:
                session.add(Conversation(
                    id=conv["id"],
                    contact_id=conv.get("contact_id"),
                    enquiry_id=conv.get("enquiry_id"),
                    phone_number_id=conv.get("phone_number_id", "100000000000001"),
                    wa_id=conv.get("wa_id", "923000000001"),
                    status=conv.get("status", "open"),
                    assigned_user_id=conv.get("assigned_user_id"),
                    intake_data=conv.get("intake_data", {}),
                    is_test=conv.get("is_test", True),
                ))

        # 8. Seed Conversation Messages
        for msg in data.get("messages", []):
            existing = await session.get(ConversationMessage, msg["id"])
            if not existing:
                session.add(ConversationMessage(
                    id=msg["id"],
                    conversation_id=msg["conversation_id"],
                    provider_message_id=msg.get("provider_message_id"),
                    direction=msg.get("direction", "inbound"),
                    kind=msg.get("kind", "text"),
                    body=msg.get("body", ""),
                    state=msg.get("state", "received"),
                    actor_id=msg.get("actor_id"),
                ))

        # 9. Seed Approved Knowledge
        for k in data.get("knowledge", []):
            existing = await session.get(ApprovedKnowledge, k["id"])
            if not existing:
                content = k.get("content", "")
                sha256 = hashlib.sha256(content.encode("utf-8")).hexdigest()
                session.add(ApprovedKnowledge(
                    id=k["id"],
                    title=k.get("title", ""),
                    source_path=k.get("source_path", ""),
                    content=content,
                    content_sha256=sha256,
                    state=k.get("state", "approved"),
                    approved_by="usr-test-kashif-001",
                    approved_at=datetime.now(timezone.utc),
                ))

        await session.commit()
