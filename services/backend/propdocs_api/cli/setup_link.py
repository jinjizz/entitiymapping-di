"""Print a one-time administrator link for a new installation.

    docker compose exec backend python -m propdocs_api.cli.setup_link

Open it in a browser, connect Microsoft or Google under Settings, and sign in with your own account: the first person
to arrive through the directory becomes the administrator."""

from propdocs_api.identity import setup_link
from propdocs_core.db import init_db, session_scope


def main() -> None:
    """Create the link and say how long it lasts."""
    init_db()
    with session_scope() as session:
        link = setup_link.create(session)
    print(f"Open this once, within {setup_link.TTL_MINUTES} minutes:\n\n  {link}\n")


if __name__ == "__main__":
    main()
