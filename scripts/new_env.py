"""Write a production .env with random secrets. Standard library only.

    python scripts/new_env.py https://console.example.com --website https://www.example.com \\
        --api https://api.example.com

The console's address is required. Give the other two as well when PropDocs serves them itself (docker-compose.tls.yml).

Refuses to overwrite an existing .env: replacing PDR_SECRET_KEY makes every stored credential unreadable.
"""

import argparse
import re
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RANDOM = ("PDR_SECRET_KEY", "PDR_POSTGRES_PASSWORD", "PDR_S3_SECRET_KEY", "PDR_SERVICE_TOKEN")


def render(template: str, console_url: str, website_url: str = "", api_url: str = "") -> str:
    """The example file with production values filled in."""
    addresses = {"PDR_ADMIN_PUBLIC_URL": console_url, "PDR_WEBSITE_PUBLIC_URL": website_url,
                 "PDR_API_PUBLIC_URL": api_url}
    values = {name: secrets.token_urlsafe(48) for name in RANDOM} | {
        "PDR_ENVIRONMENT": "production", "PDR_DEMO_DATA": "false", "PDR_DEMO_LOGIN": "false",
        "PDR_SESSION_COOKIE_SECURE": "true", "PDR_SECOND_FACTOR": "ADMINS",
        **{name: url.rstrip("/") for name, url in addresses.items() if url}}
    for name, value in values.items():
        template, found = re.subn(rf"(?m)^{name}=.*$", f"{name}={value}", template)
        if found != 1:
            raise ValueError(f".env.example has no single line for {name}")
    return template


def _https(text: str) -> str:
    if not text.startswith("https://"):
        raise argparse.ArgumentTypeError("must start with https://")
    return text


def main() -> int:
    """Write the file. Returns an exit code."""
    parser = argparse.ArgumentParser(description="Write a production .env with random secrets.")
    parser.add_argument("console", type=_https, help="the console's address, https://…")
    parser.add_argument("--website", type=_https, default="", help="the public website's address")
    parser.add_argument("--api", type=_https, default="", help="where AI tools and the company directory connect")
    asked = parser.parse_args()
    target = ROOT / ".env"
    if target.exists():
        print(".env already exists and was left alone", file=sys.stderr)
        return 1
    target.touch(mode=0o600)
    example = (ROOT / ".env.example").read_text("utf-8")
    target.write_text(render(example, asked.console, asked.website, asked.api), "utf-8")
    print(f"Wrote {target}. Back it up somewhere safe: without PDR_SECRET_KEY stored credentials cannot be read.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
