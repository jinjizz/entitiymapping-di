"""Helpers shared by the HTTP-based providers (SharePoint, Google Drive): token cache, throttling, records."""

import time
from collections.abc import Callable
from datetime import datetime

import httpx

from propdocs_core.connectors.base import SourceFile

TIMEOUT = httpx.Timeout(30.0, connect=8.0)
PDF_MIME = "application/pdf"
TOKEN_MARGIN_SECONDS = 120
THROTTLED = frozenset({429, 503})  # Graph and Drive both throttle with these, usually with Retry-After
MAX_ATTEMPTS = 4
MAX_WAIT_SECONDS = 30.0


def is_pdf(name: str, mime: str = "") -> bool:
    return name.lower().endswith(".pdf") or mime == PDF_MIME


def source_file(rel_path: str, size: int, sha256: str, modified_iso: str) -> SourceFile:
    """A SourceFile from the fields every cloud listing returns."""
    folder, _, name = rel_path.rpartition("/")
    return SourceFile(rel_path=rel_path, folder=folder, file_name=name, size_bytes=size, sha256=sha256,
                      modified_at=datetime.fromisoformat(modified_iso.replace("Z", "+00:00")))


class TokenCache:
    """An OAuth access token, fetched again a couple of minutes before it expires."""

    def __init__(self, fetch: Callable[[], dict]) -> None:
        self._fetch = fetch
        self._value, self._expires_at = "", 0.0

    def get(self) -> str:
        if time.time() > self._expires_at - TOKEN_MARGIN_SECONDS:
            body = self._fetch()
            self._value = body["access_token"]
            self._expires_at = time.time() + float(body.get("expires_in", 3600))
        return self._value

    def header(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.get()}"}


def get_with_backoff(http: httpx.Client, url: str, *, headers: dict[str, str], params: dict | None = None,
                     sleep: Callable[[float], None] = time.sleep) -> httpx.Response:
    """GET that waits out throttling: honours Retry-After (seconds), else backs off 1, 2, 4 s; then gives up
    and returns the last response so the caller reports it."""
    for attempt in range(MAX_ATTEMPTS):
        response = http.get(url, params=params, headers=headers)
        if response.status_code not in THROTTLED or attempt == MAX_ATTEMPTS - 1:
            return response
        sleep(min(_retry_after(response) or 2.0 ** attempt, MAX_WAIT_SECONDS))
    return response


def _retry_after(response: httpx.Response) -> float | None:
    try:
        return float(response.headers.get("Retry-After", ""))
    except ValueError:
        return None
