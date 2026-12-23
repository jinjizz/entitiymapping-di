"""Run Airflow the way the PropDocs console says: its password, whether it has one, and the schedules.

The console is where people change these. Every few seconds this asks the backend and writes what Airflow reads: a new
password works at the next sign-in, a new schedule at the next look at the DAGs. Airflow itself is started again only
when it goes from open to needing a password (or back), or when its user is renamed.

Without an answer from the backend Airflow does not start: an Airflow open to everyone must never be the fallback.
"""

import json
import logging
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

LOG = logging.getLogger("supervise")
API_URL = os.environ.get("PROPDOCS_API_URL", "http://backend:8000")
SERVICE_TOKEN = os.environ.get("PROPDOCS_SERVICE_TOKEN", "")
HOME = Path(os.environ.get("AIRFLOW_HOME", "/opt/airflow"))
PASSWORDS = HOME / "propdocs_passwords.json"
SCHEDULES = Path(os.environ.get("PROPDOCS_SCHEDULE_FILE", HOME / "propdocs_schedule.json"))
POLL_SECONDS = 10
STOP_SECONDS = 40


def fetch() -> dict | None:
    """The configuration, or None while the backend does not answer."""
    request = urllib.request.Request(f"{API_URL}/internal/airflow",
                                     headers={"Authorization": f"Bearer {SERVICE_TOKEN}"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.load(response)
    except (OSError, ValueError) as exc:  # URLError and HTTPError are OSErrors
        LOG.warning("no configuration from the backend yet: %s", exc)
        return None


def write(path: Path, content: dict) -> None:
    """Replace a small JSON file in one step, readable by this user only. Leaves it alone when nothing changed."""
    text = json.dumps(content)
    if path.exists() and path.read_text("utf-8") == text:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".part")
    partial.unlink(missing_ok=True)
    with os.fdopen(os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as handle:
        handle.write(text)
    partial.replace(path)


def write_files(config: dict) -> None:
    write(PASSWORDS, {config["user"]: config["password"]})
    write(SCHEDULES, {"pipeline_minutes": config["pipeline_minutes"], "learning": config["learning"]})


def needs_restart(config: dict) -> tuple:
    """The part of the configuration Airflow only reads when it starts."""
    return config["open"], config["user"]


def start(config: dict) -> subprocess.Popen:
    LOG.info("starting Airflow, %s", "open to everyone (demo)" if config["open"] else "with a password")
    env = {**os.environ, "PROPDOCS_SCHEDULE_FILE": str(SCHEDULES),
           "AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_ALL_ADMINS": str(config["open"]),
           "AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_USERS": f"{config['user']}:admin",
           "AIRFLOW__CORE__SIMPLE_AUTH_MANAGER_PASSWORDS_FILE": str(PASSWORDS)}
    return subprocess.Popen(["airflow", "standalone"], env=env, start_new_session=True)


def stop(airflow: subprocess.Popen) -> None:
    """Ask Airflow and everything it started to finish; insist after a while. Interrupted steps are tried again."""
    for sign, patience in ((signal.SIGINT, STOP_SECONDS), (signal.SIGKILL, 5)):
        try:
            os.killpg(airflow.pid, sign)
            airflow.wait(patience)
        except subprocess.TimeoutExpired:
            continue
        except ProcessLookupError:
            pass
        break
    try:
        os.killpg(airflow.pid, signal.SIGKILL)  # what outlived its parent would keep the port
    except ProcessLookupError:
        pass


def main() -> int:
    """Keep Airflow running and up to date until it ends or the container is stopped."""
    logging.basicConfig(level=logging.INFO, format="%(name)s | %(message)s")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    while (config := fetch()) is None:
        time.sleep(3)
    write_files(config)
    airflow = start(config)
    try:
        while True:
            try:
                return airflow.wait(POLL_SECONDS)
            except subprocess.TimeoutExpired:
                pass
            latest = fetch()
            if latest is None:
                continue
            write_files(latest)
            if needs_restart(latest) != needs_restart(config):
                stop(airflow)
                airflow = start(latest)
            config = latest
    finally:
        if airflow.poll() is None:
            stop(airflow)


if __name__ == "__main__":
    raise SystemExit(main())
