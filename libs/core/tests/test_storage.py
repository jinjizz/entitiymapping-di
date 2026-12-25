"""Object storage: content addressing, idempotent writes, digest verification, and the S3 code path."""

import hashlib
from pathlib import Path

import pytest
from minio.error import S3Error

from propdocs_core.storage import LocalObjectStore, ObjectStoreError, S3ObjectStore, object_key

PDF_BYTES = b"%PDF-1.4\n% propdocs test\n" * 50


def _write(tmp_path: Path, data: bytes = PDF_BYTES) -> tuple[Path, str]:
    path = tmp_path / "doc.pdf"
    path.write_bytes(data)
    return path, hashlib.sha256(data).hexdigest()


def test_object_key_fans_out_and_rejects_bad_digests() -> None:
    digest = "ab" * 32
    assert object_key(digest) == f"documents/ab/ab/{digest}.pdf"
    for bad in ("", "AB" * 32, "zz" * 32, "ab" * 31, "../" + "a" * 61):
        with pytest.raises(ValueError):
            object_key(bad)


def test_local_store_writes_once_and_streams_back(tmp_path: Path) -> None:
    path, digest = _write(tmp_path)
    store = LocalObjectStore(tmp_path / "objects")
    assert not store.exists(digest)
    assert store.put_file(digest, path) is True
    assert store.put_file(digest, path) is False  # same bytes, no second write
    assert store.exists(digest)
    assert b"".join(store.stream(digest)) == PDF_BYTES
    assert not list((tmp_path / "objects").rglob("*.part"))


def test_local_store_refuses_bytes_that_do_not_match_the_key(tmp_path: Path) -> None:
    path, _ = _write(tmp_path)
    store = LocalObjectStore(tmp_path / "objects")
    with pytest.raises(ObjectStoreError, match="digest mismatch"):
        store.put_file("0" * 64, path)
    assert not store.exists("0" * 64)


def test_local_store_missing_object_is_a_key_error(tmp_path: Path) -> None:
    with pytest.raises(KeyError):
        list(LocalObjectStore(tmp_path).stream("1" * 64))


class _Response:
    def __init__(self, data: bytes) -> None:
        self.data, self.closed = data, False

    def stream(self, size: int):
        for i in range(0, len(self.data), size):
            yield self.data[i : i + size]

    def close(self) -> None:
        self.closed = True

    def release_conn(self) -> None:
        pass


class _FakeMinio:
    """The slice of the MinIO client the store uses, backed by a dict."""

    def __init__(self) -> None:
        self.buckets: set[str] = set()
        self.objects: dict[str, bytes] = {}
        self.puts = 0

    @staticmethod
    def _missing(key: str) -> S3Error:
        return S3Error(None, "NoSuchKey", "missing", key, "req", "host")

    def bucket_exists(self, bucket: str) -> bool:
        return bucket in self.buckets

    def make_bucket(self, bucket: str) -> None:
        self.buckets.add(bucket)

    def stat_object(self, bucket: str, key: str) -> object:
        if key not in self.objects:
            raise self._missing(key)
        return object()

    def fput_object(self, bucket: str, key: str, path: str, content_type: str, metadata: dict) -> None:
        self.objects[key] = Path(path).read_bytes()
        self.puts += 1

    def get_object(self, bucket: str, key: str) -> _Response:
        if key not in self.objects:
            raise self._missing(key)
        return _Response(self.objects[key])


def test_s3_store_creates_bucket_dedupes_and_streams(tmp_path: Path) -> None:
    path, digest = _write(tmp_path)
    store = S3ObjectStore("minio:9000", "key", "secret", "docs", secure=False)
    store.client = fake = _FakeMinio()
    assert store.put_file(digest, path) is True
    assert store.put_file(digest, path) is False
    assert fake.buckets == {"docs"} and fake.puts == 1
    assert object_key(digest) in fake.objects
    assert b"".join(store.stream(digest)) == PDF_BYTES
    with pytest.raises(KeyError):
        list(store.stream("2" * 64))
    assert store.health()["ok"] is True


def test_a_store_that_does_not_answer_is_named_as_one(tmp_path: Path) -> None:
    import urllib3
    from minio import Minio

    store = S3ObjectStore("127.0.0.1:1", "a", "b", "bucket", secure=False, region="us-east-1")
    store.client = Minio("127.0.0.1:1", access_key="a", secret_key="b", secure=False, region="us-east-1",
                         http_client=urllib3.PoolManager(retries=False, timeout=1))
    path = tmp_path / "a.pdf"
    path.write_bytes(b"x")
    for ask in (lambda: store.exists("ab" * 32), lambda: store.put_file("ab" * 32, path),
                lambda: next(store.stream("ab" * 32))):
        with pytest.raises(ObjectStoreError):
            ask()
