# engine (propdocs_engine)

The entity-resolution worker. Run any number of them: they claim jobs, and parts of large jobs, from Postgres on leases,
and take over from one that dies (`queue.py`, `parts.py`).

| Stage | Where | What it does |
|---|---|---|
| Sync | `pipeline/ingest.py` | new, changed (sha256) and removed files from every source |
| Read | `pdf/` | text with two backends; `ocr.py` for scanned pages; document type |
| Match | `matching/` | whose address (`address_roles`, `role_model`) → `blocking` → `scorer` or `fellegi_sunter` → `router` |
| Finish | `pipeline/resolve.py` | conflicts between documents, lease succession, publication, spot-check sample |
| Learn | `pipeline/train.py` | trains a challenger on reviewers' decisions; it goes live only if it wins |
| Check | `pipeline/quality.py` | the checks that can stop a run |

Also here:

- `benchmark/`: the hard test for matchers. `python -m propdocs_engine.benchmark.run`
- `master_list.py`, `cli/import_properties.py`: load an organisation's own list from CSV
- `seed/`: the deterministic demo corpus, scans included
- `schedule.py`: starts the regular runs and deletes what is past its time; one lock in Postgres, however many workers
- `status_server.py`: `/health/live`, and `/metrics` for Prometheus on `PDR_METRICS_PORT`
- `cli/`: `bootstrap`, `import_properties`, `run_pipeline`, `seed_all`, `reset_demo`, `migrate` (the schema, with the
  owner's login) and `backups` (the daily dump on Kubernetes)

A worker told to stop finishes the documents in its hands and gives the rest back, so adding and removing workers is safe.

Run locally: `python -m propdocs_engine`. Health check: `python -m propdocs_engine.healthcheck`. OCR needs the
`tesseract` program on the path; without it scans wait for a person.
