"""Private PostgreSQL checkpointer for LangGraph conversation threads."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path

from sqlalchemy.engine import make_url
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from psycopg import AsyncConnection
from psycopg.rows import dict_row

from apps.api.core.config import Settings

_setup_lock = asyncio.Lock()
_setup_done = False


def checkpoint_url(settings: Settings) -> str:
    url = make_url(settings.database_url)
    if url.get_backend_name() != "postgresql":
        raise ValueError("LangGraph checkpoints need PostgreSQL")
    remote = url.host not in {None, "localhost", "127.0.0.1", "::1"}
    query = dict(url.query)
    query.pop("sslmode", None)
    query.pop("sslrootcert", None)
    if remote:
        query["sslmode"] = "verify-full"
        certificate = settings.database_ssl_root_cert
        if not certificate and url.host and url.host.endswith((".pooler.supabase.com", ".supabase.co")):
            certificate = str(Path(__file__).resolve().parents[1] / "certs" / "supabase-root-2021.crt")
        if certificate:
            query["sslrootcert"] = certificate
    return url.set(drivername="postgresql", query=query).render_as_string(hide_password=False)


@asynccontextmanager
async def agent_checkpointer(settings: Settings):
    if not settings.agent_checkpoint_enabled:
        yield None
        return
    uri = checkpoint_url(settings)
    serde = JsonPlusSerializer(allowed_msgpack_modules=[])
    # Supabase's pooler may discard startup `options`; set and verify the path
    # on the actual session before the checkpointer runs any library DDL.
    async with await AsyncConnection.connect(uri, autocommit=True,
                                              prepare_threshold=0, row_factory=dict_row) as connection:
        await connection.execute("SET search_path TO agent_private")
        row = await (await connection.execute("SELECT current_schema() AS schema_name")).fetchone()
        if not row or row["schema_name"] != "agent_private":
            raise RuntimeError("Private LangGraph schema is unavailable")
        saver = AsyncPostgresSaver(connection, serde=serde)
        global _setup_done
        if not _setup_done:
            async with _setup_lock:
                if not _setup_done:
                    await saver.setup()
                    _setup_done = True
        yield saver
