"""Database dumps in the object store: what is kept, what is forgotten, and that a damaged one is refused."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from propdocs_engine.cli import backups


class Bucket:
    """The few calls of a MinIO client that backups use, over a dictionary."""

    def __init__(self) -> None:
        self.objects: dict[str, SimpleNamespace] = {}
        self.made = False

    def bucket_exists(self, _bucket: str) -> bool:
        return self.made

    def make_bucket(self, _bucket: str) -> None:
        self.made = True

    def add(self, name: str, days_old: int, content: bytes = b"", metadata: dict | None = None) -> None:
        self.objects[name] = SimpleNamespace(
            object_name=name, size=len(content), content=content,
            metadata={f"x-amz-meta-{k}": v for k, v in (metadata or {}).items()},
            last_modified=datetime.now(UTC) - timedelta(days=days_old))

    def fput_object(self, _bucket: str, name: str, path: str, metadata: dict) -> None:
        self.add(name, 0, Path(path).read_bytes(), metadata)

    def fget_object(self, _bucket: str, name: str, path: str) -> None:
        Path(path).write_bytes(self.objects[name].content)

    def stat_object(self, _bucket: str, name: str) -> SimpleNamespace:
        return self.objects[name]

    def list_objects(self, _bucket: str, prefix: str) -> list:
        return [o for name, o in self.objects.items() if name.startswith(prefix)]

    def remove_object(self, _bucket: str, name: str) -> None:
        del self.objects[name]


def test_a_dump_comes_back_as_it_was_and_a_damaged_one_does_not(tmp_path: Path) -> None:
    bucket, dump, back = Bucket(), tmp_path / "database.dump", tmp_path / "back.dump"
    dump.write_bytes(b"PGDMP")
    name = backups.upload(bucket, dump, keep_days=30)
    backups.download(bucket, name, back)
    assert back.read_bytes() == b"PGDMP"
    bucket.objects[backups.FOLDER + name].content = b"PGDM?"
    with pytest.raises(SystemExit, match="damaged"):
        backups.download(bucket, name, back)
    assert not back.exists()


def test_old_dumps_go_but_never_the_last_ones(tmp_path: Path) -> None:
    dump = tmp_path / "database.dump"
    dump.write_bytes(b"x")
    bucket = Bucket()
    for days in range(1, 41):  # one a day
        bucket.add(f"{backups.FOLDER}2020{100 - days:04}.dump", days)
    backups.upload(bucket, dump, keep_days=30)
    assert len(bucket.objects) == 30  # today's and 29 days: the 30th is just past its time
    stopped = Bucket()  # nothing was stored for a year, then one: the old ones are still the only history there is
    for number in range(9):
        stopped.add(f"{backups.FOLDER}2020{number}.dump", 365)
    backups.upload(stopped, dump, keep_days=30)
    assert len(stopped.objects) == backups.ALWAYS_KEPT
