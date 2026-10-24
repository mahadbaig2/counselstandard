"""
SAK OS Database Session Management
Supports async SQLite for local/test and PostgreSQL for staging/production via SQLAlchemy.
"""

from typing import AsyncGenerator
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


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency that yields an async database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
