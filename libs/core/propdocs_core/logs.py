"""Structured logging shared by every service.

One JSON object per line on stdout, so Docker, Loki, CloudWatch or any log shipper can index the fields
without parsing free text. Pass context with ``extra={"fields": {...}}``:

    LOG.info("tool call", extra={"fields": {"tool": "list_files", "source": "sharepoint", "files": 182}})

Set ``PDR_LOG_FORMAT=TEXT`` for human-readable lines during local development.
"""

import json
import logging
import os
import sys
from datetime import UTC, datetime

LOG_FORMAT_ENV = "PDR_LOG_FORMAT"
LOG_LEVEL_ENV = "PDR_LOG_LEVEL"


class JsonFormatter(logging.Formatter):
    """Render a log record as a single JSON line with the service name and any structured fields."""

    def __init__(self, service: str) -> None:
        super().__init__()
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        from propdocs_core.observability import REQUEST_ID

        payload = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "service": self.service,
            "logger": record.name,
            "msg": record.getMessage(),
            **({"request_id": REQUEST_ID.get()} if REQUEST_ID.get() else {}),
            **getattr(record, "fields", {}),
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(service: str) -> None:
    """Install the root handler for a service process. Safe to call more than once.

    Args:
        service: Name stamped on every line (backend, engine, search, connectors).
    """
    handler = logging.StreamHandler(sys.stdout)
    if os.environ.get(LOG_FORMAT_ENV, "JSON").upper() == "TEXT":
        handler.setFormatter(logging.Formatter(f"%(asctime)s %(levelname)s {service} %(name)s: %(message)s"))
    else:
        handler.setFormatter(JsonFormatter(service))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(os.environ.get(LOG_LEVEL_ENV, "INFO").upper())
    logging.getLogger("httpx").setLevel(logging.WARNING)  # one line per HTTP call is noise at INFO
