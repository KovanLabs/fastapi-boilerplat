import asyncio

from fastapi import APIRouter

from app.core.redis import redis_healthcheck
from app.db.session import mongodb_healthcheck, mysql_healthcheck, oracle_healthcheck, postgres_healthcheck
from app.schemas.health import HealthResponse, HealthStatus

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=HealthResponse)
async def health_all() -> HealthResponse:
    postgres_ok, mysql_ok, oracle_ok, mongo_ok, redis_ok = await asyncio.gather(
        postgres_healthcheck(),
        mysql_healthcheck(),
        asyncio.to_thread(oracle_healthcheck),
        mongodb_healthcheck(),
        redis_healthcheck(),
    )

    checks = [
        HealthStatus(
            component="postgres",
            status="up" if postgres_ok else "down",
            details="PostgreSQL async engine",
        ),
        HealthStatus(
            component="mysql",
            status="up" if mysql_ok else "down",
            details="MySQL async engine",
        ),
        HealthStatus(
            component="oracle",
            status="up" if oracle_ok else "down",
            details="Oracle dedicated engine",
        ),
        HealthStatus(
            component="mongodb",
            status="up" if mongo_ok else "down",
            details="MongoDB dedicated client",
        ),
        HealthStatus(
            component="redis",
            status="up" if redis_ok else "down",
            details="Redis cache and rate-limit backend",
        ),
    ]
    overall_ok = all(check.status == "up" for check in checks)
    return HealthResponse(overall_status="up" if overall_ok else "degraded", checks=checks)


@router.get("/{tag}", response_model=HealthResponse)
async def health_by_tag(tag: str) -> HealthResponse:
    normalized = tag.lower().strip()
    if normalized == "postgres":
        ok = await postgres_healthcheck()
        checks = [HealthStatus(component="postgres", status="up" if ok else "down", details="tag check")]
    elif normalized == "mysql":
        ok = await mysql_healthcheck()
        checks = [HealthStatus(component="mysql", status="up" if ok else "down", details="tag check")]
    elif normalized == "oracle":
        ok = await asyncio.to_thread(oracle_healthcheck)
        checks = [HealthStatus(component="oracle", status="up" if ok else "down", details="tag check")]
    elif normalized == "mongodb":
        ok = await mongodb_healthcheck()
        checks = [HealthStatus(component="mongodb", status="up" if ok else "down", details="tag check")]
    elif normalized == "redis":
        ok = await redis_healthcheck()
        checks = [HealthStatus(component="redis", status="up" if ok else "down", details="tag check")]
    else:
        checks = [HealthStatus(component=normalized, status="unknown", details="tag not supported")]
        ok = False

    return HealthResponse(overall_status="up" if ok else "degraded", checks=checks)
