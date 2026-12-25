# Operations

Running PropDocs every day. Kubernetes has [its own page](KUBERNETES.md); when something looks wrong to a user, start with
[HANDOFF.md](HANDOFF.md#when-something-goes-wrong).

## Docker, with HTTPS

Point three names at the server and open ports 80 and 443. Certificates come by themselves.

```bash
python scripts/new_env.py https://console.example.com --website https://www.example.com --api https://api.example.com
docker compose -f docker-compose.yml -f docker-compose.tls.yml up -d --build
docker compose exec backend python -m propdocs_api.cli.setup_link
```

Inside a company network without public names, add `PROPDOCS_TLS=internal` to `.env`: certificates then come from a private
authority, whose root your computers must trust. With your own proxy in front instead, leave the second file out and set
`PDR_TRUSTED_PROXY_HOPS` to the number of proxies including our nginx.

## Alive and ready

| Address | Says |
|---|---|
| `/api/health/live` (backend), `/health/live` (others) | the process answers. Restart it when not |
| `/api/health/ready` | it can do its work: the database answers. Send no traffic when not |
| `/metrics` on every service | Prometheus. Never reachable from the website, the console or the API address |

## Alerts

`deploy/helm/propdocs/files/alerts.yaml`, for any Prometheus. The chart installs them with `monitoring.rules`.

| Alert | What to do |
|---|---|
| PropDocsPublishedWithoutApproval | Stop: something went around the publishing rule. Hide the documents (Home names them), read Activity, then find how |
| PropDocsDatabaseDown | The database or its connections. *Too many connections*: pods × (pool + overflow) is over its limit |
| PropDocsNoWorker | Nothing is filed. Look at the engine's log |
| PropDocsQueueStuck | Workers are busy or hang. Add workers; a dead one is replaced after 90 seconds by itself |
| PropDocsJobsFailing | Runs says why, in words |
| PropDocsErrors, PropDocsSlow | Find one failing request in the log and follow its `request_id` through the services |
| PropDocsSourceNotRead | Test the source under Sources; usually an expired permission |
| PropDocsCacheDown | Slower, and request limits count per server. Not dangerous |

## Back up and restore

**Docker:**

```bash
bash scripts/backup.sh                                                # into ./backups, while everything runs
bash scripts/restore.sh backups/20260101T020000Z --replace-everything # on this server or a new one
```

Run the first every night, and copy `backups/` to another machine. **`.env` is not in it**: keep that in your password store.
Without `PDR_SECRET_KEY` the stored passwords cannot be read. A restore of the demo (300 documents) took 20 seconds.

**Kubernetes:** a daily dump goes to its own bucket. See [Restore](KUBERNETES.md#restore).

Try a restore before you need one, and again twice a year.

## Upgrade

1. Back up. 2. `git pull`, or the new chart version. 3. `docker compose up -d --build`, or `helm upgrade`.

The schema changes first and only adds, so the old version keeps working meanwhile. To go back, install the old version; the
added columns do not disturb it.

## Updates from Dependabot

Once a week Dependabot opens a pull request per kind of dependency (`.github/dependabot.yml`). It cannot change `main` by itself.
The owner applies them as own commits instead of pressing *Merge*, which would put a robot in the history:

1. Look at the pull request: are its checks green, and is it a big jump?
2. Make the same change, **everywhere the version stands**. Dependabot misses some: OpenSearch is also in `deploy/kind` and
   `checks.yml`, and Node is in the Dockerfiles, `checks.yml` and `security.yml`.
3. Run the three checks, commit, push. The pull request closes itself or can be closed.

Python packages are ours to update: change the service's `pyproject.toml`, then `python scripts/lock.py`. New major versions of
Postgres, OpenSearch and Valkey are planned with a backup, never waved through.

## Change the encryption key

1. In `.env` (or the Secret), put the present key in `PDR_SECRET_KEY_PREVIOUS` and a new one in `PDR_SECRET_KEY`. Restart.
2. `docker compose exec backend python -m propdocs_api.cli.rotate_secrets`; `--check` only looks.
3. Remove `PDR_SECRET_KEY_PREVIOUS`. Restart.

## More load

| You see | Do |
|---|---|
| A long queue of documents | more engine workers: `docker compose up -d --scale engine=4`. They share one run |
| A slow website | is the cache up, is search up? Then more backends |
| Many backends | watch connections; above a few hundred use PgBouncer in transaction mode, with `PDR_DB_PREPARED_STATEMENTS=false` and `PDR_DB_STATEMENT_TIMEOUT_MS=0` |
| Visitors behind one address get *too many requests* | `PDR_PUBLIC_REQUESTS_PER_MINUTE` (600). First check `PDR_TRUSTED_PROXY_HOPS`: if it is wrong, everyone looks like one visitor |

## What is deleted by itself

Read log of the connectors after 90 days, runs after a year (`PDR_KEEP_CONNECTOR_CALLS_DAYS`, `PDR_KEEP_RUNS_DAYS`),
ended sessions and used idempotency keys daily, closed enquiries only when you say after how many days. Never: documents,
decisions, history.

## Release a version

1. Put the new version in `Chart.yaml` (twice) and in the image names of `docker-compose.yml`, and push to `main`.
2. Rehearse: GitHub → Actions → Release → *Run workflow*. It builds all seven images for Intel and ARM and scans them, without
   publishing anything.
3. When that is green:

```bash
git tag -a v2.0.0 -m "PropDocs 2.0.0" && git push origin v2.0.0
```

Or on GitHub: Releases → *Draft a new release*, type the tag, choose `main`, publish. A cloud coding session cannot push tags.

Images and chart are published only when all seven pass. A serious weakness that has a fix stops the release: usually the base
image has a newer version, or something in it is not needed and can be removed in the Dockerfile. Do not add an exception for it.
