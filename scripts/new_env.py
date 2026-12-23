"""Write a production .env with random secrets. Standard library only.

    python scripts/new_env.py https://console.example.com

Refuses to overwrite an existing .env: replacing PDR_SECRET_KEY makes every stored credential unreadable.
"""

import re
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RANDOM = ("PDR_SECRET_KEY", "PDR_POSTGRES_PASSWORD", "PDR_S3_SECRET_KEY", "PDR_SERVICE_TOKEN", "PDR_AIRFLOW_PASSWORD")


def render(template: str, console_url: str) -> str:
    """The example file with production values filled in."""
    values = {name: secrets.token_urlsafe(48) for name in RANDOM} | {
        "PDR_ENVIRONMENT": "production", "PDR_DEMO_DATA": "false", "PDR_DEMO_LOGIN": "false",
        "PDR_ADMIN_PUBLIC_URL": console_url.rstrip("/"), "PDR_SESSION_COOKIE_SECURE": "true",
        "PDR_AIRFLOW_OPEN": "False"}
    for name, value in values.items():
        template, found = re.subn(rf"(?m)^{name}=.*$", f"{name}={value}", template)
        if found != 1:
            raise ValueError(f".env.example has no single line for {name}")
    return template


def main() -> int:
    """Write the file. Returns an exit code."""
    target = ROOT / ".env"
    if len(sys.argv) != 2 or not sys.argv[1].startswith("https://"):
        print("usage: python scripts/new_env.py https://<the console's address>", file=sys.stderr)
        return 2
    if target.exists():
        print(".env already exists and was left alone", file=sys.stderr)
        return 1
    target.touch(mode=0o600)
    target.write_text(render((ROOT / ".env.example").read_text("utf-8"), sys.argv[1]), "utf-8")
    print(f"Wrote {target}. Back it up somewhere safe: without PDR_SECRET_KEY stored credentials cannot be read.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
