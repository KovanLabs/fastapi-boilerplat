import logging
import logging.config

from opentelemetry import trace
from pythonjsonlogger import jsonlogger

from app.core.request_context import get_request_id


class JsonLogFormatter(jsonlogger.JsonFormatter):
    def add_fields(self, log_record, record, message_dict):
        super().add_fields(log_record, record, message_dict)
        log_record.setdefault("level", record.levelname)
        log_record.setdefault("logger", record.name)


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "request_id"):
            record.request_id = get_request_id()
        return True


class TraceContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "trace_id"):
            record.trace_id = "-"
        if not hasattr(record, "span_id"):
            record.span_id = "-"

        span = trace.get_current_span()
        ctx = span.get_span_context()
        if ctx is not None and getattr(ctx, "is_valid", False):
            record.trace_id = f"{ctx.trace_id:032x}"
            record.span_id = f"{ctx.span_id:016x}"
        return True


def setup_logging(log_level: str = "INFO", log_json: bool = True) -> None:
    formatter_class = "app.core.logging.JsonLogFormatter" if log_json else "logging.Formatter"
    formatter_kwargs = {
        "format": (
            "%(asctime)s %(levelname)s %(name)s %(message)s "
            "[request_id=%(request_id)s trace_id=%(trace_id)s span_id=%(span_id)s]"
        ),
    }

    logging.config.dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "default": {
                    "()": formatter_class,
                    **formatter_kwargs,
                }
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "default",
                    "filters": ["request_id_filter", "trace_context_filter"],
                }
            },
            "filters": {
                "request_id_filter": {
                    "()": "app.core.logging.RequestIdFilter",
                },
                "trace_context_filter": {
                    "()": "app.core.logging.TraceContextFilter",
                },
            },
            "loggers": {
                "": {
                    "handlers": ["console"],
                    "level": log_level,
                },
                "uvicorn": {
                    "handlers": ["console"],
                    "level": log_level,
                    "propagate": False,
                },
                "uvicorn.error": {
                    "handlers": ["console"],
                    "level": log_level,
                    "propagate": False,
                },
                "uvicorn.access": {
                    "handlers": ["console"],
                    "level": log_level,
                    "propagate": False,
                },
            },
        }
    )
