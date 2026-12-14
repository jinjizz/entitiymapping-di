"""Provider registry: one folder per document repository, one ``SPEC`` per folder.

    providers/
        base.py          the contract every provider implements (probe / list_files / read_bytes)
        standalone.py    runs any provider as its own MCP server
        _http.py         OAuth token cache and helpers for HTTP-based providers
        sharepoint/      Microsoft Graph, app-only               standalone: python -m ...providers.sharepoint
        google_drive/    Drive API, service account              standalone: python -m ...providers.google_drive
        mcp_remote/      any MCP server speaking the contract
        local_folder/    a mounted share
        _template/       copy this to add Box, S3, Dropbox, a DMS...

Adding a provider: copy ``_template/``, add its SPEC below, add its console form to
``propdocs_core.connectors.catalog``. ``tests/test_contracts.py`` fails until all three agree.
"""

from propdocs_connectors.errors import SourceError
from propdocs_connectors.providers import google_drive, local_folder, mcp_remote, sharepoint
from propdocs_connectors.providers.base import (
    Check,
    CheckStatus,
    ProviderFactory,
    ProviderSpec,
    SourceProvider,
    StandaloneSettings,
)
from propdocs_connectors.providers.google_drive import GoogleDriveProvider
from propdocs_connectors.providers.local_folder import FolderProvider, discover_folders
from propdocs_connectors.providers.mcp_remote import RemoteMcpProvider
from propdocs_connectors.providers.sharepoint import SharePointProvider

SPECS: tuple[ProviderSpec, ...] = (sharepoint.SPEC, google_drive.SPEC, mcp_remote.SPEC, local_folder.SPEC)
PROVIDERS: dict[str, ProviderFactory] = {spec.kind: spec.factory for spec in SPECS}


def build_provider(kind: str, config: dict, secret: str) -> SourceProvider:
    factory = PROVIDERS.get(kind)
    if factory is None:
        raise SourceError(f"unknown connector kind {kind}")
    return factory(config, secret)


__all__ = ["PROVIDERS", "SPECS", "Check", "CheckStatus", "FolderProvider", "GoogleDriveProvider", "ProviderFactory",
           "ProviderSpec", "RemoteMcpProvider", "SharePointProvider", "SourceProvider", "StandaloneSettings",
           "build_provider", "discover_folders"]
