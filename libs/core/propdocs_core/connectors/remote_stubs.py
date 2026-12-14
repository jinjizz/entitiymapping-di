"""Direct (in-process) placeholders for cloud sources.

The working SharePoint and Google Drive adapters live in the connectors service
(``services/connectors/propdocs_connectors/adapters``), which is the only process that holds their credentials;
the engine reads them over MCP. These placeholders exist so a cloud source read in-process fails loudly
instead of silently returning nothing.
"""

from collections.abc import Iterator
from pathlib import Path

from propdocs_core.connectors.base import SourceFile
from propdocs_core.constants import SourceKind


class _NotConfigured:
    kind: str = ""

    def list_files(self) -> Iterator[SourceFile]:
        raise NotImplementedError(f"{self.kind} connector requires tenant credentials")

    def local_path(self, rel_path: str) -> Path:
        raise NotImplementedError(f"{self.kind} connector requires tenant credentials")


class SharePointGraphConnector(_NotConfigured):
    kind = SourceKind.SHAREPOINT


class GoogleDriveConnector(_NotConfigured):
    kind = SourceKind.GOOGLE_DRIVE
