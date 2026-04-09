import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette import status
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import setup_logging
from app.core.redis import close_redis, init_redis
from app.core.telemetry import setup_telemetry
from app.db.base import Base
from app.db.seed import seed_dummy_data
from app.db.session import mongodb_client, mysql_engine, oracle_engine, postgres_engine, postgres_session_factory
from app.middleware.cache import ResponseCacheMiddleware
from app.middleware.rate_limit import RateLimitMiddleware
from app.middleware.request_context import RequestContextMiddleware

settings = get_settings()
setup_logging(settings.log_level, settings.log_json)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("application.starting", extra={"request_id": "startup"})

    await init_redis()

    if not settings.skip_startup_db and settings.create_db_schema_on_startup:
        async with postgres_engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    if not settings.skip_startup_db and settings.seed_dummy_data_on_startup:
        async with postgres_session_factory() as session:
            await seed_dummy_data(session)

    yield

    await close_redis()
    mongodb_client.close()
    if not settings.skip_startup_db:
        await postgres_engine.dispose()
    logger.info("application.stopped", extra={"request_id": "shutdown"})


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    debug=settings.debug,
    lifespan=lifespan,
)

app.add_middleware(RequestContextMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(ResponseCacheMiddleware)
app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=settings.allowed_hosts_list,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_v1_prefix)

setup_telemetry(app, settings, postgres_engine, oracle_engine, mysql_engine)


@app.get("/livez", tags=["k8s"], status_code=status.HTTP_204_NO_CONTENT)
async def livez() -> None:
    return None


@app.get("/readyz", tags=["k8s"])
async def readyz() -> dict[str, str]:
    # Keep this fast; optional deep dependency checks live under /api/v1/health
    return {"status": "ready"}


@app.get("/", tags=["root"])
async def root() -> dict[str, str]:
    return {
        "message": "Enterprise FastAPI boilerplate is running",
        "docs": "/docs",
    }
