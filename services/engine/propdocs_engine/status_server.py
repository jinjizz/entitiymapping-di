"""The engine's window to the outside: ``/metrics``, ``/health/live`` on ``PDR_METRICS_PORT``. Nothing else listens."""

import logging
import threading
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from propdocs_core.observability import render

LOG = logging.getLogger(__name__)


def serve(port: int, alive: Callable[[], bool]) -> ThreadingHTTPServer:
    """Answer in the background until ``shutdown`` is called."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802  (the name http.server looks for)
            if self.path == "/metrics":
                body, content_type = render()
                self._answer(200, body, content_type)
            elif self.path == "/health/live":
                ok = alive()
                self._answer(200 if ok else 503, b"ok" if ok else b"no heartbeat", "text/plain")
            else:
                self._answer(404, b"", "text/plain")

        def _answer(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args: object) -> None:
            """Probes every few seconds are not news."""

    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)  # noqa: S104  (scraped from outside the container)
    threading.Thread(target=server.serve_forever, name="status", daemon=True).start()
    LOG.info("metrics and health on port %s", port)
    return server
