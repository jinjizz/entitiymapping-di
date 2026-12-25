"""SAML 2.0 sign-in, for directories that do not speak OpenID Connect or are not allowed to.

Only what is needed, and strict about it. PropDocs starts every sign-in (an answer nobody asked for is refused), the
assertion must be signed with the directory's certificate, be for this console, be fresh, answer the very request this
browser made, and has never been used before. Signature checks are left to python3-saml and libxmlsec: hand-written XML
signature code is how SAML breaks.
"""

import re
from datetime import UTC, datetime, timedelta
from urllib.parse import urlsplit

from cryptography import x509
from onelogin.saml2.auth import OneLogin_Saml2_Auth
from onelogin.saml2.errors import OneLogin_Saml2_Error, OneLogin_Saml2_ValidationError
from onelogin.saml2.settings import OneLogin_Saml2_Settings

from propdocs_api.identity import second_factor
from propdocs_api.identity.oidc import Check
from propdocs_core import idempotency
from propdocs_core.config import SETTINGS

ACS_PATH = "/api/auth/saml/acs"
METADATA_PATH = "/api/auth/saml/metadata"
EXPIRY_WARNING = timedelta(days=30)
_PEM = re.compile(r"-----BEGIN CERTIFICATE-----(.+?)-----END CERTIFICATE-----", re.S)
_CLAIMS = "http://schemas.xmlsoap.org/ws/2005/05/identity/claims/"
EMAIL_ATTRIBUTES = (f"{_CLAIMS}emailaddress", "urn:oid:0.9.2342.19200300.100.1.3", "email", "mail", "Email")
NAME_ATTRIBUTES = ("http://schemas.microsoft.com/identity/claims/displayname", "urn:oid:2.16.840.1.113730.3.1.241",
                   "displayName", "name")
METHODS_ATTRIBUTE = "http://schemas.microsoft.com/claims/authnmethodsreferences"


class SamlError(RuntimeError):
    """The directory's answer was refused, with a sentence for the person signing in."""


def _address(path: str) -> str:
    return f"{SETTINGS.ADMIN_PUBLIC_URL.rstrip('/')}{path}"


def certificates(text: str) -> list[str]:
    """The base64 bodies of one or more certificates, with or without the BEGIN and END lines."""
    found = _PEM.findall(text) or ([text] if text.strip() else [])
    return ["".join(body.split()) for body in found]


def _settings(config: dict) -> dict:
    sso = {"url": config.get("sso_url", ""), "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect"}
    certs = certificates(config.get("certificate", ""))
    return {
        "strict": True, "debug": False,
        "sp": {"entityId": _address(METADATA_PATH),
               "assertionConsumerService": {"url": _address(ACS_PATH),
                                            "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST"},
               "NameIDFormat": "urn:oasis:names:tc:SAML:1.1:nameid-format:emailAddress"},
        # Several certificates: during a change of certificate the directory signs with either.
        "idp": {"entityId": config.get("idp_entity_id", ""), "singleSignOnService": sso,
                "x509cert": certs[0] if certs else "", "x509certMulti": {"signing": certs}},
        "security": {"wantAssertionsSigned": True, "wantNameId": True, "requestedAuthnContext": False,
                     "rejectDeprecatedAlgorithm": True, "allowRepeatAttributeName": True},
    }


def _auth(config: dict, form: dict | None = None) -> OneLogin_Saml2_Auth:
    """The request as the directory addressed it: the public address, not the one behind the proxy."""
    parts = urlsplit(SETTINGS.ADMIN_PUBLIC_URL)
    request = {"https": "on" if parts.scheme == "https" else "off", "http_host": parts.netloc, "script_name": ACS_PATH,
               "get_data": {}, "post_data": form or {}}
    return OneLogin_Saml2_Auth(request, _settings(config))


def begin(config: dict) -> tuple[str, str]:
    """Where to send the browser, and the id its answer must carry."""
    try:
        auth = _auth(config)
        return auth.login(return_to=_address("/")), auth.get_last_request_id()
    except OneLogin_Saml2_Error as exc:
        raise SamlError("SAML sign-in is not set up completely") from exc


def finish(config: dict, saml_response: str, request_id: str) -> dict:
    """The verified person: email, name, the directory's id for them, and proof of a second factor if given."""
    try:
        auth = _auth(config, {"SAMLResponse": saml_response})
        auth.process_response(request_id=request_id)
    except (OneLogin_Saml2_Error, OneLogin_Saml2_ValidationError, ValueError) as exc:
        raise SamlError(f"the directory's answer could not be read ({exc.__class__.__name__})") from exc
    if auth.get_errors() or not auth.is_authenticated():
        raise SamlError(f"the directory's answer was refused: {auth.get_last_error_reason() or 'not authenticated'}")
    if not idempotency.first_time("saml-assertion", str(auth.get_last_assertion_id())):
        raise SamlError("this sign-in was already used; start again")
    attributes = auth.get_attributes()

    def first(names: tuple[str, ...]) -> str:
        return next((str(attributes[n][0]).strip() for n in names if attributes.get(n)), "")

    wanted = config.get("email_attribute", "").strip()
    email = first((wanted,)) if wanted else first(EMAIL_ATTRIBUTES) or str(auth.get_nameid() or "")
    contexts = [*attributes.get(METHODS_ATTRIBUTE, []), *(auth.get_last_authn_contexts() or [])]
    return {"email": email if "@" in email else "", "name": first(NAME_ATTRIBUTES) or None,
            "sub": str(auth.get_nameid()), "second_factor": second_factor.proof_in_contexts(contexts)}


def metadata() -> str:
    """This console described for the directory: paste its address there, or import the file."""
    settings = OneLogin_Saml2_Settings({**_settings({}), "strict": False}, sp_validation_only=True)
    document = settings.get_sp_metadata()
    return document.decode() if isinstance(document, bytes) else document


def config_problems(config: dict) -> list[str]:
    """What is wrong with the values themselves."""
    problems = []
    if config.get("sso_url") and not config["sso_url"].startswith("https://"):
        problems.append("Sign-in address must start with https://")
    for body in certificates(config.get("certificate", "")):
        try:
            _load(body)
        except ValueError:
            problems.append("Certificate cannot be read; paste the whole text the directory shows")
    return problems


def _load(body: str) -> x509.Certificate:
    return x509.load_pem_x509_certificate(
        f"-----BEGIN CERTIFICATE-----\n{body}\n-----END CERTIFICATE-----\n".encode())


def checks(config: dict) -> list[Check]:
    """What can be known without someone signing in: the certificate and the addresses."""
    found, now = [Check("config", "OK", "All required settings are present.")], datetime.now(UTC)
    ends = max(_load(body).not_valid_after_utc for body in certificates(config["certificate"]))
    if ends <= now:
        found.append(Check("certificate", "FAIL", f"The certificate ended on {ends:%d %B %Y}. Paste the current one."))
    else:
        soon = ends - now < EXPIRY_WARNING
        found.append(Check("certificate", "WARN" if soon else "OK", f"The certificate is valid until {ends:%d %B %Y}."))
    found.append(Check("redirect", "OK", f"In the directory, set the reply address (ACS) to {_address(ACS_PATH)} and "
                                         f"the identifier (entity ID) to {_address(METADATA_PATH)}."))
    return found
