import logging
import time
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from prometheus_client import Counter, Histogram, generate_latest
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import get_settings

REQUESTS = Counter("knowledge_http_requests_total", "HTTP requests", ["method", "route", "status"])
LATENCY = Histogram("knowledge_http_request_seconds", "HTTP request latency", ["method", "route"])
INGESTS = Counter("knowledge_ingest_documents_total", "Documents ingested", ["status"])
SEARCHES = Counter("knowledge_searches_total", "Searches", ["mode"])


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        started = time.perf_counter()
        response = await call_next(request)
        route = request.scope.get("route")
        label = getattr(route, "path", request.url.path)
        REQUESTS.labels(request.method, label, str(response.status_code)).inc()
        LATENCY.labels(request.method, label).observe(time.perf_counter() - started)
        return response


def configure_observability(app: FastAPI) -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    app.add_middleware(MetricsMiddleware)
    endpoint = get_settings().otel_exporter_otlp_endpoint
    if endpoint:
        try:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
                OTLPSpanExporter,
            )
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
            from opentelemetry.sdk.resources import Resource
            from opentelemetry.sdk.trace import TracerProvider
            from opentelemetry.sdk.trace.export import BatchSpanProcessor

            provider = TracerProvider(
                resource=Resource.create({"service.name": "knowledge-backend"})
            )
            provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint)))
            FastAPIInstrumentor.instrument_app(app, tracer_provider=provider)
        except Exception:
            logging.getLogger(__name__).exception("OpenTelemetry instrumentation failed")


async def metrics_response() -> Response:
    return Response(generate_latest(), media_type="text/plain; version=0.0.4")
