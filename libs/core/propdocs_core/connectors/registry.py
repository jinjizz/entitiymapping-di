from pathlib import Path

from propdocs_core.connectors.base import SourceConnector
from propdocs_core.connectors.local_folder import LocalFolderConnector
from propdocs_core.connectors.remote_stubs import GoogleDriveConnector, SharePointGraphConnector
from propdocs_core.constants import SourceKind
from propdocs_core.models import Source


def build_connector(source: Source) -> SourceConnector:
    if source.kind == SourceKind.SHAREPOINT:
        return SharePointGraphConnector()
    if source.kind == SourceKind.GOOGLE_DRIVE:
        return GoogleDriveConnector()
    return LocalFolderConnector(Path(source.root))
