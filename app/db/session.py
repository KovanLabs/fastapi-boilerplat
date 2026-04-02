import logging
from collections.abc import AsyncGenerator, Generator

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

postgres_engine: AsyncEngine = create_async_engine(
    settings.postgres_dsn,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)
postgres_session_factory = async_sessionmaker(
    bind=postgres_engine,
    class_=AsyncSession,
    autoflush=False,
    expire_on_commit=False,
)

oracle_engine = create_engine(
    settings.oracle_dsn,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
)
oracle_session_factory = sessionmaker(
    bind=oracle_engine,
    class_=Session,
    autoflush=False,
    expire_on_commit=False,
)

mongodb_client = AsyncIOMotorClient(settings.mongodb_dsn)
mongodb_database: AsyncIOMotorDatabase = mongodb_client[settings.mongodb_db_name]


async def get_postgres_session() -> AsyncGenerator[AsyncSession, None]:
    async with postgres_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def get_oracle_session() -> Generator[Session, None, None]:
    with oracle_session_factory() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise


async def postgres_healthcheck() -> bool:
    try:
        async with postgres_engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.error("Postgres healthcheck failed", extra={"error": str(exc)})
        return False


def oracle_healthcheck() -> bool:
    try:
        with oracle_engine.connect() as connection:
            connection.execute(text("SELECT 1 FROM DUAL"))
        return True
    except Exception as exc:
        logger.error("Oracle healthcheck failed", extra={"error": str(exc)})
        return False


async def mongodb_healthcheck() -> bool:
    try:
        await mongodb_database.command("ping")
        return True
    except Exception as exc:
        logger.error("MongoDB healthcheck failed", extra={"error": str(exc)})
        return False
