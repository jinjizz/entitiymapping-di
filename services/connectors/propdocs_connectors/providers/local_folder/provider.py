"""A folder on disk: a mounted SMB / NFS share, or an export of SharePoint or Drive (what the demo runs on)."""

from collections.abc import Iterator
from pathlib import Path

from propdocs_connectors.config import CONNECTOR_SETTINGS
from propdocs_connectors.errors import SourceError
from propdocs_connectors.providers.base import Check
from propdocs_core.connectors.base import SourceFile
from propdocs_core.connectors.local_folder import LocalFolderConnector


class FolderProvider:
    kind = "LOCAL_FOLDER"

    def __init__(self, root: Path) -> None:
        self.root = root
        self._folder = LocalFolderConnector(root)

    @classmethod
    def from_config(cls, config: dict, _secret: str = "") -> "FolderProvider":
        """Console form: ``path`` relative to the mount root. Anything that escapes the root is refused."""
        mount = CONNECTOR_SETTINGS.CONNECTOR_ROOT.resolve()
        path = (mount / config.get("path", "")).resolve()
        if path != mount and mount not in path.parents:
            raise SourceError("folder is outside the connectors mount root")
        if not path.is_dir():
            raise SourceError(f"folder {config.get('path')!r} does not exist under the mount root")
        return cls(path)

    def probe(self) -> list[Check]:
        return [Check.ok("folder", f"Folder is mounted: {self.root.name}.")]

    def list_files(self) -> Iterator[SourceFile]:
        return self._folder.list_files()

    def read_bytes(self, rel_path: str) -> bytes:
        return self._folder.local_path(rel_path).read_bytes()  # local_path rejects path traversal


def discover_folders(mount_root: Path) -> dict[str, FolderProvider]:
    """Built-in sources: every top-level folder under the mount root, named after the folder."""
    if not mount_root.is_dir():
        return {}
    return {child.name: FolderProvider(child) for child in sorted(mount_root.iterdir()) if child.is_dir()}
