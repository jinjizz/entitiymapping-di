#!/bin/bash
# PropDocs on a three-node Kubernetes cluster on this machine, with the demo data. Needs docker, kind, kubectl, helm
# and openssl.
#   docker compose build && bash deploy/kind/up.sh
#   kind delete cluster --name propdocs            # and it is gone
set -euo pipefail
cd "$(dirname "$0")"
version=$(sed -n 's/^version: //p' ../helm/propdocs/Chart.yaml)
kind get clusters 2>/dev/null | grep -qx propdocs || kind create cluster --name propdocs --config cluster.yaml --wait 90s
k() { kubectl --context kind-propdocs -n propdocs "$@"; }

images=(postgres:16-alpine valkey/valkey:8-alpine opensearchproject/opensearch:2.19.9 traefik:v3.5
  pgsty/minio:RELEASE.2026-08-04T00-00-00Z)
for image in "${images[@]}"; do docker image inspect "$image" > /dev/null 2>&1 || docker pull -q "$image"; done
for name in backend engine search connectors website admin; do images+=("propdocs-$name:$version"); done
for node in $(kind get nodes --name propdocs); do
  # Not `kind load`: it refuses images that Docker stores for several processors.
  docker save "${images[@]}" | docker exec -i "$node" ctr --namespace=k8s.io images import --digests --snapshotter=overlayfs - > /dev/null &
done
wait

kubectl --context kind-propdocs create namespace propdocs --dry-run=client -o yaml | kubectl --context kind-propdocs apply -f - > /dev/null
if ! k get secret propdocs > /dev/null 2>&1; then
  word() { openssl rand -hex 24; }
  owner=$(word) service=$(word)
  k create secret generic propdocs --from-literal=postgres-password="$(word)" \
    --from-literal=owner-password="$owner" --from-literal=service-password="$service" \
    --from-literal=owner-database-url="postgresql+psycopg://propdocs:$owner@postgres:5432/propdocs" \
    --from-literal=database-url="postgresql+psycopg://propdocs_service:$service@postgres:5432/propdocs" \
    --from-literal=secret-key="$(word)" --from-literal=service-token="$(word)" \
    --from-literal=cache-url=redis://valkey:6379/0 \
    --from-literal=s3-access-key=propdocs --from-literal=s3-secret-key="$(word)"
  certificate=$(mktemp -d)
  openssl req -x509 -newkey rsa:2048 -nodes -days 90 -subj "/CN=PropDocs on kind" \
    -addext "subjectAltName=DNS:www.propdocs.localhost,DNS:console.propdocs.localhost,DNS:api.propdocs.localhost" \
    -keyout "$certificate/key.pem" -out "$certificate/cert.pem" 2> /dev/null
  k create secret tls propdocs-tls --cert="$certificate/cert.pem" --key="$certificate/key.pem"
  rm -r "$certificate"
fi
k apply -f dependencies.yaml > /dev/null
k rollout status deploy/postgres deploy/minio deploy/valkey deploy/opensearch deploy/traefik --timeout=180s

secret() { k get secret propdocs -o "jsonpath={.data.$1}" | base64 -d; }
sql() { k exec -i deploy/postgres -- psql -U postgres -v ON_ERROR_STOP=1 -q "$@"; }
sql -v password="$(secret owner-password)" <<'SQL'
SELECT 'CREATE ROLE propdocs LOGIN' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'propdocs') \gexec
ALTER ROLE propdocs PASSWORD :'password';
SELECT 'CREATE DATABASE propdocs OWNER propdocs' WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'propdocs') \gexec
SQL
sql -d propdocs -v owner=propdocs -v service=propdocs_service -v service_password="$(secret service-password)" < ../postgres/roles.sql

helm --kube-context kind-propdocs upgrade --install propdocs ../helm/propdocs -n propdocs -f values.yaml --timeout 10m "$@"
k rollout status deploy -l app.kubernetes.io/part-of=propdocs --timeout=180s
echo "https://console.propdocs.localhost  (this machine only; the certificate is home-made). First sign-in:"
k exec deploy/propdocs-backend -- python -m propdocs_api.cli.setup_link
