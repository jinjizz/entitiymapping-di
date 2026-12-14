"""The directories people can sign in with. Each is plain OpenID Connect; no broker (Keycloak) in between.

A provider is exactly the parts that differ between directories:
* which settings it needs (``FIELDS``) and which of them is the secret;
* its OpenID discovery document (tenant-scoped for Entra, global for Google);
* how a signed-in identity is checked against the organisation (Entra: tenant id ``tid``;
  Google: hosted domain ``hd``), so an account from another organisation is refused even with a valid token;
* how a connection is tested without changing anything.

Adding Okta or Ping is one more ``Provider`` here; sign-in, sessions and Settings stay unchanged.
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


@dataclass(frozen=True)
class Provider:
    id: IdentityProviderId
    name: str
    docs_url: str
    fields: tuple[Field, ...]
    scopes: tuple[str, ...] = ("openid", "email", "profile")
    setup_steps: tuple[str, ...] = field(default_factory=tuple)

    def discovery_url(self, config: dict) -> str:
        if self.id == IdentityProviderId.ENTRA:
            tenant = config.get("tenant_id", "")
            return f"https://login.microsoftonline.com/{tenant}/v2.0/.well-known/openid-configuration"
        return "https://accounts.google.com/.well-known/openid-configuration"

    def config_problems(self, config: dict, has_secret: bool) -> list[str]:
        problems = [f"{f.label} is required" for f in self.fields
                    if not f.optional and not f.secret and not str(config.get(f.key, "")).strip()]
        if not has_secret:
            problems.append("Client secret is required")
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
        else:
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

PROVIDERS: dict[str, Provider] = {p.id: p for p in (ENTRA, GOOGLE)}
