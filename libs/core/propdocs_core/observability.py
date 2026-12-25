"""What an operator can see from outside: Prometheus metrics, and an id that follows a request through every service.

``RequestTrace`` is plain ASGI middleware. It takes the caller's ``X-Request-ID`` or makes one, puts it on every log
line and on calls to the other services, answers with it, and counts the request by route (never by raw path, which
would make a new time series per document).
"""

import logging
import os
import re
import time
import uuid
from contextvars import ContextVar

_MULTIPROCESS_DIR = os.environ.get("PROMETHEUS_MULTIPROC_DIR")
if _MULTIPROCESS_DIR:  # several uvicorn workers in one container share their counts through files here
    os.makedirs(_MULTIPROCESS_DIR, exist_ok=True)

from prometheus_client import (  # noqa: E402  (reads the directory above when imported)
    CONTENT_TYPE_LATEST,
    REGISTRY,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)
from prometheus_client.multiprocess import MultiProcessCollector  # noqa: E402

LOG = logging.getLogger("access")
REQUEST_ID: ContextVar[str] = ContextVar("request_id", default="")
HEADER = "x-request-id"
_SAFE_ID = re.compile(r"[A-Za-z0-9._-]{8,64}")
SLOW_SECONDS = 1.0
QUIET_ROUTES = ("/metrics", "/health", "/api/health")

REQUESTS = Counter("propdocs_http_requests_total", "Requests answered.", ("service", "method", "route", "status"))
DURATION = Histogram("propdocs_http_request_seconds", "Time to answer a request.", ("service", "method", "route"),
                     buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30))
JOBS = Counter("propdocs_jobs_total", "Jobs finished by the engine.", ("kind", "status"))
JOB_DURATION = Histogram("propdocs_job_seconds", "Time a job took.", ("kind",),
                         buckets=(1, 5, 15, 60, 300, 900, 1800, 3600, 7200, 14400))


def render(*extra: object) -> tuple[bytes, str]:
    """The metrics page. ``extra`` collectors are asked for this answer only (figures read from the database)."""
    registry = CollectorRegistry()
    if _MULTIPROCESS_DIR:
        MultiProcessCollector(registry)
    else:
        registry.register(REGISTRY)
    for collector in extra:
        registry.register(collector)
    return generate_latest(registry), CONTENT_TYPE_LATEST


def outgoing_headers() -> dict[str, str]:
    """What a call to another PropDocs service carries: this request's id, and the token between services."""
    from propdocs_core.config import SETTINGS

    headers = {"X-Request-ID": REQUEST_ID.get() or uuid.uuid4().hex}
    if SETTINGS.SERVICE_TOKEN:
        headers["Authorization"] = f"Bearer {SETTINGS.SERVICE_TOKEN}"
    return headers


class RequestTrace:
    """Request id, metrics, and a log line for requests that failed or were slow."""

    def __init__(self, app, service: str) -> None:  # noqa: ANN001  (an ASGI application)
        self.app, self.service = app, service

    async def __call__(self, scope, receive, send) -> None:  # noqa: ANN001
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        supplied = dict(scope["headers"]).get(HEADER.encode(), b"").decode("latin-1")
        request_id = supplied if _SAFE_ID.fullmatch(supplied) else uuid.uuid4().hex
        token, started, status = REQUEST_ID.set(request_id), time.perf_counter(), 500

        async def answer(message: dict) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message = {**message, "headers": [*message.get("headers", []), (HEADER.encode(), request_id.encode())]}
            await send(message)

        try:
            await self.app(scope, receive, answer)
        finally:
            self._record(scope, status, time.perf_counter() - started)
            REQUEST_ID.reset(token)

    def _record(self, scope: dict, status: int, seconds: float) -> None:
        route = getattr(scope.get("route"), "path", None) or ("mounted" if scope.get("root_path") else "unmatched")
        if route.startswith(QUIET_ROUTES):
            return
        method = scope["method"] if scope["method"] in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS") \
            else "OTHER"
        REQUESTS.labels(self.service, method, route, str(status)).inc()
        DURATION.labels(self.service, method, route).observe(seconds)
        if status >= 500 or seconds > SLOW_SECONDS:
            LOG.warning("%s %s answered %s", method, route, status,
                        extra={"fields": {"status": status, "ms": round(seconds * 1000), "path": scope["path"]}})
