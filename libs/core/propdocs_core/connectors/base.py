"""Connector contract. Every repository (SharePoint, Drive, folder) exposes the same two calls."""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class SourceFile:
    rel_path: str
    folder: str
    file_name: str
    size_bytes: int
    sha256: str
    modified_at: datetime


class SourceConnector(Protocol):
    kind: str

    def list_files(self) -> Iterator[SourceFile]:
        """Yield files changed since the stored cursor (full listing for local folders)."""
        ...

    def local_path(self, rel_path: str) -> Path:
        """Return a readable local path for the file (download to cache for remote sources)."""
        ...
