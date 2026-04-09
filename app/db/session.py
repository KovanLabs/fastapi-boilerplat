import logging
import time
from collections.abc import AsyncGenerator, Generator

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
sql_logger = logging.getLogger("app.db.sql")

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

mysql_engine: AsyncEngine = create_async_engine(
    settings.mysql_dsn,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)
mysql_session_factory = async_sessionmaker(
    bind=mysql_engine,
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


def _install_sql_logging(engine, db_system: str) -> None:
    if not settings.sql_query_logging_enabled:
        return

    level = getattr(logging, settings.sql_query_logging_level.upper(), logging.INFO)
    sql_logger.setLevel(level)

    @event.listens_for(engine, "before_cursor_execute")
    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):  # noqa: ANN001
        conn.info["query_start_time"] = time.perf_counter()

    @event.listens_for(engine, "after_cursor_execute")
    def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):  # noqa: ANN001
        start = conn.info.pop("query_start_time", None)
        if start is None:
            return
        elapsed_ms = (time.perf_counter() - start) * 1000
        sql_logger.log(
            level,
            "db.query",
            extra={
                "db_system": db_system,
                "elapsed_ms": round(elapsed_ms, 2),
                "rowcount": getattr(cursor, "rowcount", None),
                "statement": (statement[:2000] + "...") if statement and len(statement) > 2000 else statement,
            },
        )


_install_sql_logging(postgres_engine.sync_engine, "postgres")
_install_sql_logging(mysql_engine.sync_engine, "mysql")
_install_sql_logging(oracle_engine, "oracle")


async def get_postgres_session() -> AsyncGenerator[AsyncSession, None]:
    async with postgres_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_mysql_session() -> AsyncGenerator[AsyncSession, None]:
    async with mysql_session_factory() as session:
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


async def mysql_healthcheck() -> bool:
    try:
        async with mysql_engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return True
    except Exception as exc:
        logger.error("MySQL healthcheck failed", extra={"error": str(exc)})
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
