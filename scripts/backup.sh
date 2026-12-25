#!/bin/bash
# A backup of the Docker installation, taken while it runs: the database and every stored document.
#   bash scripts/backup.sh [folder]      default folder: ./backups
# Uses the compose files and environment of COMPOSE_FILE and COMPOSE_ENV_FILES when they are set.
#
# .env is NOT in it. Without PDR_SECRET_KEY the credentials in the database cannot be read, so keep .env in your
# password store; keeping it beside the backup would hand both to whoever finds the folder.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077  # the database holds enquiries from real people

target="${1:-backups}/$(date -u +%Y%m%dT%H%M%SZ)"
partial="$target.partial"
mkdir -p "$partial"
trap 'rm -rf "$partial"' EXIT

docker compose exec -T postgres pg_dump -U propdocs -Fc propdocs > "$partial/database.dump"
# Documents are stored under their own checksum and never change, so copying them while the store runs is safe. The
# database goes first: it can then only name documents that are in the copy.
docker compose cp minio:/data - | gzip -1 > "$partial/documents.tar.gz"

docker compose exec -T postgres pg_restore --list < "$partial/database.dump" > /dev/null
gzip -t "$partial/documents.tar.gz"
(cd "$partial" && sha256sum database.dump documents.tar.gz > SHA256SUMS)
mv "$partial" "$target"
trap - EXIT
du -sh "$target"
