"""Container health check: exit 0 if the worker heart-beat recently. `python -m propdocs_engine.healthcheck`"""

import sys
import time

from propdocs_core.config import SETTINGS
from propdocs_engine.worker import LIVENESS_FILE

if __name__ == "__main__":
    try:
        age = time.time() - float(LIVENESS_FILE.read_text())
    except (OSError, ValueError):
        sys.exit(1)
    # The heartbeat runs on its own thread, so a long job is no excuse; allow a few missed beats.
    sys.exit(0 if age < SETTINGS.ENGINE_HEARTBEAT_STALE_SECONDS * 4 else 1)
