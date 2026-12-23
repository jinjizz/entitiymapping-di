"""A small client for Airflow's REST API: signed in when Airflow has a password, and never in the way when it is down.

Airflow keeps the schedule. The history on the Runs page comes from our own database, so a slow or stopped Airflow
costs the console nothing but the "next run" line.
"""

import logging
import time
from typing import Any

import httpx

from propdocs_core.config import SETTINGS

LOG = logging.getLogger(__name__)
TIMEOUT_SECONDS = 4
STATES_TTL_SECONDS = 3  # several open consoles poll at once; Airflow is asked once
RECENT_RUNS = 25


class AirflowError(RuntimeError):
    """Airflow did not answer, or said no. The message is safe to show to an administrator."""


_token: str | None = None
_states: dict[str, tuple[float, list[dict]]] = {}


def is_scheduler() -> bool:
    """Whether Airflow, and not the engine's own timer, starts the runs in this installation."""
    return SETTINGS.SCHEDULER == "airflow" and bool(SETTINGS.AIRFLOW_URL)


def _sign_in() -> str | None:
    """A bearer token, or None when Airflow is open (the local demo)."""
    if not SETTINGS.AIRFLOW_PASSWORD:
        return None
    response = httpx.post(f"{SETTINGS.AIRFLOW_URL}/auth/token", timeout=TIMEOUT_SECONDS,
                          json={"username": SETTINGS.AIRFLOW_USER, "password": SETTINGS.AIRFLOW_PASSWORD})
    if response.status_code in (400, 401, 403):
        raise AirflowError("Airflow does not accept the password yet. A new one takes up to half a minute; if this "
                           "stays, check it under Settings, Configuration.")
    response.raise_for_status()
    return response.json()["access_token"]


def call(path: str, method: str = "GET", json: dict | None = None, **params: object) -> dict[str, Any]:
    """One request to Airflow's API v2. Signs in when needed, once more when the token has run out."""
    global _token
    try:
        for fresh in (False, True):
            if _token is None or fresh:
                _token = _sign_in()
            headers = {"Authorization": f"Bearer {_token}"} if _token else {}
            response = httpx.request(method, f"{SETTINGS.AIRFLOW_URL}/api/v2{path}", params=params, json=json,
                                     headers=headers, timeout=TIMEOUT_SECONDS)
            if response.status_code != 401:
                break
        if response.status_code == 401:
            raise AirflowError("Airflow asks for a password. Set it under Settings, Configuration.")
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        LOG.warning("airflow %s %s failed: %s", method, path, exc)
        raise AirflowError("Airflow is not answering.") from exc


def recent_runs(dag_id: str) -> list[dict]:
    """The DAG's latest runs, newest first. Raises ``AirflowError``."""
    at, runs = _states.get(dag_id, (0.0, []))
    if time.monotonic() - at > STATES_TTL_SECONDS:
        runs = call(f"/dags/{dag_id}/dagRuns", limit=RECENT_RUNS, order_by="-run_after").get("dag_runs", [])
        _states[dag_id] = (time.monotonic(), runs)
    return runs


def forget() -> None:
    """Drop what is cached, after a change or between tests."""
    global _token
    _token = None
    _states.clear()
