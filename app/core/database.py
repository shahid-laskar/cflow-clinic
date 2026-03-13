"""
ClinicFlow — Database Engine and Session Management

Two engines:
  1. async_engine   → used by FastAPI routes (non-blocking I/O)
  2. sync_engine    → used by Alembic migrations and Celery tasks

Why two engines?
  FastAPI is fully async. Using a synchronous DB driver inside an async
  route blocks the event loop and kills concurrency. So we use asyncpg.

  Alembic (migrations) and Celery tasks are synchronous. asyncpg doesn't
  work in synchronous contexts, so we use psycopg2 for those.

Session usage pattern:
  async def some_route(db: AsyncSession = Depends(get_async_db)):
      result = await db.execute(select(User))
      ...
"""

from collections.abc import AsyncGenerator, Generator

from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import settings

# ── Async Engine (FastAPI routes) ─────────────────────────────────────────────
async_engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DATABASE_ECHO,
    pool_size=settings.DATABASE_POOL_SIZE,
    max_overflow=settings.DATABASE_MAX_OVERFLOW,
    pool_pre_ping=True,  # Check connection health before using from pool
    pool_recycle=3600,  # Recycle connections after 1 hour (prevents stale connections)
)

# Session factory for async sessions
# expire_on_commit=False: Don't expire objects after commit
# (important for async — avoids lazy-load issues after commit)
AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


# ── Sync Engine (Alembic + Celery) ────────────────────────────────────────────
# NullPool: Don't pool connections for the sync engine.
# Alembic runs as a CLI tool; connection pooling doesn't help and can cause issues.
sync_engine = create_engine(
    settings.DATABASE_URL_SYNC,
    echo=settings.DATABASE_ECHO,
    poolclass=NullPool,
)

SyncSessionLocal = sessionmaker(
    bind=sync_engine,
    autocommit=False,
    autoflush=False,
)


# ── Dependency for FastAPI routes ─────────────────────────────────────────────
async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that yields an async database session.

    Automatically handles:
      - Session creation
      - Commit on success
      - Rollback on exception
      - Session close (always)

    Usage:
        async def my_route(db: AsyncSession = Depends(get_async_db)):
            result = await db.execute(select(User))
            users = result.scalars().all()
            return users
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ── Dependency alias ─────────────────────────────────────────────────────────
# Shorter alias used in router type annotations
# from app.core.database import DbSession
# async def route(db: DbSession = Depends(get_async_db)):
DbSession = AsyncSession


# ── Sync session for Celery tasks ─────────────────────────────────────────────
def get_sync_db() -> Generator[Session, None, None]:
    """
    Sync session for use in Celery tasks.
    Celery tasks are synchronous — use this instead of get_async_db().

    Usage in Celery task:
        def my_task():
            with get_sync_db_context() as db:
                db.query(Appointment).filter(...).all()
    """
    db = SyncSessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
