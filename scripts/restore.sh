#!/bin/bash
# Put a backup made by scripts/backup.sh back. REPLACES the database and adds the stored documents.
#   bash scripts/restore.sh backups/20260101T020000Z --replace-everything
# On a new server: put .env there first (the same PDR_SECRET_KEY), then run this. Nothing else needs to run.
set -euo pipefail
cd "$(dirname "$0")/.."
source_dir="${1:?which backup? bash scripts/restore.sh backups/<name> --replace-everything}"
if [ "${2:-}" != "--replace-everything" ]; then
  echo "This replaces the whole database. Add --replace-everything to go on." >&2
  exit 2
fi
(cd "$source_dir" && sha256sum --check --quiet SHA256SUMS)

psql() { docker compose exec -T postgres psql -U propdocs -v ON_ERROR_STOP=1 -q "$@"; }

running=$(docker compose ps --services --status running | grep -vx 'postgres\|minio\|opensearch\|cache' || true)
if [ -n "$running" ]; then docker compose stop $running; fi
docker compose rm -sf cache # it may remember answers from before
docker compose up -d --wait postgres minio

psql -d postgres -c 'DROP DATABASE IF EXISTS propdocs WITH (FORCE)' -c 'CREATE DATABASE propdocs'
# The rules that hide unpublished documents name these roles, and roles live outside the database.
for role in propdocs_public propdocs_app; do
  psql -d postgres -c "DO \$\$ BEGIN CREATE ROLE $role NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END \$\$"
done
docker compose exec -T postgres pg_restore -U propdocs -d propdocs --no-owner --exit-on-error < "$source_dir/database.dump"

docker compose stop minio
gunzip -c "$source_dir/documents.tar.gz" | docker compose cp - minio:/
docker compose up -d --wait minio

# Brings an older backup up to this version, and rebuilds the search index, which is never backed up. With
# PDR_DEMO_DATA=false this also reads the master list again, as every start does.
docker compose run --rm bootstrap
echo "Restored. Start PropDocs again: docker compose up -d"
