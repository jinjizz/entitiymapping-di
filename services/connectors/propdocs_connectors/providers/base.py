"""The provider contract: what every document repository must give PropDocs.

Three methods, all read-only:

    probe()               prove the repository is reachable: authenticate, find the site / folder / server
    list_files()          every PDF it holds, with a real sha256 (the engine dedupes and verifies by it)
    read_bytes(rel_path)  the bytes of one file

Each provider lives in its own folder and describes itself with one ``ProviderSpec`` in its ``__init__.py``:

    providers/<name>/
        __init__.py     SPEC = ProviderSpec(...)            what the registry reads
        provider.py     the class that implements the contract
        settings.py     environment settings, when it can run as its own MCP server
        __main__.py     ``python -m propdocs_connectors.providers.<name>`` runs that server
        README.md       what it needs from the vendor (app registration, scopes, sharing)

Nothing outside a provider's folder knows which vendor a file came from.
"""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from pydantic_settings import BaseSettings

from propdocs_core.connectors.base import SourceFile


class CheckStatus(StrEnum):
    OK = "OK"
    WARN = "WARN"
    FAIL = "FAIL"


@dataclass(frozen=True)
class Check:
    """One line of a connection test, as the console shows it."""

    id: str
    status: CheckStatus
    message: str

    @classmethod
    def ok(cls, check_id: str, message: str) -> "Check":
        return cls(check_id, CheckStatus.OK, message)

    @classmethod
    def warn(cls, check_id: str, message: str) -> "Check":
        return cls(check_id, CheckStatus.WARN, message)

    @classmethod
    def fail(cls, check_id: str, message: str) -> "Check":
        return cls(check_id, CheckStatus.FAIL, message)

    def as_dict(self) -> dict:
        return {"id": self.id, "status": str(self.status), "message": self.message}


class SourceProvider(Protocol):
    kind: str

    def probe(self) -> list[Check]:
        """Reach the repository without listing it. Raise SourceError, or return a FAIL check, if it cannot."""
        ...

    def list_files(self) -> Iterator[SourceFile]:
        """Yield every PDF in scope. Each record carries the file's real sha256."""
        ...

    def read_bytes(self, rel_path: str) -> bytes:
        """Return one file's bytes. ``rel_path`` comes from list_files; refuse anything outside the scope."""
        ...


ProviderFactory = Callable[[dict, str], SourceProvider]
"""Builds a provider from the console's settings (``config``) and the decrypted secret ("" when none)."""


class StandaloneSettings(BaseSettings):
    """Base for a provider's own settings when it runs as a standalone MCP server."""

    SOURCE_NAME: str  # the name MCP clients pass as ``source``
    MCP_TOKEN: str = ""  # Bearer token clients must send; empty only for local experiments
    MCP_HOST: str = "127.0.0.1"
    MCP_PORT: int = 8300

    def provider_config(self) -> tuple[dict, str]:
        """The (config, secret) pair the provider's factory takes, built from these settings."""
        raise NotImplementedError


@dataclass(frozen=True)
class ProviderSpec:
    kind: str  # a SourceKind value; also the key of its console form in propdocs_core.connectors.catalog
    title: str
    factory: ProviderFactory
    standalone: type[StandaloneSettings] | None = None  # set when the provider can run as its own MCP server
