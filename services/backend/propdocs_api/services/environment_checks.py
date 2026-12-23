"""Try a configuration before it is saved: does Airflow answer, can the storage be written, does DataHub let us in.

Each check gets the values as they would be after saving and returns the same shape as a source's connection test, so
the console shows them the same way. Nothing here changes ``SETTINGS``.
"""

import io
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import httpx
import urllib3

from propdocs_core.config import SETTINGS

TIMEOUT_SECONDS = 6
Values = dict[str, str]
Outcome = tuple[str, str]  # OK | WARN | FAIL, and a sentence


def _get(url: str, **kwargs: object) -> httpx.Response:
    return httpx.get(url, timeout=TIMEOUT_SECONDS, **kwargs)


def _schedule(v: Values) -> list[Outcome]:
    if v["SCHEDULER"] != "airflow":
        out = [("OK", "The engine keeps the time. Nothing else is needed.")]
        if v["LEARNING_SCHEDULE"] != "off":
            out.append(("WARN", "Learning does not start by itself without Airflow. Press Learn now under Matching."))
        return out
    try:
        body = _get(f"{v['AIRFLOW_URL']}/api/v2/monitor/health").json()
        healthy = body.get("scheduler", {}).get("status") == "healthy"
    except (httpx.HTTPError, ValueError, AttributeError):
        return [("FAIL", f"Airflow does not answer at {v['AIRFLOW_URL']}.")]
    out = [("OK", "Airflow answers.") if healthy
           else ("WARN", "Airflow answers, but its scheduler is not running yet.")]
    if v["AIRFLOW_PASSWORD"] != SETTINGS.AIRFLOW_PASSWORD:
        out.append(("OK", "The Airflow that comes with PropDocs takes the new password over within half a minute. "
                          "Any other Airflow: change it there too."))
    elif not v["AIRFLOW_PASSWORD"]:
        out.append(("WARN", "Airflow has no password: anyone who can reach it is an administrator."))
    return out


def _storage_problem(exc: Exception, v: Values) -> str:
    """What to correct, in words. The storage library's own message only when it is nothing we know."""
    where, code = v["S3_ENDPOINT"], getattr(exc, "code", None)
    if code in ("InvalidAccessKeyId", "SignatureDoesNotMatch"):
        return f"{where} does not accept this access key and secret."
    if code == "AccessDenied":
        return f"{where} accepts the key, but it may not use the bucket {v['S3_BUCKET']}."
    if isinstance(exc, urllib3.exceptions.SSLError):
        return f"{where} does not speak HTTPS with a trusted certificate. Check Use HTTPS."
    if isinstance(exc, (urllib3.exceptions.HTTPError, OSError)):
        return f"Nothing answers at {where}. Check the address, the port and Use HTTPS."
    return f"{where}, bucket {v['S3_BUCKET']}: {str(code or exc)[:200]}"


def _storage(v: Values) -> list[Outcome]:
    kind = v["OBJECT_STORE"]
    if kind == "none":
        return [("OK", "No copies are kept. Documents are read from the sources each time.")]
    if kind == "local":
        folder = Path(SETTINGS.OBJECT_STORE_DIR)
        return [("OK", f"Copies are kept in {folder} on the server."),
                ("WARN", "Every service must see the same folder. With several servers, use an S3 service.")]
    from minio import Minio
    from minio.error import MinioException

    pool = urllib3.PoolManager(timeout=urllib3.Timeout(TIMEOUT_SECONDS), retries=False)
    try:
        client = Minio(v["S3_ENDPOINT"], access_key=v["S3_ACCESS_KEY"], secret_key=v["S3_SECRET_KEY"],
                       secure=v["S3_SECURE"] == "true", region=v["S3_REGION"] or None, http_client=pool)
        out = [("OK", f"{v['S3_ENDPOINT']} accepts the key.")]
        if not client.bucket_exists(v["S3_BUCKET"]):
            return [*out, ("WARN", f"The bucket {v['S3_BUCKET']} does not exist yet. The next run creates it.")]
        probe, data = f"connection-test/{uuid.uuid4()}", b"PropDocs connection test"
        client.put_object(v["S3_BUCKET"], probe, io.BytesIO(data), len(data))
        client.remove_object(v["S3_BUCKET"], probe)
        return [*out, ("OK", "Files can be written and removed.")]
    except (MinioException, urllib3.exceptions.HTTPError, ValueError, OSError) as exc:
        return [("FAIL", _storage_problem(exc, v))]


def _search(v: Values) -> list[Outcome]:
    if not v["SEARCH_SERVICE_URL"]:
        return [("OK", "The website searches the database.")]
    try:
        body = _get(f"{v['SEARCH_SERVICE_URL']}/health").json()
    except (httpx.HTTPError, ValueError):
        return [("FAIL", f"The search service does not answer at {v['SEARCH_SERVICE_URL']}.")]
    if body.get("opensearch") is True:
        return [("OK", "The search service and OpenSearch answer.")]
    return [("WARN", "The search service answers, but OpenSearch does not. The database is searched until it does.")]


def _catalogue(v: Values) -> list[Outcome]:
    if not v["DATAHUB_GMS_URL"]:
        return [("OK", "Nothing is sent to DataHub.")]
    headers = {"Authorization": f"Bearer {v['DATAHUB_TOKEN']}"} if v["DATAHUB_TOKEN"] else {}
    try:
        response = _get(f"{v['DATAHUB_GMS_URL']}/config", headers=headers)
    except httpx.HTTPError:
        return [("FAIL", f"DataHub does not answer at {v['DATAHUB_GMS_URL']}.")]
    if response.status_code in (401, 403):
        return [("FAIL", "DataHub answers, but refuses the token.")]
    if response.is_error:
        return [("FAIL", f"DataHub answers with an error ({response.status_code}).")]
    return [("OK", "DataHub answers. The next run sends the catalogue.")]


CHECKS: dict[str, Callable[[Values], list[Outcome]]] = {
    "schedule": _schedule, "storage": _storage, "search": _search, "catalogue": _catalogue}


def check(group: str, values: Values) -> dict:
    """Run a group's check as {ok, at, checks: [{id, status, message}]}."""
    outcomes = CHECKS[group](values)
    return {"ok": all(status != "FAIL" for status, _ in outcomes), "at": datetime.now(UTC).isoformat(),
            "checks": [{"id": group, "status": status, "message": message} for status, message in outcomes]}
