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
                                ConversationMessage, Enquiry, FirmMembership, Organization, Role, Service, User)
from apps.api.db.session import AsyncSessionLocal, Base, engine, settings


async def init_db(fixtures_path: str = "fixtures/demo_fictional_records.json", seed: bool | None = None, *, database_engine=engine, session_factory=AsyncSessionLocal):
    """Creates tables and seeds pilot fixtures."""
    async with database_engine.begin() as conn:
        # Hosted schema changes are managed through versioned Supabase migrations.
        # Local SQLite remains self-initializing for tests and development.
        if database_engine.dialect.name == "sqlite":
            await conn.run_sync(Base.metadata.create_all)
            columns = {row[1] for row in await conn.exec_driver_sql("PRAGMA table_info(organizations)")}
            if "timezone" not in columns:
                await conn.exec_driver_sql("ALTER TABLE organizations ADD COLUMN timezone varchar(100) NOT NULL DEFAULT 'UTC'")
            if "locale" not in columns:
                await conn.exec_driver_sql("ALTER TABLE organizations ADD COLUMN locale varchar(35) NOT NULL DEFAULT 'en'")
            if "settings_version" not in columns:
                await conn.exec_driver_sql("ALTER TABLE organizations ADD COLUMN settings_version integer NOT NULL DEFAULT 1")
            if "suspended_at" not in columns:
                await conn.exec_driver_sql("ALTER TABLE organizations ADD COLUMN suspended_at datetime")
            if "country" not in columns:
                await conn.exec_driver_sql("ALTER TABLE organizations ADD COLUMN country varchar(2)")
            if "business_hours" not in columns:
                await conn.exec_driver_sql("ALTER TABLE organizations ADD COLUMN business_hours text NOT NULL DEFAULT '{}'")
            if "default_assignee" not in columns:
                await conn.exec_driver_sql("ALTER TABLE organizations ADD COLUMN default_assignee varchar(64)")
            if "auto_ack_enabled" not in columns:
                await conn.exec_driver_sql("ALTER TABLE organizations ADD COLUMN auto_ack_enabled boolean NOT NULL DEFAULT 0")
            if "auto_ack_template_id" not in columns:
                await conn.exec_driver_sql("ALTER TABLE organizations ADD COLUMN auto_ack_template_id varchar(36)")
            contact_columns = {row[1] for row in await conn.exec_driver_sql("PRAGMA table_info(workspace_contacts)")}
            if contact_columns:
                for col_name, col_sql in (
                    ("version", "integer NOT NULL DEFAULT 1"),
                    ("organisation_id", "varchar(36)"),
                    ("preferred_channel", "varchar(30)"),
                    ("consent_whatsapp", "boolean NOT NULL DEFAULT 0"),
                    ("consent_email", "boolean NOT NULL DEFAULT 0"),
                    ("consent_updated_at", "datetime"),
                    ("opted_out_at", "datetime"),
                    ("normalized_email", "varchar(255)"),
                    ("normalized_phone", "varchar(50)"),
                    ("merged_into_id", "varchar(36)"),
                ):
                    if col_name not in contact_columns:
                        await conn.exec_driver_sql(f"ALTER TABLE workspace_contacts ADD COLUMN {col_name} {col_sql}")
            enquiry_columns = {row[1] for row in await conn.exec_driver_sql("PRAGMA table_info(workspace_enquiries)")}
            if enquiry_columns:
                for col_name, col_sql in (
                    ("service_id", "varchar(36)"),
                    ("priority", "varchar(20) NOT NULL DEFAULT 'normal'"),
                    ("blocker", "text"),
                    ("awaiting_client", "boolean NOT NULL DEFAULT 0"),
                    ("first_response_at", "datetime"),
                ):
                    if col_name not in enquiry_columns:
                        await conn.exec_driver_sql(f"ALTER TABLE workspace_enquiries ADD COLUMN {col_name} {col_sql}")
            matter_columns = {row[1] for row in await conn.exec_driver_sql("PRAGMA table_info(workspace_matters)")}
            if matter_columns and "handoff_note" not in matter_columns:
                await conn.exec_driver_sql("ALTER TABLE workspace_matters ADD COLUMN handoff_note text")
            membership_columns = {row[1] for row in await conn.exec_driver_sql("PRAGMA table_info(firm_memberships)")}
            if membership_columns:
                if "email_notifications" not in membership_columns:
                    await conn.exec_driver_sql("ALTER TABLE firm_memberships ADD COLUMN email_notifications boolean NOT NULL DEFAULT 0")
                if "notification_email" not in membership_columns:
                    await conn.exec_driver_sql("ALTER TABLE firm_memberships ADD COLUMN notification_email varchar(255)")
            alert_columns = {row[1] for row in await conn.exec_driver_sql("PRAGMA table_info(workspace_alerts)")}
            if alert_columns and "detail" not in alert_columns:
                await conn.exec_driver_sql("ALTER TABLE workspace_alerts ADD COLUMN detail varchar(500)")
            doc_columns = {row[1] for row in await conn.exec_driver_sql("PRAGMA table_info(workspace_documents)")}
            if doc_columns:
                for col_name, col_sql in (
                    ("mime_type", "varchar(100) NOT NULL DEFAULT 'text/plain'"),
                    ("version", "integer NOT NULL DEFAULT 1"),
                    ("supersedes_id", "varchar(36)"),
                    ("scan_status", "varchar(20) NOT NULL DEFAULT 'pending'"),
                ):
                    if col_name not in doc_columns:
                        await conn.exec_driver_sql(f"ALTER TABLE workspace_documents ADD COLUMN {col_name} {col_sql}")
            ai_columns = {row[1] for row in await conn.exec_driver_sql("PRAGMA table_info(workspace_ai_settings)")}
            if ai_columns and "ai_monthly_budget" not in ai_columns:
                await conn.exec_driver_sql("ALTER TABLE workspace_ai_settings ADD COLUMN ai_monthly_budget integer NOT NULL DEFAULT 1000")

    if not (settings.seed_fixtures if seed is None else seed):
        return

    # Seed fixtures if file exists
    path = Path(fixtures_path)
    if not path.exists():
        return

    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    async with session_factory() as session:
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
        new_user_ids = set()
        for u in data.get("users", []):
            existing = await session.get(User, u["id"])
            if not existing:
                new_user_ids.add(u["id"])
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

        # Explicit fixture memberships are inserted once. Revoking a membership
        # must survive future application restarts.
        for membership in data.get("firm_memberships", []):
            if membership["user_id"] in new_user_ids:
                session.add(FirmMembership(**membership))

        await session.commit()
