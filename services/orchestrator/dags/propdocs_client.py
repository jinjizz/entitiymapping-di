"""Thin client the DAGs use to run one PropDocs stage: queue a job on the internal API, wait for its outcome.

Kept free of PropDocs imports on purpose: the Airflow image only needs ``httpx``, and the engine can change
freely behind the job contract (kind in, status and structured result out).
"""

import logging
import os
import time

import httpx

API_URL = os.environ.get("PROPDOCS_API_URL", "http://backend:8000")
SERVICE_TOKEN = os.environ.get("PROPDOCS_SERVICE_TOKEN", "")
POLL_SECONDS = float(os.environ.get("PROPDOCS_POLL_SECONDS", "3"))
STAGE_TIMEOUT_SECONDS = float(os.environ.get("PROPDOCS_STAGE_TIMEOUT_SECONDS", "3600"))
FINISHED = {"SUCCEEDED", "FAILED"}

LOG = logging.getLogger(__name__)


class StageError(RuntimeError):
    """The engine reported the job as FAILED; Airflow retries or marks the run failed."""


def _client() -> httpx.Client:
    return httpx.Client(base_url=API_URL, timeout=30, headers={"Authorization": f"Bearer {SERVICE_TOKEN}"})


def run_stage(kind: str) -> dict:
    """Queue ``kind``, block until the engine finishes it, and return the job (pushed to XCom by Airflow)."""
    with _client() as client:
        response = client.post(f"/internal/jobs/{kind}")
        response.raise_for_status()
        job = response.json()
        LOG.info("queued %s as job %s", kind, job["id"])
        deadline = time.monotonic() + STAGE_TIMEOUT_SECONDS
        while job["status"] not in FINISHED:
            if time.monotonic() > deadline:
                raise TimeoutError(f"{kind} job {job['id']} did not finish in {STAGE_TIMEOUT_SECONDS:.0f}s")
            time.sleep(POLL_SECONDS)
            response = client.get(f"/internal/jobs/{job['id']}")
            response.raise_for_status()
            job = response.json()
        LOG.info("%s job %s %s: %s", kind, job["id"], job["status"], job.get("message"))
        if job["status"] == "FAILED":
            raise StageError(f"{kind} job {job['id']} failed: {job.get('message')}")
        return {"job_id": job["id"], "message": job.get("message"), "result": job.get("result")}
