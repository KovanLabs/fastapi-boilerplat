import hashlib
import json
import time
from collections.abc import Awaitable, Callable

from fastapi import Request
from redis.exceptions import RedisError
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from app.core.config import get_settings
from app.core import redis as core_redis

settings = get_settings()

_memory_cache: dict[str, tuple[float, bytes, int, str, dict[str, str]]] = {}


class ResponseCacheMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if not settings.cache_enabled or request.method != "GET":
            return await call_next(request)

        path = request.url.path
        if settings.cache_include_paths_list and not any(path.startswith(p) for p in settings.cache_include_paths_list):
            return await call_next(request)
        if any(path.startswith(p) for p in settings.cache_exclude_paths_list):
            return await call_next(request)

        if request.headers.get("authorization"):
            return await call_next(request)

        cache_key = _cache_key(request)
        cached = await _cache_get(cache_key)
        if cached is not None:
            body, status_code, media_type, headers = cached
            headers["x-cache"] = "HIT"
            return Response(content=body, status_code=status_code, media_type=media_type, headers=headers)

        response = await call_next(request)
        if response.status_code != 200:
            return response

        body = b""
        async for chunk in response.body_iterator:
            body += chunk

        if len(body) > settings.cache_max_body_bytes:
            return Response(
                content=body,
                status_code=response.status_code,
                media_type=response.media_type,
                headers=dict(response.headers),
            )

        headers = {"content-type": response.headers.get("content-type", "application/json")}
        await _cache_set(
            cache_key,
            body,
            response.status_code,
            response.media_type or "application/json",
            headers,
            settings.cache_default_ttl_seconds,
        )

        headers["x-cache"] = "MISS"
        return Response(
            content=body,
            status_code=response.status_code,
            media_type=response.media_type,
            headers={**dict(response.headers), **headers},
        )


def _cache_key(request: Request) -> str:
    raw_key = f"{request.method}:{request.url.path}?{request.url.query}"
    return "cache:" + hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


async def _cache_get(key: str) -> tuple[bytes, int, str, dict[str, str]] | None:
    if core_redis.redis_client is not None:
        try:
            raw = await core_redis.redis_client.get(key)
            if raw is None:
                return None
            payload = json.loads(raw.decode("utf-8"))
            return (
                payload["body"].encode("latin1"),
                int(payload["status_code"]),
                str(payload["media_type"]),
                dict(payload["headers"]),
            )
        except (RedisError, ValueError, KeyError, TypeError):
            return None

    now = time.time()
    cached = _memory_cache.get(key)
    if not cached:
        return None

    expires_at, body, status_code, media_type, headers = cached
    if now > expires_at:
        _memory_cache.pop(key, None)
        return None

    return body, status_code, media_type, headers


async def _cache_set(
    key: str,
    body: bytes,
    status_code: int,
    media_type: str,
    headers: dict[str, str],
    ttl_seconds: int,
) -> None:
    if core_redis.redis_client is not None:
        try:
            payload = json.dumps(
                {
                    "body": body.decode("latin1"),
                    "status_code": status_code,
                    "media_type": media_type,
                    "headers": headers,
                }
            )
            await core_redis.redis_client.set(key, payload, ex=ttl_seconds)
            return
        except (RedisError, ValueError):
            pass

    _memory_cache[key] = (
        time.time() + ttl_seconds,
        body,
        status_code,
        media_type,
        headers,
    )
