"""The connection check behind the console's "Test" button. Read-only: it changes nothing in the repository.

    config   every required setting is present
    reach    the provider's own probe (authenticate, find the site / folder / server)
    files    how many PDFs are visible (capped, so a huge library answers fast)
    read     a few files are read and their sha256 verified against the listing
"""

import hashlib
from itertools import islice

import httpx

from propdocs_connectors.errors import SourceError
from propdocs_connectors.providers import Check, CheckStatus, SourceProvider, build_provider
from propdocs_connectors.sources import stored_connection
from propdocs_core.connectors.catalog import config_problems
from propdocs_core.crypto import SecretUnreadableError, decrypt_secret

SAMPLE_FILES = 3
COUNT_CAP = 500


def check_connection(kind: str, config: dict, secret: str) -> dict:
    problems = config_problems(kind, config, bool(secret))
    if problems:
        return _report([Check.fail("config", problem) for problem in problems])
    checks = [Check.ok("config", "All required settings are present.")]
    sample: list[dict] = []
    try:
        provider = build_provider(kind, config, secret)
        checks += provider.probe()
        if not _failed(checks):
            files_check, sample = _list_and_sample(provider)
            checks += files_check
    except (SourceError, httpx.HTTPError, KeyError, OSError) as exc:
        checks.append(Check.fail("connect", str(exc)[:300] or exc.__class__.__name__))
    except Exception as exc:  # noqa: BLE001  (MCP and anyio errors arrive wrapped; show them, never crash)
        checks.append(Check.fail("connect", f"{exc.__class__.__name__}: {str(exc)[:240]}"))
    return _report(checks, sample)


def check_stored(name: str) -> dict:
    """Test a connection saved in the console, with its stored (encrypted) secret."""
    row = stored_connection(name)
    if row is None:
        return _report([Check.fail("config", f"no connection named {name!r}")])
    try:
        secret = decrypt_secret(row.secret_encrypted)
    except SecretUnreadableError as exc:
        return _report([Check.fail("secret", str(exc))])
    return check_connection(row.kind, row.config, secret)


def _list_and_sample(provider: SourceProvider) -> tuple[list[Check], list[dict]]:
    files = list(islice(provider.list_files(), COUNT_CAP))
    if not files:
        return [Check.warn("files", "Connected, but no PDF documents are visible yet.")], []
    more = "+" if len(files) >= COUNT_CAP else ""
    checks = [Check.ok("files", f"{len(files)}{more} PDF documents visible.")]
    sample = []
    for item in files[:SAMPLE_FILES]:
        data = provider.read_bytes(item.rel_path)
        sample.append({"rel_path": item.rel_path, "size_bytes": len(data),
                       "verified": hashlib.sha256(data).hexdigest() == item.sha256})
    verified = all(s["verified"] for s in sample)
    checks.append(Check.ok("read", f"Read {len(sample)} files; sha256 verified.") if verified
                  else Check.fail("read", f"Read {len(sample)} files; sha256 MISMATCH."))
    return checks, sample


def _failed(checks: list[Check]) -> bool:
    return any(c.status is CheckStatus.FAIL for c in checks)


def _report(checks: list[Check], sample: list[dict] | None = None) -> dict:
    return {"ok": not _failed(checks), "checks": [c.as_dict() for c in checks], "sample": sample or []}
