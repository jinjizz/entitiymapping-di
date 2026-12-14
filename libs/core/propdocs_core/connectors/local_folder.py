"""Local / mounted-share connector. Used by the demo to simulate SharePoint and Drive exports."""

import hashlib
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from propdocs_core.connectors.base import SourceFile
from propdocs_core.constants import SourceKind

SUPPORTED_SUFFIXES = frozenset({".pdf"})
HASH_CHUNK_BYTES = 1 << 20
PDF_MAGIC = b"%PDF-"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(HASH_CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def _is_candidate(path: Path) -> bool:
    """Known suffix, or no suffix at all but PDF magic bytes (exports often lose their extension)."""
    if path.suffix.lower() in SUPPORTED_SUFFIXES:
        return True
    if path.suffix:
        return False
    with path.open("rb") as handle:
        return handle.read(5) == PDF_MAGIC


class LocalFolderConnector:
    kind = SourceKind.LOCAL_FOLDER

    def __init__(self, root: Path) -> None:
        self.root = root

    def list_files(self) -> Iterator[SourceFile]:
        for path in sorted(self.root.rglob("*")):
            if not path.is_file() or not _is_candidate(path):
                continue
            rel = path.relative_to(self.root)
            stat = path.stat()
            yield SourceFile(
                rel_path=rel.as_posix(),
                folder=rel.parent.as_posix() if rel.parent != Path(".") else "",
                file_name=path.name,
                size_bytes=stat.st_size,
                sha256=sha256_of(path),
                modified_at=datetime.fromtimestamp(stat.st_mtime, UTC),
            )

    def local_path(self, rel_path: str) -> Path:
        candidate = (self.root / rel_path).resolve()
        if not candidate.is_relative_to(self.root.resolve()):
            raise ValueError("path escapes source root")
        return candidate
