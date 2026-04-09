import logging
import time
from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any, ParamSpec, TypeVar, overload

from opentelemetry import trace

from app.core.config import get_settings

logger = logging.getLogger("app.func.timing")
settings = get_settings()
tracer = trace.get_tracer("app.instrumentation")

P = ParamSpec("P")
R = TypeVar("R")


def _is_enabled() -> bool:
    # Global toggle to avoid overhead when disabled
    return settings.otel_enabled


@overload
def time_function(name: str) -> Callable[[Callable[P, R]], Callable[P, R]]: ...


@overload
def time_function(fn: Callable[P, R]) -> Callable[P, R]: ...


def time_function(arg: str | Callable[P, R]) -> Callable[[Callable[P, R]], Callable[P, R]] | Callable[P, R]:
    """
    Decorator to log and trace function execution time.

    Usage:
    - @time_function
    - @time_function("auth.register_user")
    """

    def decorator(fn: Callable[P, R]) -> Callable[P, R]:
        name = arg if isinstance(arg, str) else f"{fn.__module__}.{fn.__name__}"

        if not _is_enabled():
            return fn

        if asyncio.iscoroutinefunction(fn):  # type: ignore[name-defined]

            @wraps(fn)
            async def async_wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
                start = time.perf_counter()
                with tracer.start_as_current_span(name) as span:
                    try:
                        result = await fn(*args, **kwargs)
                        return result
                    finally:
                        elapsed_ms = (time.perf_counter() - start) * 1000
                        span.set_attribute("app.func.elapsed_ms", round(elapsed_ms, 2))
                        logger.info(
                            "function.executed",
                            extra={
                                "function_name": name,
                                "elapsed_ms": round(elapsed_ms, 2),
                            },
                        )

            return async_wrapper

        @wraps(fn)
        def sync_wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            start = time.perf_counter()
            with tracer.start_as_current_span(name) as span:
                try:
                    result = fn(*args, **kwargs)
                    return result
                finally:
                    elapsed_ms = (time.perf_counter() - start) * 1000
                    span.set_attribute("app.func.elapsed_ms", round(elapsed_ms, 2))
                    logger.info(
                        "function.executed",
                        extra={
                            "function_name": name,
                            "elapsed_ms": round(elapsed_ms, 2),
                        },
                    )

        return sync_wrapper

    if callable(arg):
        return decorator(arg)
    return decorator

