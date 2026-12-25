"""OpenID Connect, authorization-code flow with PKCE, against the company directory itself.

``authorize_url`` starts sign-in; ``exchange_code`` finishes it and returns the verified claims. The id_token
is verified here, not trusted: signature against the directory's published keys (JWKS), issuer, audience,
expiry and the nonce bound to this browser's sign-in attempt. ``test_connection`` checks a stored
configuration end to end without signing anyone in.
"""

import base64
import hashlib
import secrets
import time
from dataclasses import dataclass
from urllib.parse import urlencode

import httpx
import jwt

from propdocs_api.identity.providers import Provider
from propdocs_core.config import SETTINGS
from propdocs_core.constants import IdentityProviderId

HTTP_TIMEOUT_SECONDS = 8.0
DISCOVERY_TTL_SECONDS = 3600
CLOCK_SKEW_SECONDS = 120
ALGORITHMS = ["RS256", "PS256", "ES256"]  # signatures only: never a shared secret, never "none"
_CACHE: dict[str, tuple[float, dict]] = {}


class OidcError(RuntimeError):
    """The directory refused, was unreachable, or returned something that failed verification."""


@dataclass(frozen=True)
class Check:
    id: str
    status: str  # OK | WARN | FAIL
    message: str


def redirect_uri(provider: Provider) -> str:
    """Where the directory sends people back to; an administrator registers it there."""
    if provider.id == IdentityProviderId.SAML:
        return f"{SETTINGS.ADMIN_PUBLIC_URL.rstrip('/')}/api/auth/saml/acs"
    return f"{SETTINGS.ADMIN_PUBLIC_URL.rstrip('/')}/api/auth/callback/{provider.id.lower()}"


def _client() -> httpx.Client:
    return httpx.Client(timeout=HTTP_TIMEOUT_SECONDS)


def _cached_json(url: str) -> dict:
    hit = _CACHE.get(url)
    if hit and time.monotonic() - hit[0] < DISCOVERY_TTL_SECONDS:
        return hit[1]
    try:
        with _client() as client:
            response = client.get(url)
            response.raise_for_status()
            body = response.json()
    except httpx.HTTPStatusError as exc:
        issuer = url.split("/.well-known")[0]
        raise OidcError(f"the directory answered HTTP {exc.response.status_code} for {issuer}") from exc
    except (httpx.HTTPError, ValueError) as exc:
        issuer = url.split("/.well-known")[0]
        raise OidcError(f"could not reach {issuer} ({exc.__class__.__name__})") from exc
    _CACHE[url] = (time.monotonic(), body)
    return body


def discovery(provider: Provider, config: dict) -> dict:
    return _cached_json(provider.discovery_url(config))


def pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def authorize_url(provider: Provider, config: dict, state: str, nonce: str, challenge: str) -> str:
    params = {
        "client_id": config["client_id"], "response_type": "code", "redirect_uri": redirect_uri(provider),
        "scope": " ".join(provider.scopes), "state": state, "nonce": nonce,
        "code_challenge": challenge, "code_challenge_method": "S256", "prompt": "select_account",
    }
    if provider.id == IdentityProviderId.GOOGLE and config.get("hosted_domain"):
        params["hd"] = config["hosted_domain"]  # a hint for the account picker; enforced on the token below
    return f"{discovery(provider, config)['authorization_endpoint']}?{urlencode(params)}"


def _expected_issuer(provider: Provider, config: dict, meta: dict) -> str:
    issuer = meta["issuer"]
    return issuer.replace("{tenantid}", str(config.get("tenant_id", "")))


def verify_id_token(provider: Provider, config: dict, id_token: str, nonce: str) -> dict:
    meta = discovery(provider, config)
    try:
        header = jwt.get_unverified_header(id_token)
        keys = _cached_json(meta["jwks_uri"]).get("keys", [])
        jwk = next((k for k in keys if k.get("kid") == header.get("kid")), None)
        if jwk is None:  # keys rotate: refetch once
            _CACHE.pop(meta["jwks_uri"], None)
            keys = _cached_json(meta["jwks_uri"]).get("keys", [])
            jwk = next((k for k in keys if k.get("kid") == header.get("kid")), None)
        if jwk is None:
            raise OidcError("id_token signed with an unknown key")
        claims = jwt.decode(id_token, jwt.PyJWK(jwk).key, algorithms=ALGORITHMS, audience=config["client_id"],
                            issuer=_expected_issuer(provider, config, meta), leeway=CLOCK_SKEW_SECONDS)
    except jwt.PyJWTError as exc:
        raise OidcError(f"id_token rejected: {exc}") from exc
    if not secrets.compare_digest(str(claims.get("nonce", "")), nonce):
        raise OidcError("id_token nonce does not match this sign-in")
    return claims


def exchange_code(provider: Provider, config: dict, secret: str, code: str, verifier: str, nonce: str) -> dict:
    meta = discovery(provider, config)
    form = {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri(provider),
            "client_id": config["client_id"], "client_secret": secret, "code_verifier": verifier}
    try:
        with _client() as client:
            response = client.post(meta["token_endpoint"], data=form)
    except httpx.HTTPError as exc:
        raise OidcError(f"token endpoint unreachable: {exc}") from exc
    body = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
    if response.status_code != 200 or "id_token" not in body:
        reason = body.get("error_description") or body.get("error") or response.status_code
        raise OidcError(f"code exchange refused: {reason}")
    return verify_id_token(provider, config, body["id_token"], nonce)


def _probe_client(provider: Provider, config: dict, secret: str, token_endpoint: str) -> Check:
    """Prove the client id + secret without signing anyone in.

    Entra: a client-credentials token request succeeds only with a valid secret. Google: exchanging a bogus
    code answers ``invalid_grant`` when the client authenticated and ``invalid_client`` when it did not.
    """
    if provider.id == IdentityProviderId.OIDC:
        return Check("client", "WARN", "The client ID and secret are proven when the first person signs in.")
    if provider.id == IdentityProviderId.ENTRA:
        form = {"grant_type": "client_credentials", "client_id": config["client_id"], "client_secret": secret,
                "scope": "https://graph.microsoft.com/.default"}
    else:
        form = {"grant_type": "authorization_code", "code": "propdocs-connection-test",
                "client_id": config["client_id"], "client_secret": secret, "redirect_uri": redirect_uri(provider)}
    try:
        with _client() as client:
            response = client.post(token_endpoint, data=form)
        body = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        return Check("client", "FAIL", f"Token endpoint unreachable: {exc}")
    error = str(body.get("error", ""))
    if provider.id == IdentityProviderId.ENTRA and response.status_code == 200:
        return Check("client", "OK", "Client ID and secret accepted by Entra ID.")
    if provider.id == IdentityProviderId.GOOGLE and error == "invalid_grant":
        return Check("client", "OK", "Client ID and secret accepted by Google.")
    detail = str(body.get("error_description") or error or response.status_code).split("\r\n")[0][:200]
    return Check("client", "FAIL", f"Credentials refused: {detail}")


def test_connection(provider: Provider, config: dict, secret: str) -> list[Check]:
    problems = provider.config_problems(config, bool(secret))
    if problems:
        return [Check("config", "FAIL", p) for p in problems]
    if provider.id == IdentityProviderId.SAML:
        from propdocs_api.identity import saml

        return saml.checks(config)
    checks = [Check("config", "OK", "All required settings are present.")]
    try:
        _CACHE.pop(provider.discovery_url(config), None)
        meta = discovery(provider, config)
        checks.append(Check("discovery", "OK", f"OpenID configuration found ({meta['issuer']})."))
    except OidcError as exc:
        hint = " Check the Directory (tenant) ID." if provider.id == IdentityProviderId.ENTRA else ""
        return [*checks, Check("discovery", "FAIL", f"{exc}.{hint}")]
    checks.append(_probe_client(provider, config, secret, meta["token_endpoint"]))
    uri = redirect_uri(provider)
    status = "WARN" if uri.startswith("http://") and "localhost" not in uri and "127.0.0.1" not in uri else "OK"
    checks.append(Check("redirect", status, f"Register this redirect URI with the app: {uri}"
                        + (" (use HTTPS in production)" if status == "WARN" else "")))
    return checks
