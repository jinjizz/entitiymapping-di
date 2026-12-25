"""The directories people can sign in with: OpenID Connect or SAML 2.0, no broker (Keycloak) in between.

A provider is exactly the parts that differ between directories:
* which settings it needs (``FIELDS``) and which of them is the secret;
* its OpenID discovery document (tenant-scoped for Entra, global for Google);
* how a signed-in identity is checked against the organisation (Entra: tenant id ``tid``;
  Google: hosted domain ``hd``), so an account from another organisation is refused even with a valid token;
* how a connection is tested without changing anything.

Okta, Auth0, Ping and Keycloak come in through the general OpenID Connect or SAML provider.
"""

import re
from dataclasses import dataclass, field

from propdocs_core.constants import IdentityProviderId

GUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    help: str
    placeholder: str = ""
    secret: bool = False
    optional: bool = False
    multiline: bool = False


@dataclass(frozen=True)
class Provider:
    id: IdentityProviderId
    name: str
    docs_url: str
    fields: tuple[Field, ...]
    scopes: tuple[str, ...] = ("openid", "email", "profile")
    setup_steps: tuple[str, ...] = field(default_factory=tuple)

    def discovery_url(self, config: dict) -> str:
        if self.id == IdentityProviderId.OIDC:
            return f"{config.get('issuer', '').rstrip('/')}/.well-known/openid-configuration"
        if self.id == IdentityProviderId.ENTRA:
            tenant = config.get("tenant_id", "")
            return f"https://login.microsoftonline.com/{tenant}/v2.0/.well-known/openid-configuration"
        return "https://accounts.google.com/.well-known/openid-configuration"

    def config_problems(self, config: dict, has_secret: bool) -> list[str]:
        problems = [f"{f.label} is required" for f in self.fields
                    if not f.optional and not f.secret and not str(config.get(f.key, "")).strip()]
        if not has_secret and any(f.secret for f in self.fields):
            problems.append("Client secret is required")
        if self.id == IdentityProviderId.OIDC and config.get("issuer") and not config["issuer"].startswith("https://"):
            problems.append("Issuer must start with https://")
        if self.id == IdentityProviderId.SAML:
            from propdocs_api.identity import saml

            problems += saml.config_problems(config)
        if self.id == IdentityProviderId.ENTRA and config.get("tenant_id") and not GUID.match(config["tenant_id"]):
            problems.append("Directory (tenant) ID must be a GUID")
        if self.id == IdentityProviderId.ENTRA and config.get("client_id") and not GUID.match(config["client_id"]):
            problems.append("Application (client) ID must be a GUID")
        if self.id == IdentityProviderId.GOOGLE and config.get("client_id") and not str(
                config["client_id"]).endswith(".apps.googleusercontent.com"):
            problems.append("Client ID must end with .apps.googleusercontent.com")
        return problems

    def organisation_check(self, config: dict, claims: dict) -> str | None:
        """Why this identity may not sign in, or None if it belongs to the configured organisation."""
        email = str(claims.get("email") or claims.get("preferred_username") or "").lower()
        if self.id == IdentityProviderId.ENTRA:
            if claims.get("tid", "").lower() != str(config.get("tenant_id", "")).lower():
                return "account belongs to another Entra tenant"
        elif self.id == IdentityProviderId.OIDC:
            if claims.get("email_verified") is False:
                return "email address is not verified"
        elif self.id == IdentityProviderId.GOOGLE:
            domain = str(config.get("hosted_domain", "")).lower()
            if claims.get("hd", "").lower() != domain:
                return f"account is not in the {domain} Google Workspace"
            if not claims.get("email_verified", False):
                return "email address is not verified"
        allowed = [d.strip().lower() for d in str(config.get("allowed_domains", "")).split(",") if d.strip()]
        if allowed and email.rsplit("@", 1)[-1] not in allowed:
            return "email domain is not on the allowed list"
        return None


ENTRA = Provider(
    id=IdentityProviderId.ENTRA,
    name="Microsoft Entra ID",
    docs_url="https://learn.microsoft.com/entra/identity-platform/quickstart-register-app",
    fields=(
        Field("tenant_id", "Directory (tenant) ID", "Entra admin center → Overview.",
              "00000000-0000-0000-0000-000000000000"),
        Field("client_id", "Application (client) ID", "App registrations → your app → Overview.",
              "00000000-0000-0000-0000-000000000000"),
        Field("client_secret", "Client secret", "Certificates & secrets → New client secret (the Value).",
              secret=True),
        Field("allowed_domains", "Allowed email domains", "Optional, comma separated. Empty = whole tenant.",
              "northgate.example", optional=True),
    ),
    setup_steps=(
        "Entra admin center → App registrations → New registration (single tenant).",
        "Authentication → add a Web redirect URI: the one shown above.",
        "Certificates & secrets → New client secret; copy the Value.",
        "Paste tenant ID, client ID and secret here, then Test connection.",
    ),
)

GOOGLE = Provider(
    id=IdentityProviderId.GOOGLE,
    name="Google Workspace",
    docs_url="https://developers.google.com/identity/openid-connect/openid-connect",
    fields=(
        Field("hosted_domain", "Workspace domain", "Only accounts in this Workspace can sign in.",
              "northgate.example"),
        Field("client_id", "OAuth client ID", "Google Cloud console → APIs & Services → Credentials.",
              "1234-abc.apps.googleusercontent.com"),
        Field("client_secret", "OAuth client secret", "Shown when the OAuth client is created.", secret=True),
        Field("allowed_domains", "Allowed email domains", "Optional, comma separated, for secondary domains.",
              optional=True),
    ),
    setup_steps=(
        "Google Cloud console → OAuth consent screen → Internal.",
        "Credentials → Create OAuth client ID → Web application.",
        "Add the authorised redirect URI shown above.",
        "Paste domain, client ID and secret here, then Test connection.",
    ),
)

DOMAINS_HELP = "Comma separated. Only people with an address in one of these may sign in."

OIDC = Provider(
    id=IdentityProviderId.OIDC,
    name="Single sign-on",
    docs_url="https://openid.net/specs/openid-connect-core-1_0.html",
    fields=(
        Field("issuer", "Issuer", "The directory's address, as its documentation names it.",
              "https://northgate.okta.com"),
        Field("client_id", "Client ID", "Of the web application you registered for PropDocs."),
        Field("client_secret", "Client secret", "Shown when the application is created.", secret=True),
        Field("allowed_domains", "Allowed email domains", DOMAINS_HELP, "northgate.example"),
    ),
    setup_steps=(
        "In Okta, Auth0, Ping or Keycloak, create a web application for OpenID Connect.",
        "Use the authorization code flow, and add the redirect URI shown above.",
        "Assign the people or groups who may use PropDocs.",
        "Paste issuer, client ID and secret here, then Test connection.",
    ),
)

SAML = Provider(
    id=IdentityProviderId.SAML,
    name="Company sign-in (SAML)",
    docs_url="https://learn.microsoft.com/entra/identity/enterprise-apps/add-application-portal-setup-sso",
    fields=(
        Field("idp_entity_id", "Directory identifier (entity ID)", "From the directory's SAML settings.",
              "http://www.okta.com/exk1abcd"),
        Field("sso_url", "Sign-in address", "Where the directory takes sign-ins (HTTP-Redirect).",
              "https://northgate.okta.com/app/propdocs/sso/saml"),
        Field("certificate", "Signing certificate", "The whole text. While the directory changes certificates, paste "
              "the old and the new one.", "-----BEGIN CERTIFICATE-----", multiline=True),
        Field("allowed_domains", "Allowed email domains", DOMAINS_HELP, "northgate.example"),
        Field("email_attribute", "Attribute with the email", "Only when the directory uses an unusual name.",
              optional=True),
    ),
    setup_steps=(
        "In the directory, create a SAML application for PropDocs.",
        "Reply address (ACS): the one shown above. Identifier (entity ID): the same address, ending in "
        "/api/auth/saml/metadata.",
        "Send the email address as the name ID, and sign the assertion.",
        "Paste the identifier, sign-in address and certificate here, then Test connection.",
    ),
)

PROVIDERS: dict[str, Provider] = {p.id: p for p in (ENTRA, GOOGLE, OIDC, SAML)}
