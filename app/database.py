from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base

from app.config import settings

# ── Engine ────────────────────────────────────────────────────────────────────
# For SQLite: sqlite+aiosqlite:///./restaurant.db
# For PostgreSQL: postgresql+asyncpg://user:password@host/db
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,          # set True to log SQL in development
    future=True,
    # SQLite-specific: not needed for PostgreSQL
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {},
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

Base = declarative_base()


async def get_db() -> AsyncSession:
    """FastAPI dependency: yields an async DB session, closes it after the request."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def create_tables() -> None:
    """Create all tables. Called once on startup."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# Alias used by the scheduler
async_session_factory = AsyncSessionLocal
