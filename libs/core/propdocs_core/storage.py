"""Content-addressed object storage for source documents.

Every PDF is stored once under its sha256 (``documents/ab/cd/<sha256>.pdf``), however many sources hold a
copy and however often it is re-processed. The key never changes for the same bytes, so writes are idempotent
and a stored object can never go stale: a new version of a file is a new key.

``PDR_OBJECT_STORE`` picks the backend:

- ``none``  no object store; readers fall back to the source connector (tests, minimal local runs).
- ``local`` a directory (``PDR_OBJECT_STORE_DIR``), for single-machine deployments.
- ``s3``    any S3-compatible store: MinIO in the Docker stack, or AWS S3, Cloudflare R2, Ceph, etc.
"""

import hashlib
import logging
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from propdocs_core.config import SETTINGS

LOG = logging.getLogger(__name__)
KEY_PREFIX = "documents"
CHUNK_BYTES = 1024 * 1024
PDF_CONTENT_TYPE = "application/pdf"


class ObjectStoreError(RuntimeError):
    """The object store refused an operation or returned bytes that failed verification."""


def object_key(sha256: str) -> str:
    """The storage key for a document's bytes. Two-level fan-out keeps listings fast on any backend."""
    if len(sha256) != 64 or any(c not in "0123456789abcdef" for c in sha256):
        raise ValueError("sha256 must be 64 lowercase hex characters")
    return f"{KEY_PREFIX}/{sha256[:2]}/{sha256[2:4]}/{sha256}.pdf"


def file_sha256(path: Path) -> str:
    """Stream a file through sha256 without loading it into memory."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK_BYTES), b""):
            digest.update(chunk)
    return digest.hexdigest()


class ObjectStore(Protocol):
    """What the engine and the API need from a store. Implementations must be safe to call concurrently."""

    kind: str

    def exists(self, sha256: str) -> bool:
        """True when the object for this digest is stored."""
        ...

    def put_file(self, sha256: str, path: Path) -> bool:
        """Store a file under its digest. Returns False when it was already stored (no bytes sent)."""
        ...

    def stream(self, sha256: str) -> Iterator[bytes]:
        """Yield the stored bytes in chunks. Raises ``KeyError`` when the object is missing."""
        ...

    def health(self) -> dict:
        """A small status dict for the system page: reachable, bucket or root, object count when cheap."""
        ...


def _verify(sha256: str, path: Path) -> None:
    # A connector bug or a truncated download must never be stored under the wrong key.
    actual = file_sha256(path)
    if actual != sha256:
        raise ObjectStoreError(f"digest mismatch for {path.name}: expected {sha256[:12]}, got {actual[:12]}")


class LocalObjectStore:
    """A directory laid out exactly like the bucket, so moving to S3 is a plain copy."""

    kind = "local"

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, sha256: str) -> Path:
        return self.root / object_key(sha256)

    def exists(self, sha256: str) -> bool:
        return self._path(sha256).is_file()

    def put_file(self, sha256: str, path: Path) -> bool:
        target = self._path(sha256)
        if target.is_file():
            return False
        _verify(sha256, path)
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(".part")
        shutil.copyfile(path, partial)
        partial.replace(target)  # atomic rename: readers never see half a file
        return True

    def stream(self, sha256: str) -> Iterator[bytes]:
        target = self._path(sha256)
        if not target.is_file():
            raise KeyError(sha256)
        with target.open("rb") as handle:
            yield from iter(lambda: handle.read(CHUNK_BYTES), b"")

    def health(self) -> dict:
        return {"kind": self.kind, "ok": True, "location": str(self.root)}


class S3ObjectStore:
    """Any S3-compatible store through the MinIO client (works against AWS S3, R2 and MinIO alike)."""

    kind = "s3"

    def __init__(self, endpoint: str, access_key: str, secret_key: str, bucket: str, secure: bool,
                 region: str | None = None) -> None:
        from minio import Minio  # imported lazily: only deployments that use S3 need the client

        self.bucket = bucket
        self.client = Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure, region=region)
        self._bucket_ready = False

    @staticmethod
    @contextmanager
    def _failures_named() -> Iterator[None]:
        """A store that refuses and one that does not answer are the same to the caller: ``ObjectStoreError``."""
        from minio.error import MinioException
        from urllib3.exceptions import HTTPError

        try:
            yield
        except (MinioException, HTTPError) as exc:
            raise ObjectStoreError(str(exc)) from exc

    def _ensure_bucket(self) -> None:
        if self._bucket_ready:
            return
        if not self.client.bucket_exists(self.bucket):
            self.client.make_bucket(self.bucket)
            LOG.info("created bucket %s", self.bucket)
        self._bucket_ready = True

    def exists(self, sha256: str) -> bool:
        from minio.error import S3Error

        with self._failures_named():
            try:
                self.client.stat_object(self.bucket, object_key(sha256))
                return True
            except S3Error as exc:
                if exc.code in ("NoSuchKey", "NoSuchBucket", "NoSuchObject"):
                    return False
                raise

    def put_file(self, sha256: str, path: Path) -> bool:
        with self._failures_named():
            self._ensure_bucket()
            if self.exists(sha256):
                return False
            _verify(sha256, path)
            self.client.fput_object(self.bucket, object_key(sha256), str(path), content_type=PDF_CONTENT_TYPE,
                                    metadata={"sha256": sha256})
        return True

    def stream(self, sha256: str) -> Iterator[bytes]:
        from minio.error import S3Error

        with self._failures_named():
            try:
                response = self.client.get_object(self.bucket, object_key(sha256))
            except S3Error as exc:
                if exc.code in ("NoSuchKey", "NoSuchBucket", "NoSuchObject"):
                    raise KeyError(sha256) from exc
                raise
        try:
            yield from response.stream(CHUNK_BYTES)
        finally:
            response.close()
            response.release_conn()

    def health(self) -> dict:
        try:
            ok = self.client.bucket_exists(self.bucket)
            return {"kind": self.kind, "ok": ok, "location": f"s3://{self.bucket}"}
        except Exception as exc:  # health must report, never raise
            return {"kind": self.kind, "ok": False, "location": f"s3://{self.bucket}", "error": str(exc)[:200]}


def store_identity() -> str:
    """Which store is configured, without its credentials: a new identity means the files are somewhere else."""
    kind = SETTINGS.OBJECT_STORE.lower()
    where = {"s3": f"{SETTINGS.S3_ENDPOINT}/{SETTINGS.S3_BUCKET}", "local": str(SETTINGS.OBJECT_STORE_DIR)}
    return f"{kind}:{where.get(kind, '')}"


def get_object_store() -> ObjectStore | None:
    """The configured store, or None when ``PDR_OBJECT_STORE=none``. Built again only when the settings change."""
    return _build(SETTINGS.OBJECT_STORE.lower(), SETTINGS.OBJECT_STORE_DIR, SETTINGS.S3_ENDPOINT,
                  SETTINGS.S3_ACCESS_KEY, SETTINGS.S3_SECRET_KEY, SETTINGS.S3_BUCKET, SETTINGS.S3_SECURE,
                  SETTINGS.S3_REGION or None)


@lru_cache(maxsize=1)
def _build(kind: str, folder: Path, endpoint: str, access_key: str, secret_key: str, bucket: str, secure: bool,
           region: str | None) -> ObjectStore | None:
    if kind == "none":
        return None
    if kind == "local":
        return LocalObjectStore(folder)
    if kind == "s3":
        return S3ObjectStore(endpoint, access_key, secret_key, bucket, secure, region)
    raise ValueError(f"unknown PDR_OBJECT_STORE {SETTINGS.OBJECT_STORE!r}: use none, local or s3")
