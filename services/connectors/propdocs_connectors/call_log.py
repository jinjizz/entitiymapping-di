"""Every tool call is logged twice: one structured log line, and one CONNECTOR_CALLS row the console shows.

    with logged_call("fetch_file", source=source, rel_path=rel_path) as result:
        ...
        result["bytes"] = len(data)        # anything added here lands in the log line and the call log

Writing the call-log row is best effort: a database hiccup never fails a tool call.
"""

import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager

from propdocs_core.db import SESSION_FACTORY
from propdocs_core.models import ConnectorCall

LOG = logging.getLogger("connectors")
DETAIL_MAX = 300


@contextmanager
def logged_call(tool: str, **fields: object) -> Iterator[dict]:
    started, result = time.perf_counter(), {}
    outcome = "ERROR"
    try:
        yield result
        outcome = "OK"
    except Exception as exc:
        result["error"] = str(exc)
        raise
    finally:
        duration_ms = round((time.perf_counter() - started) * 1000, 1)
        LOG.info("tool call", extra={"fields": {"tool": tool, **fields, **result, "outcome": outcome,
                                                "duration_ms": duration_ms}})
        _record(tool, fields, result, outcome, duration_ms)


def _record(tool: str, fields: dict, result: dict, outcome: str, duration_ms: float) -> None:
    detail = ", ".join(f"{k}={v}" for k, v in {**fields, **result}.items() if k not in ("source", "sources"))
    try:
        with SESSION_FACTORY() as session:
            session.add(ConnectorCall(tool=tool, source=str(fields.get("source") or "") or None, outcome=outcome,
                                      detail=detail[:DETAIL_MAX] or None, duration_ms=duration_ms))
            session.commit()
    except Exception:  # noqa: BLE001
        LOG.debug("call log not persisted", exc_info=True)
