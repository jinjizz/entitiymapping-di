"""Where a request comes from, as far as it can be trusted."""

from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from starlette.types import ASGIApp, Receive, Scope, Send

from propdocs_core import cache
from propdocs_core.config import SETTINGS

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
SIGN_IN_REQUESTS_PER_MINUTE = 120
# The SAML directory posts here from its own site, by design. The answer is signed and tied to this browser.
CROSS_SITE_PATHS = frozenset({"/api/auth/saml/acs"})
REFUSED = b'{"detail":"this request came from another website and was refused"}'


def client_address(request: Request) -> str:
    """The visitor's address: the entry the first of our own proxies added to X-Forwarded-For.

    Each proxy appends the address it was called from, so with ``TRUSTED_PROXY_HOPS`` proxies the visitor is that many
    entries from the end. Anything before it was sent by the browser and proves nothing."""
    entries = [e.strip() for e in request.headers.get("x-forwarded-for", "").split(",") if e.strip()]
    if entries:
        return entries[-min(max(SETTINGS.TRUSTED_PROXY_HOPS, 1), len(entries))][:64]
    return request.client.host if request.client else "unknown"


def _limited(what: str, request: Request, per_minute: int) -> None:
    if per_minute and not cache.allow(what, client_address(request), per_minute, 60):
        raise HTTPException(429, "too many requests; please wait a minute", headers={"Retry-After": "60"})


def limit_public(request: Request) -> None:
    """A ceiling per visitor on the public API: far above a person, below a scraper."""
    _limited("public", request, SETTINGS.PUBLIC_REQUESTS_PER_MINUTE)


def limit_sign_in(request: Request) -> None:
    """A ceiling on everything reachable before sign-in."""
    _limited("sign-in", request, SIGN_IN_REQUESTS_PER_MINUTE)


def _own_origins() -> set[str]:
    parts = urlsplit(SETTINGS.ADMIN_PUBLIC_URL)
    development = [] if SETTINGS.ENVIRONMENT == "production" else SETTINGS.CORS_ORIGINS
    return {f"{parts.scheme}://{parts.netloc}", *development}


class SameSiteOnly:
    """Refuse changes another website makes a signed-in browser send (cross-site request forgery).

    The session cookie is already ``SameSite=Lax``, but that counts www.example.com and console.example.com as the same
    site. Browsers say where a request comes from in ``Sec-Fetch-Site`` and ``Origin``, and pages cannot forge either.
    Programs send neither; they carry no cookie, so there is nothing to forge."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and self._forged(scope):
            await send({"type": "http.response.start", "status": 403,
                        "headers": [(b"content-type", b"application/json")]})
            await send({"type": "http.response.body", "body": REFUSED})
            return
        await self.app(scope, receive, send)

    @staticmethod
    def _forged(scope: Scope) -> bool:
        path = scope["path"]
        if scope["method"] in SAFE_METHODS or path in CROSS_SITE_PATHS \
                or not path.startswith(("/api/admin/", "/api/auth/")):
            return False
        headers = dict(scope["headers"])
        origin = headers.get(b"origin", b"").decode("latin-1")
        if origin and origin in _own_origins():
            return False
        site = headers.get(b"sec-fetch-site", b"").decode("latin-1")
        if site:
            return site not in ("same-origin", "none")
        host = headers.get(b"host", b"").decode("latin-1").rsplit(":", 1)[0]
        return bool(origin) and urlsplit(origin).hostname != host
