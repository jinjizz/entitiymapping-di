"""Give every changed file back the line endings it had, so a diff shows only what changed.

    python scripts/keep_line_endings.py      before committing
"""

import subprocess
from pathlib import Path


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def main() -> None:
    root = Path(git("rev-parse", "--show-toplevel").decode().strip())
    for name in git("diff", "HEAD", "--name-only", "--diff-filter=M", "-z").decode().split("\0"):
        if not name:
            continue
        before = git("show", f"HEAD:{name}")
        if b"\0" in before:  # an image or another binary file
            continue
        was_crlf = before.count(b"\r\n") > before.count(b"\n") / 2
        now = (root / name).read_bytes()
        kept = now.replace(b"\r\n", b"\n")
        if was_crlf:
            kept = kept.replace(b"\n", b"\r\n")
        if kept != now:
            (root / name).write_bytes(kept)
            print(f"line endings kept: {name}")


if __name__ == "__main__":
    main()
