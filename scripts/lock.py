"""Write constraints.txt from what is installed in this environment. Run it after the tests passed.

    python scripts/lock.py          write the file
    python scripts/lock.py --check  say whether it is up to date (exit code 1 when it is not)
"""

import subprocess
import sys
from pathlib import Path

FILE = Path(__file__).resolve().parents[1] / "constraints.txt"
OWN = ("-e ", "propdocs", "#")


def render(current: str) -> str:
    """The file's own header comment, then every installed package but ours."""
    header = [line for line in current.splitlines() if line.startswith("#")]
    frozen = subprocess.run([sys.executable, "-m", "pip", "freeze"], capture_output=True, text=True, check=True).stdout
    packages = sorted((p for p in frozen.splitlines() if p and not p.lower().startswith(OWN)), key=str.lower)
    return "\n".join([*header, *packages]) + "\n"


def main() -> int:
    current = FILE.read_text("utf-8")
    wanted = render(current)
    if "--check" in sys.argv:
        if wanted != current:
            print("constraints.txt does not match this environment; run python scripts/lock.py", file=sys.stderr)
        return int(wanted != current)
    FILE.write_text(wanted, "utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
