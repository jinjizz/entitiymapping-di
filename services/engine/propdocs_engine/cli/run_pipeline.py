"""Run CONNECT -> EXTRACT -> RESOLVE -> PUBLISH once.  Usage: python -m propdocs_engine.cli.run_pipeline"""

import time

from propdocs_core.db import session_scope
from propdocs_core.logs import configure_logging
from propdocs_core.search import request_reindex
from propdocs_engine.pipeline.ingest import extract_new, sync_sources
from propdocs_engine.pipeline.resolve import resolve_pending


def main() -> None:
    configure_logging("engine")
    started = time.perf_counter()
    with session_scope() as session:
        seen = sync_sources(session)
        processed, errors = extract_new(session)
        resolved = resolve_pending(session)["resolved"]
    request_reindex()
    print(f"seen={seen} extracted={processed} errors={errors} resolved={resolved} "
          f"in {time.perf_counter() - started:.1f}s")


if __name__ == "__main__":
    main()
