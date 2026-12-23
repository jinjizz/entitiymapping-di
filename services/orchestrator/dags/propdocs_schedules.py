"""When the pipelines run, as set in the PropDocs console (Settings, Configuration).

``supervise.py`` writes the file; Airflow reads the DAGs again every half minute, so a change needs no restart. An
Airflow of your own has no such file: set PROPDOCS_PIPELINE_SCHEDULE and PROPDOCS_LEARNING_SCHEDULE there.
"""

import json
import os
from pathlib import Path

LEARNING = {"daily": "@daily", "weekly": "@weekly", "monthly": "@monthly", "off": None}


def _chosen() -> dict:
    try:
        return json.loads(Path(os.environ.get("PROPDOCS_SCHEDULE_FILE", "")).read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def every(minutes: int) -> str | None:
    """Minutes as cron. Uneven values fall to the next even one: cron cannot say "every 7 minutes"."""
    if minutes <= 0:
        return None
    if minutes <= 30:
        return f"*/{next(m for m in (5, 10, 15, 20, 30) if m >= minutes)} * * * *"
    if minutes < 120:
        return "0 * * * *"
    return f"0 */{min(12, minutes // 60)} * * *" if minutes < 24 * 60 else "0 0 * * *"


def pipeline_schedule() -> str | None:
    chosen = _chosen()
    if "pipeline_minutes" in chosen:
        return every(int(chosen["pipeline_minutes"]))
    return os.environ.get("PROPDOCS_PIPELINE_SCHEDULE", "*/15 * * * *")


def learning_schedule() -> str | None:
    chosen = _chosen()
    if chosen.get("learning") in LEARNING:
        return LEARNING[chosen["learning"]]
    return os.environ.get("PROPDOCS_LEARNING_SCHEDULE", "@weekly")
