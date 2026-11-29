"""Connection settings for SQLite and the persistent Railway/Postgres backend."""

import ssl
from pathlib import Path

import certifi
from sqlalchemy.engine import make_url


def connection_options(database_url: str, root_certificate: str | None = None):
    url = make_url(database_url)
    options = {"pool_pre_ping": True}
    if url.drivername == "sqlite":
        url = url.set(drivername="sqlite+aiosqlite")
    if url.get_backend_name() != "postgresql" and url.drivername != "postgres":
        return url, options

    if url.host and url.host.endswith(".neon.tech"):
        if url.query.get("sslmode") in {"disable", "allow", "prefer"}:
            raise ValueError("Remote PostgreSQL connections must use verified TLS.")
        # libpq supports the channel_binding parameter in Neon connection URLs.
        certificate = root_certificate or url.query.get("sslrootcert") or certifi.where()
        url = url.set(drivername="postgresql+psycopg").update_query_dict(
            {"sslmode": "verify-full", "sslrootcert": certificate}
        )
        options.update({"pool_size": 5, "max_overflow": 5, "pool_recycle": 1800})
        return url, options

    url = url.set(drivername="postgresql+asyncpg")
    # Railway is a persistent process. Supabase session mode preserves the
    # prepared statements SQLAlchemy's asyncpg dialect needs between queries.
    if url.host and url.host.endswith("pooler.supabase.com") and url.port == 6543:
        raise ValueError("Use the Supabase session pooler connection on port 5432 for this persistent backend.")

    query = dict(url.query)
    ssl_mode = query.pop("sslmode", None)
    query_certificate = query.pop("sslrootcert", None)
    certificate = root_certificate or query_certificate
    remote = url.host not in {None, "localhost", "127.0.0.1", "::1"}
    if remote and ssl_mode in {"disable", "allow", "prefer"}:
        raise ValueError("Remote PostgreSQL connections must use verified TLS.")
    connect_args = {}
    if remote or ssl_mode in {"require", "verify-ca", "verify-full"}:
        # Even sslmode=require retains hostname and certificate verification.
        context = ssl.create_default_context()
        if certificate:
            context.load_verify_locations(cafile=certificate)
        elif url.host and url.host.endswith((".pooler.supabase.com", ".supabase.co")):
            # Supabase signs PostgreSQL certificates with its private root CA.
            # The bundled public certificate comes from the official Studio
            # download endpoint; it is never fetched from the database peer.
            context.load_verify_locations(
                cafile=Path(__file__).resolve().parents[1] / "certs" / "supabase-root-2021.crt"
            )
        connect_args["ssl"] = context
    elif ssl_mode == "disable":
        connect_args["ssl"] = False
    options.update({"connect_args": connect_args, "pool_size": 5, "max_overflow": 5, "pool_recycle": 1800})
    return url.set(query=query), options
