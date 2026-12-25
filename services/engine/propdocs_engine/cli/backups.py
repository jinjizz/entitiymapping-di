"""Keep database dumps in the object store, in a bucket of their own.

    python -m propdocs_engine.cli.backups upload /backup/database.dump --keep-days 30
    python -m propdocs_engine.cli.backups list
    python -m propdocs_engine.cli.backups download 20260101T021700Z.dump /restore/database.dump

Give the bucket versioning or a retention lock, so that whoever gets hold of these keys cannot destroy the past."""

import argparse
import logging
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from minio import Minio

from propdocs_core.config import SETTINGS
from propdocs_core.logs import configure_logging
from propdocs_core.storage import file_sha256

LOG = logging.getLogger("backups")
BUCKET = os.environ.get("PDR_BACKUP_BUCKET", "propdocs-backups")
FOLDER = "database/"
ALWAYS_KEPT = 7  # however old: when backups stop being made, the last ones must not expire


def store() -> Minio:
    """The object store the documents are in."""
    return Minio(SETTINGS.S3_ENDPOINT, access_key=SETTINGS.S3_ACCESS_KEY, secret_key=SETTINGS.S3_SECRET_KEY,
                 secure=SETTINGS.S3_SECURE, region=SETTINGS.S3_REGION or None)


def kept(client: Minio) -> list:
    """Every dump, newest first."""
    return sorted(client.list_objects(BUCKET, prefix=FOLDER), key=lambda o: o.object_name, reverse=True)


def upload(client: Minio, path: Path, keep_days: int) -> str:
    """Store a dump under the time it was made, then forget the ones past their time. Returns its name."""
    if not client.bucket_exists(BUCKET):
        client.make_bucket(BUCKET)
    name = f"{datetime.now(UTC):%Y%m%dT%H%M%SZ}.dump"
    client.fput_object(BUCKET, FOLDER + name, str(path), metadata={"sha256": file_sha256(path)})
    LOG.info("stored %s (%s bytes)", name, path.stat().st_size)
    limit = datetime.now(UTC) - timedelta(days=keep_days)
    for old in kept(client)[ALWAYS_KEPT:]:
        if old.last_modified < limit:
            client.remove_object(BUCKET, old.object_name)
            LOG.info("removed %s, older than %s days", old.object_name, keep_days)
    return name


def download(client: Minio, name: str, path: Path) -> None:
    """Fetch a dump and check that it is the one that was stored."""
    client.fget_object(BUCKET, FOLDER + name, str(path))
    expected = client.stat_object(BUCKET, FOLDER + name).metadata.get("x-amz-meta-sha256")
    if expected != file_sha256(path):
        path.unlink()
        raise SystemExit(f"{name} is damaged: its checksum does not match")


def main(arguments: list[str] | None = None) -> int:
    """Run one command. Returns an exit code."""
    parser = argparse.ArgumentParser(prog="propdocs_engine.cli.backups")
    commands = parser.add_subparsers(dest="command", required=True)
    up = commands.add_parser("upload")
    up.add_argument("file", type=Path)
    up.add_argument("--keep-days", type=int, default=30)
    commands.add_parser("list")
    down = commands.add_parser("download")
    down.add_argument("name")
    down.add_argument("file", type=Path)
    asked = parser.parse_args(arguments)
    configure_logging("backups")
    client = store()
    if asked.command == "upload":
        upload(client, asked.file, asked.keep_days)
    elif asked.command == "download":
        download(client, asked.name, asked.file)
    else:
        for entry in kept(client):
            print(f"{entry.object_name.removeprefix(FOLDER)}  {entry.size:>12,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
