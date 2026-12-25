"""Container health check: exit 0 if the worker heart-beat recently. `python -m propdocs_engine.healthcheck`"""

import sys

from propdocs_engine.worker import alive

if __name__ == "__main__":
    sys.exit(0 if alive() else 1)
