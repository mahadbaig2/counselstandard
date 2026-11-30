"""
Counsel Standard Database Session Management
Supports async SQLite for local/test and PostgreSQL for staging/production via SQLAlchemy.
"""

from typing import AsyncGenerator
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base

from apps.api.core.config import load_settings
from apps.api.db.connection import connection_options

settings = load_settings()

db_url, engine_options = connection_options(settings.database_url, settings.database_ssl_root_cert)

engine = create_async_engine(
    db_url,
    echo=False,
    future=True,
    **engine_options,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

Base = declarative_base()


async def get_db(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """Dependency that yields an async database session."""
    demo_engine = getattr(request.state, "demo_engine", None)
    factory = async_sessionmaker(demo_engine, expire_on_commit=False) if demo_engine else AsyncSessionLocal
    async with factory() as session:
        yield session
