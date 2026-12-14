"""A folder mounted into the connectors service: an SMB / NFS share, or an export of SharePoint or Drive."""

from propdocs_connectors.providers.base import ProviderSpec
from propdocs_connectors.providers.local_folder.provider import FolderProvider, discover_folders
from propdocs_core.constants import SourceKind

SPEC = ProviderSpec(kind=SourceKind.LOCAL_FOLDER, title="Network share", factory=FolderProvider.from_config)

__all__ = ["SPEC", "FolderProvider", "discover_folders"]
