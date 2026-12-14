# engine (propdocs_engine)

The entity-resolution worker. It claims jobs from the `JOBS` table (`FOR UPDATE SKIP LOCKED` on Postgres, so any
number of replicas can run) and runs the pipeline:

1. **Ingest** (`pipeline/ingest.py`): sync every source through its connector; new, changed (sha256) and removed
   files; PDF extraction (`pdf/`) with doc-type classification and lease signals.
2. **Resolve** (`pipeline/resolve.py`): block candidates by code, parcel, alias and ZIP; score (`matching/`); route
   to AUTO_ACCEPTED / NEEDS_REVIEW / CONFLICT / REJECTED; inherit verified duplicates; resolve lease succession.
3. Ask the search service to rebuild the index.

Also here: `seed/` (deterministic demo corpus with hard cases) and `cli/` (`bootstrap`, `seed_all`, `run_pipeline`,
`reset_demo`).

Run locally: `python -m propdocs_engine`. Health check: `python -m propdocs_engine.healthcheck`.
