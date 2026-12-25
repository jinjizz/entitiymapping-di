"""Signing in through the company directory: OpenID Connect (Microsoft, Google, any other) and SAML 2.0."""

import secrets

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from propdocs_api.identity import accounts, oidc, saml, second_factor
from propdocs_api.identity.client import limit_sign_in
from propdocs_api.identity.providers import PROVIDERS, Provider
from propdocs_api.identity.session import issue_session, pending_signin, start_signin
from propdocs_api.identity.store import provider_row, provider_secret
from propdocs_api.routes.auth import console, sign_in_failed
from propdocs_core.constants import IdentityProviderId
from propdocs_core.crypto import SecretUnreadableError
from propdocs_core.db import get_session

ROUTER = APIRouter(prefix="/api/auth", tags=["auth"], dependencies=[Depends(limit_sign_in)])


@ROUTER.get("/login/{provider_id}")
def login(provider_id: str, session: Session = Depends(get_session)) -> RedirectResponse:
    """Send the browser to the directory, and remember in the browser what it went for."""
    provider = PROVIDERS.get(provider_id.upper())
    if provider is None:
        raise HTTPException(404, "unknown identity provider")
    row = provider_row(session, provider.id)
    if not row.enabled:
        return sign_in_failed(f"{provider.name} sign-in is not enabled")
    try:
        if provider.id == IdentityProviderId.SAML:
            url, request_id = saml.begin(row.config)
            response = RedirectResponse(url, status_code=303)
            start_signin(response, provider.id, cross_site=True, request_id=request_id)
            return response
        state, nonce = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
        verifier, challenge = oidc.pkce_pair()
        response = RedirectResponse(oidc.authorize_url(provider, row.config, state, nonce, challenge), status_code=303)
        start_signin(response, provider.id, state=state, nonce=nonce, verifier=verifier)
        return response
    except (oidc.OidcError, saml.SamlError) as exc:
        return sign_in_failed(str(exc))


def _come_in(session: Session, request: Request, provider: Provider, config: dict, claims: dict,
             proof: str | None) -> RedirectResponse:
    """The part every directory shares: is this person ours, which account is it, and a session for this browser."""
    email = str(claims.get("email") or "").lower()
    try:
        refusal = provider.organisation_check(config, claims) or (None if email else "directory sent no email")
        if refusal:
            accounts.refuse(session, provider.id, email, refusal)
        user = accounts.admit(session, provider.id, email, claims.get("name"), str(claims.get("oid") or claims["sub"]))
    except accounts.RefusedError as exc:
        return sign_in_failed(str(exc))
    response = RedirectResponse(console("/"), status_code=303)
    issue_session(session, request, response, user, provider.id, proof)
    return response


@ROUTER.get("/callback/{provider_id}")
def callback(provider_id: str, request: Request, code: str = "", state: str = "", error: str = "",
             error_description: str = "", session: Session = Depends(get_session)) -> RedirectResponse:
    """The answer of an OpenID Connect directory."""
    provider, pending = PROVIDERS.get(provider_id.upper()), pending_signin(request)
    if provider is None or pending is None or pending.get("provider") != provider.id or "verifier" not in pending:
        return sign_in_failed("sign-in expired or was started elsewhere; try again")
    if error:
        return sign_in_failed(error_description or error)
    if not secrets.compare_digest(state.encode(), str(pending.get("state", "")).encode()):
        return sign_in_failed("sign-in state did not match")
    row = provider_row(session, provider.id)
    if not row.enabled:
        return sign_in_failed(f"{provider.name} sign-in is not enabled")
    try:
        claims = oidc.exchange_code(provider, row.config, provider_secret(row), code, pending["verifier"],
                                    pending["nonce"])
    except oidc.OidcError as exc:
        return sign_in_failed(str(exc))
    except SecretUnreadableError:
        return sign_in_failed("the stored client secret cannot be read; an administrator must enter it again")
    if provider.id == IdentityProviderId.ENTRA:  # one tenant only, where this is the person's sign-in name
        claims["email"] = claims.get("email") or claims.get("preferred_username")
    return _come_in(session, request, provider, row.config, claims, second_factor.proof_in_claims(claims))


@ROUTER.post("/saml/acs")
def saml_answer(request: Request, SAMLResponse: str = Form(max_length=500_000),  # noqa: N803 - the name SAML gives it
                session: Session = Depends(get_session)) -> RedirectResponse:
    """The answer of a SAML directory, posted by the browser from the directory's own page."""
    provider, pending = PROVIDERS[IdentityProviderId.SAML], pending_signin(request)
    if pending is None or pending.get("provider") != provider.id or not pending.get("request_id"):
        return sign_in_failed("sign-in expired or was started elsewhere; try again")
    row = provider_row(session, provider.id)
    if not row.enabled:
        return sign_in_failed(f"{provider.name} sign-in is not enabled")
    try:
        person = saml.finish(row.config, SAMLResponse, str(pending["request_id"]))
    except saml.SamlError as exc:
        return sign_in_failed(str(exc))
    return _come_in(session, request, provider, row.config, person, person["second_factor"])


@ROUTER.get("/saml/metadata")
def saml_metadata() -> Response:
    """This console as a SAML service provider. Public by design: it holds addresses, no secrets."""
    return Response(saml.metadata(), media_type="application/samlmetadata+xml")
