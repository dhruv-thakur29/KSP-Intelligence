"""
PostgreSQL connection setup (SQLAlchemy 2.0, async).

Exposes:
- Base: declarative base all ORM models (app/models/) inherit from
- engine: the single async engine for the process
- get_db: FastAPI dependency that yields a scoped AsyncSession per request

Repositories receive a session via get_db — they never create their
own engine/session, so tests can swap in a different session cleanly.
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.core.config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.postgres_dsn_async,
    echo=settings.debug,
    pool_pre_ping=True,
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    expire_on_commit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Yield a request-scoped AsyncSession, closed automatically after use.

    Repositories only ever `flush()` (see `app/repositories/base.py`), so
    something in the request lifecycle has to own the transaction
    boundary. This is that place: on a clean handler return the session
    is committed so writes actually persist; on any exception the
    transaction is rolled back before it propagates, so a failed request
    never leaves a partial write behind.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
