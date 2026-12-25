"""Every command a person or a container starts, each in a process of its own.

Inside the test process everything is imported already, which hides a module that cannot be the first one."""

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COMMANDS = sorted(".".join(path.relative_to(path.parents[2]).with_suffix("").parts)
                  for path in ROOT.glob("services/*/propdocs_*/cli/[a-z]*.py"))
SERVICES = ["propdocs_engine.worker", "propdocs_engine.healthcheck", "propdocs_connectors.server"]


def _start(module: str) -> str:
    done = subprocess.run([sys.executable, "-c", f"import {module}"], cwd=ROOT, capture_output=True, text=True,
                          timeout=100, check=False)
    return "" if done.returncode == 0 else f"{module}: {done.stderr[-600:]}"


def test_each_can_be_the_first_thing_imported() -> None:
    assert "propdocs_api.cli.setup_link" in COMMANDS
    with ThreadPoolExecutor(4) as pool:
        assert [problem for problem in pool.map(_start, COMMANDS + SERVICES) if problem] == []
