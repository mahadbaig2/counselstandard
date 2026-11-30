"""Apply checked-in CRM migrations to a dedicated Neon database."""

import hashlib
import os
from pathlib import Path

import certifi
import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg.sql import Identifier, SQL

# This baseline's SQL changed only in its opening branding comment. Accept
# the original checksum for databases initialized before the rename.
LEGACY_COMMENT_ONLY_CHECKSUMS = {
    "20261013052956_crm_baseline.sql": "7bed45752039067326ebbcb3703ea8f5e6aa7eb9ead200418bb2841d0f466606",
}


def migrate(database_url: str) -> None:
    host = conninfo_to_dict(database_url).get("host", "")
    if not host.endswith(".neon.tech") or "-pooler." in host:
        raise ValueError("Neon migrations require a direct Neon PostgreSQL URL.")

    migrations = Path(__file__).resolve().parents[3] / "supabase" / "migrations"
    files = sorted(migrations.glob("*.sql"))
    if not files:
        raise RuntimeError("No migrations were found.")

    with psycopg.connect(database_url, sslmode="verify-full", sslrootcert=certifi.where(), connect_timeout=20) as connection:
        connection.execute("SELECT pg_advisory_xact_lock(832125739)")
        if connection.execute(
            "SELECT to_regclass('counsel_migrations.applied') IS NULL AND to_regclass('public.users') IS NOT NULL"
        ).fetchone()[0]:
            raise RuntimeError("Use an empty database or one initialized by this migration runner.")

        # The historical SQL expects these Supabase roles and the extensions
        # schema. Here the roles exist only as non-login grant targets.
        for role in ("anon", "authenticated", "supabase_auth_admin"):
            if connection.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)).fetchone() is None:
                connection.execute(SQL("CREATE ROLE {} NOLOGIN").format(Identifier(role)))
        connection.execute("CREATE SCHEMA IF NOT EXISTS extensions")
        connection.execute("CREATE SCHEMA IF NOT EXISTS counsel_migrations")
        connection.execute(
            "CREATE TABLE IF NOT EXISTS counsel_migrations.applied (name text PRIMARY KEY, sha256 text NOT NULL)"
        )
        applied = dict(connection.execute("SELECT name, sha256 FROM counsel_migrations.applied"))
        for migration in files:
            original = migration.read_text(encoding="utf-8")
            checksum = hashlib.sha256(original.encode()).hexdigest()
            if migration.name in applied:
                if applied[migration.name] not in (checksum, LEGACY_COMMENT_ONLY_CHECKSUMS.get(migration.name)):
                    raise RuntimeError(f"Applied migration changed: {migration.name}")
                continue
            statements = original.strip()
            if statements.startswith("BEGIN;") and statements.endswith("COMMIT;"):
                statements = statements[len("BEGIN;"):-len("COMMIT;")]
            if migration.name == "20261016094827_move_agent_checkpoints_private.sql":
                # Apply the default grants to the actual Neon owner role.
                statements = statements.replace("ALTER DEFAULT PRIVILEGES FOR ROLE postgres", "ALTER DEFAULT PRIVILEGES")
            print(f"Applying {migration.name}", flush=True)
            connection.execute(statements, prepare=False)
            connection.execute(
                "INSERT INTO counsel_migrations.applied (name, sha256) VALUES (%s, %s)",
                (migration.name, checksum),
            )
    print("Neon schema is current.", flush=True)


if __name__ == "__main__":
    try:
        migrate(os.environ["DATABASE_URL"])
    except (ValueError, KeyError, psycopg.Error, RuntimeError) as error:
        # Cloud logs must not print a connection string or database error detail.
        message = str(error).lower()
        reason = getattr(error, "sqlstate", None) or type(error).__name__
        if isinstance(error, psycopg.OperationalError):
            for marker, label in (
                ("could not translate host", "database hostname could not be resolved"),
                ("does not match host name", "TLS certificate hostname mismatch"),
                ("certificate", "TLS certificate verification failed"),
                ("password authentication failed", "database credentials were rejected"),
                ("endpoint", "Neon endpoint connection failed"),
                ("timeout", "database connection timed out"),
                ("permission denied", "database permission denied"),
            ):
                if marker in message:
                    reason = label
                    break
        raise SystemExit(f"Neon migration failed ({reason}).") from None
