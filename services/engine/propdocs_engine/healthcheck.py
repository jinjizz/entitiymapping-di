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
    # A long job blocks the loop, so allow generous slack beyond the console's staleness window.
    sys.exit(0 if age < SETTINGS.ENGINE_HEARTBEAT_STALE_SECONDS * 20 else 1)
