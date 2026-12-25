# Kubernetes

The chart is in `deploy/helm/propdocs`; `values.yaml` explains every setting. It runs PropDocs and nothing else: bring your own
Postgres (14 or newer; tested on 16), object store, OpenSearch 2 and, if you want it, Valkey or Redis. Managed ones are the easy choice.

```mermaid
flowchart LR
  V[Visitors] --> LB[Ingress or Gateway<br/>HTTPS]
  S[Staff] --> LB
  A[AI tools, directory] --> LB
  LB --> W[website<br/>2 to 6] & C[console<br/>2] --> B[backend<br/>2 to 10]
  LB -->|/platform/mcp, /scim/v2| B
  B --> Q[search<br/>2 to 6] & K[connectors<br/>2 to 6]
  E[engine<br/>1 to 8, by waiting work] --> Q & K
  B & E --> PG[(Postgres)] & O[(Object store)] & R[(Cache)]
  Q --> OS[(OpenSearch)]
  K --> D[SharePoint, Drive, shares]
```

## Try it on your computer

```bash
docker compose build && bash deploy/kind/up.sh
```

Three nodes, small stand-ins for the databases, the demo data. Needs docker, kind, kubectl, helm and openssl.
`kind delete cluster --name propdocs` removes it.

## Install

**1. Two database logins.** One owns the tables, one is for daily work and can change neither the schema nor the history:

```bash
psql "$ADMIN_URL" -v owner=propdocs -v service=propdocs_service -v service_password="$(openssl rand -hex 24)" -f deploy/postgres/roles.sql
```

**2. The Secret.** The chart never holds a password.

```bash
kubectl create namespace propdocs
kubectl -n propdocs create secret generic propdocs \
  --from-literal=database-url='postgresql+psycopg://propdocs_service:…@db:5432/propdocs?sslmode=verify-full' \
  --from-literal=owner-database-url='postgresql+psycopg://propdocs:…@db:5432/propdocs?sslmode=verify-full' \
  --from-literal=secret-key="$(openssl rand -hex 32)" --from-literal=service-token="$(openssl rand -hex 32)" \
  --from-literal=s3-access-key=… --from-literal=s3-secret-key=… --from-literal=cache-url='rediss://…'
```

Keep a copy of `secret-key` outside the cluster. With External Secrets or Sealed Secrets, produce the same keys.

**3. Your values,** at least: `existingSecret`, `hosts`, `config` (organisation, S3, OpenSearch), `ingress`, and
`networkPolicy.ingressFrom` (where your ingress controller runs, or nobody gets in).

**4. Install, and let the first person in:**

```bash
helm upgrade --install propdocs deploy/helm/propdocs -n propdocs -f my-values.yaml
kubectl -n propdocs exec deploy/propdocs-backend -- python -m propdocs_api.cli.setup_link
```

Images come from `ghcr.io/jinjizz` once a version has been [released](OPERATIONS.md#release-a-version). Until then, build and
push them to your registry and set `image.registry`.

Your list of buildings: put `buildings.csv` in a ConfigMap (up to 1 MB) and set `bootstrap.enabled` and
`bootstrap.masterListConfigMap`; import a longer one with `propdocs_engine.cli.import_properties`.

## How it scales

| | By | Settings |
|---|---|---|
| backend, search, connectors, website | processor use | `<service>.autoscaling` |
| engine | waiting work, with [KEDA](https://keda.sh): one worker per two pieces of 250 documents | `engine.autoscaling.mode: keda` (or `cpu`, or `none`) |
| size of each pod | a vertical autoscaler that recommends. Do not let it act on what also scales by processor use | `verticalPodAutoscaler` |

Going down is slow on purpose, and safe: a worker told to stop finishes the documents in its hands and gives the rest
back. Count connections before raising a maximum: every pod may open its pool plus overflow, the sum must fit in
Postgres' `max_connections`.

## Restore

```bash
kubectl -n propdocs exec deploy/propdocs-engine -- python -m propdocs_engine.cli.backups list
kubectl -n propdocs exec deploy/propdocs-engine -- sh -c 'python -m propdocs_engine.cli.backups download <name> /tmp/d >&2 && cat /tmp/d' > database.dump
kubectl -n propdocs scale deploy -l app.kubernetes.io/part-of=propdocs --replicas=0
# create an empty database owned by propdocs, then:
pg_restore -d "$ADMIN_URL" --no-owner --role=propdocs --exit-on-error database.dump
helm upgrade propdocs deploy/helm/propdocs -n propdocs -f my-values.yaml
kubectl -n propdocs scale deploy -l app.kubernetes.io/part-of=propdocs --replicas=2
```

The last line matters: an autoscaler leaves alone what was set to zero. Then rebuild search by asking the search service
(`POST /v1/index/rebuild` with the service token), or run the bootstrap job. Documents are in the object store: give its bucket
versioning, and the backup bucket a retention lock.

## What was tried

On a three-node kind cluster, version 1.33, December 25, 2026:

| Test | Result |
|---|---|
| Install from nothing | all 300 demo documents filed about a minute after the images were loaded |
| `helm upgrade` under constant traffic while autoscaling | 26,758 requests, none failed |
| Kill a backend, then switch OpenSearch off, then the cache, under traffic | 11,679 requests, none failed |
| Autoscaling | backend 2 → 4, website 2 → 6 within the minute |
| Network policies | a strange pod reached nothing; the website reached the backend only |
| Daily service login | refused to delete history, create a table or switch row-level security off |
| Backup job, then restore into an empty database | same documents, history and policies |

Two things that surfaced there and are handled: a new pod is refused for a moment while the cluster learns that it is allowed,
so web pods wait until they have reached the backend, and nginx tries a refused connection again.

**Not tried:** a cloud's load balancer, KEDA itself, the vertical autoscaler, a volume with shared folders from a real file
server. **Check your network plugin:** kind's own does not enforce policies on every kernel (it did not on ours; we used
kube-router). Test yours with a pod that should be refused.
