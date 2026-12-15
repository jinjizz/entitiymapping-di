"""The scheduled pipeline as the console shows it: Airflow's run history, one page at a time, and each run's steps.

Best-effort: when Airflow is not the scheduler or cannot be reached, the answer says so instead of failing, so the
Runs page still works with the engine's own job history. Pausing and starting a run are recorded in the change log.
"""

from datetime import UTC, datetime
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from propdocs_api.identity.session import console_actor
from propdocs_api.identity.store import record
from propdocs_api.schemas.common import PageParams
from propdocs_core.config import SETTINGS
from propdocs_core.constants import PlatformAction
from propdocs_core.db import get_session

ROUTER = APIRouter(prefix="/api/admin/pipeline", tags=["admin-pipeline"])

# The DAGs this product owns, in plain words. Anything else in Airflow is not ours to show.
DAGS = {
    "propdocs_pipeline": "Collect, read, match and check documents",
    "propdocs_learning": "Retrain the matcher on people's decisions",
}
# Cron as people say it; anything unlisted is shown as written.
SCHEDULE_WORDS = {"*/15 * * * *": "every 15 minutes", "0 * * * *": "every hour", "0 0 * * *": "every night at midnight",
                  "0 0 * * 0": "every Sunday at midnight", "@daily": "every night at midnight", "@weekly": "every week"}
STEP_LABELS = {
    "sync_and_read_documents": "Collect and read new files",
    "match_to_properties": "Match documents to buildings",
    "quality_gate": "Check the publication rules",
    "publish_metadata": "Update the data catalogue",
}


class PauseIn(BaseModel):
    paused: bool


def _airflow(path: str, method: str = "GET", json: dict | None = None, **params: object) -> dict:
    if SETTINGS.SCHEDULER != "airflow" or not SETTINGS.AIRFLOW_URL:
        raise HTTPException(404, "Airflow is not the scheduler in this deployment")
    try:
        response = httpx.request(method, f"{SETTINGS.AIRFLOW_URL}/api/v2{path}", params=params, json=json, timeout=5)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Airflow did not answer: {str(exc)[:160]}") from exc


def _words(cron: str | None) -> str | None:
    return SCHEDULE_WORDS.get(cron or "", cron)


def _dag(dag_id: str) -> str:
    if dag_id not in DAGS:
        raise HTTPException(404, "unknown pipeline")
    return dag_id


@ROUTER.get("")
def pipelines() -> dict:
    """Each pipeline with its schedule (in words) and whether it is paused."""
    found = {d["dag_id"]: d for d in _airflow("/dags", limit=100).get("dags", [])}
    return {"items": [{"dag_id": dag_id, "label": label, "paused": found.get(dag_id, {}).get("is_paused"),
                       "schedule": _words(found.get(dag_id, {}).get("timetable_summary")),
                       "next_run": found.get(dag_id, {}).get("next_dagrun_run_after")}
                      for dag_id, label in DAGS.items()]}


@ROUTER.get("/{dag_id}/runs")
def pipeline_runs(dag_id: str, params: PageParams = Depends()) -> dict:
    """One page of a pipeline's runs, newest first, as {items, total, page, page_size}."""
    body = _airflow(f"/dags/{_dag(dag_id)}/dagRuns", limit=params.page_size,
                    offset=(params.page - 1) * params.page_size, order_by="-run_after")
    items = [{"run_id": r["dag_run_id"], "state": r.get("state"), "run_type": r.get("run_type"),
              "started_at": r.get("start_date"), "ended_at": r.get("end_date"), "duration": r.get("duration")}
             for r in body.get("dag_runs", [])]
    return {"items": items, "total": body.get("total_entries", len(items)), "page": params.page,
            "page_size": params.page_size}


@ROUTER.get("/{dag_id}/runs/{run_id}/steps")
def pipeline_steps(dag_id: str, run_id: str) -> list[dict]:
    """The steps of one run in order, with a plain-language name for each."""
    body = _airflow(f"/dags/{_dag(dag_id)}/dagRuns/{quote(run_id, safe='')}/taskInstances", limit=50)
    steps = sorted(body.get("task_instances", []), key=lambda t: t.get("start_date") or "~")
    return [{"step": t["task_id"], "label": STEP_LABELS.get(t["task_id"], t["task_id"].replace("_", " ").capitalize()),
             "state": t.get("state"), "duration": t.get("duration"), "tries": t.get("try_number")} for t in steps]


@ROUTER.post("/{dag_id}/pause")
def pause_pipeline(dag_id: str, body: PauseIn, session: Session = Depends(get_session),
                   actor: str = Depends(console_actor)) -> dict:
    """Pause or resume a pipeline's schedule. Runs already going finish; nothing new starts while paused."""
    result = _airflow(f"/dags/{_dag(dag_id)}", method="PATCH", json={"is_paused": body.paused}, update_mask="is_paused")
    note = "paused" if body.paused else "resumed"
    record(session, PlatformAction.SETTINGS_UPDATED, actor, f"pipeline {dag_id}", note)
    session.commit()
    return {"dag_id": dag_id, "paused": result.get("is_paused")}


@ROUTER.post("/{dag_id}/run", status_code=202)
def run_pipeline_now(dag_id: str, session: Session = Depends(get_session), actor: str = Depends(console_actor)) -> dict:
    """Start a run now, outside the schedule. Airflow still applies its retries and ordering."""
    stamp = datetime.now(UTC).isoformat()
    result = _airflow(f"/dags/{_dag(dag_id)}/dagRuns", method="POST",
                      json={"logical_date": None, "dag_run_id": f"console__{stamp}", "note": f"started by {actor}"})
    record(session, PlatformAction.SETTINGS_UPDATED, actor, f"pipeline {dag_id}", "run started from the console")
    session.commit()
    return {"run_id": result.get("dag_run_id")}
