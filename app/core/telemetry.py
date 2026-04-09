import logging

from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.pymongo import PymongoInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from app.core.config import Settings

logger = logging.getLogger(__name__)
_telemetry_initialized = False


def setup_telemetry(app: FastAPI, settings: Settings, postgres_engine, oracle_engine, mysql_engine=None) -> None:
    global _telemetry_initialized
    if not settings.otel_enabled:
        logger.info("OpenTelemetry is disabled")
        return

    if _telemetry_initialized:
        logger.debug("OpenTelemetry already initialized, skipping duplicate instrumentation")
        return

    resource = Resource.create({"service.name": settings.otel_service_name})
    tracer_provider = TracerProvider(resource=resource)

    exporter = OTLPSpanExporter(
        endpoint=f"{settings.otel_exporter_otlp_endpoint}/v1/traces",
    )
    tracer_provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(tracer_provider)

    FastAPIInstrumentor.instrument_app(app)
    SQLAlchemyInstrumentor().instrument(engine=postgres_engine.sync_engine)
    if mysql_engine is not None:
        SQLAlchemyInstrumentor().instrument(engine=mysql_engine.sync_engine)
    SQLAlchemyInstrumentor().instrument(engine=oracle_engine)
    PymongoInstrumentor().instrument()
    _telemetry_initialized = True

    logger.info("OpenTelemetry instrumentation initialized")
