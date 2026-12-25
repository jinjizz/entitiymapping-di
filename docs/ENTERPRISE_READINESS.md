# Enterprise readiness: what was missing, what is there now

A review of the whole platform against what a security team, a platform team and an auditor ask for, done in December 2026
(version 2.0.0). "Proof" is something you can run. What is still open is at the end, and in [HANDOFF.md](HANDOFF.md).

## Identity

| Before | Now | Proof |
|---|---|---|
| The session cookie carried the role: someone deactivated kept access for hours, and signing out changed nothing on the server | Sessions are rows. Signing out, deactivating or changing a role works at the next click; idle sessions end | `tests/integration/test_sessions.py` |
| No second factor | An authenticator app with recovery codes, or the one your directory already checked. Nobody, administrators or everyone | same |
| Microsoft and Google only | Also SAML 2.0 and any OpenID Connect directory (Okta, Auth0, Keycloak, Ping) | `test_saml.py`, signed answers made by a test directory |
| People had to be removed by hand | SCIM 2.0: the directory adds and deactivates people. Roles are decided in PropDocs | `test_sessions.py` |
| Access keys lived for ever | Every key ends (90 days by default, a year at most) and does one thing | same |
| Cross-site requests stopped only by the cookie's `SameSite` | Also refused by origin | same |

## Data

| Before | Now | Proof |
|---|---|---|
| Only our own code kept unpublished documents off the website | Postgres row-level security does too: the website's role cannot see them, whatever the code asks | `test_data_tier.py`, on Postgres |
| The history could be edited by anyone with the database login | It can only be added to. Services use a login that owns nothing | same |
| A decision and its effect on the website were two transactions | One, with the row locked | same |
| Changing the encryption key destroyed every stored password | Two keys during the change, then one command | same |
| No backup, no restore | Both, for Docker and Kubernetes; the restore is tested by destroying everything first | `scripts/backup.sh`, `restore.sh`; the Docker check |

## Network

| Before | Now | Proof |
|---|---|---|
| No HTTPS | An edge with automatic certificates for Docker; Ingress or Gateway API on Kubernetes | `docker-compose.tls.yml`, `deploy/helm/propdocs` |
| Search and connectors answered anyone who could reach them | A shared token, and network policies | `test_service_auth.py`; [KUBERNETES.md](KUBERNETES.md#what-was-tried) |
| No content security policy, no HSTS | Both, on both sites | response headers |
| Containers as root with a writable disk | No root, no capabilities, read-only | `docker-compose.yml`, `deploy/helm/propdocs` |

## Scale

| Before | Now | Proof |
|---|---|---|
| One process's memory held the request limits; nothing was cached | A shared cache (Valkey), optional: without it everything still works | `test_public_edge.py` |
| Pressing twice, or a retry on a bad connection, did things twice | Idempotency keys on every request that creates something | same |
| Every worker had its own timer | One schedule, however many workers | `test_schedule.py` |
| Rebuilding the search index took search away | Built beside the old one, then switched | `test_search_index.py` |
| Docker Compose only | A Helm chart: autoscaling by load and by waiting work, disruption budgets, spreading over zones | [KUBERNETES.md](KUBERNETES.md) |
| Never measured with volume | [Numbers](#numbers), with the script that makes them | `scripts/load/` |

## Operations and supply chain

| Before | Now | Proof |
|---|---|---|
| "Healthy" did not ask the database | Separate answers for *alive* and *ready* | `test_public_edge.py` |
| No metrics, no alerts, no way to follow a request | Prometheus metrics, nine alerts, a request id through every service | `tests/deploy_alerts.yaml` |
| Seven known weaknesses in the web framework, more in the cryptography and token libraries | None known on December 25, 2026, except one in a function PropDocs does not call | [the commands](OPERATIONS.md#keep-it-up-to-date) |
| Indirect Python packages at whatever version was newest | Locked | `constraints.txt` |
| Images full of tools they do not need | Only what they run, with the system's latest fixes; seven images without a serious weakness that has a fix | the Dockerfiles |

## Numbers

One machine with four cores that also ran the database, the search engine **and** the visitors; two backend processes.
100,000 buildings, 200,000 documents, eight visitors who never pause, 20 seconds. Read them as "this shape works", not as a
promise for your hardware.

| | Answers per second | Half within | 95% within | Failed |
|---|---|---|---|---|
| Normal: search engine and cache | 320 | 21 ms | 71 ms | 0 |
| Neither (both down) | 18 | 567 ms | 946 ms | 0 |

Rebuilding the search index for 98,000 buildings: 5 seconds. Row-level security adds about 10 ms to a query that looks at
every public document. Without the search engine the website works but is slow: treat *search is down* as urgent
on a large installation.

Again on your own: `scripts/load/fill.sql` into an empty database, then `python scripts/load/run.py <website>`.

## Still open

- **Not proven against the real thing:** a live Microsoft, Google, Okta or SCIM directory; a cloud's load balancer; KEDA
  running (its object was checked against KEDA's own definition).
- **Watching for new weaknesses is manual**, by the owner's choice: no bot and no scheduled scan.
- **An outside penetration test.** Nothing here replaces one.
- **One organisation per installation**, by [decision](DECISIONS.md#12-one-organisation-per-installation).
- **Several regions.** One region with several zones is what the chart does.
