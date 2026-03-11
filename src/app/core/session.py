from collections.abc import AsyncGenerator
from typing import Any, cast

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)
from sqlmodel import SQLModel, text
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings

_engine_cache: AsyncEngine | None = None
_session_factory_cache: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Lazily builds the engine so module imports stay side-effect free."""
    global _engine_cache

    if _engine_cache is None:
        settings = get_settings()
        database_url = str(settings.SQLALCHEMY_DATABASE_URI)
        _engine_cache = create_async_engine(
            database_url,
            echo=(settings.ENVIRONMENT == "local"),
            pool_pre_ping=True,
            pool_size=10,
            max_overflow=20,
            future=True,
        )

    return _engine_cache


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Returns a cached async session factory backed by `get_engine()`."""
    global _session_factory_cache

    if _session_factory_cache is None:
        _session_factory_cache = async_sessionmaker(
            bind=get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )

    return _session_factory_cache


def reset_session_providers() -> None:
    """Test helper to clear provider caches for deterministic setup."""
    global _engine_cache, _session_factory_cache
    _engine_cache = None
    _session_factory_cache = None


class _EngineShim:
    """Backward-compatible shim for modules still importing `engine`."""

    def __getattr__(self, name: str) -> Any:
        return getattr(get_engine(), name)


class _SessionFactoryShim:
    """Backward-compatible shim for modules still importing session factory."""

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return get_session_factory()(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(get_session_factory(), name)

# Temporary compatibility aliases.
engine = cast(AsyncEngine, _EngineShim())
async_session_factory = cast(async_sessionmaker[AsyncSession], _SessionFactoryShim())


# Dependencia para FastAPI (The "Get DB" function)
# Esta funcion se usara en cada endpoint que necesite base de datos
# abre una session, la presta y la cierra automaticamente al terminar la peticion
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    session_factory = get_session_factory()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def create_db_and_tables() -> None:
    """Crea las tablas en la BD"""
    from app.db.init_data import init_db
    from app.models import knowledge as knowledge_models
    from app.models import patient as patient_models

    _ = (knowledge_models.KnowledgeBase, patient_models.Patient)

    # Esto es codigo SQL puro que indica activar pgvector
    async with get_engine().begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(SQLModel.metadata.create_all)

    session_factory = get_session_factory()
    async with session_factory() as session:
        await init_db(session)
