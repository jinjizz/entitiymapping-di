"""Role-based access to the console: which role may read and which may change each area.

Every console router is mounted with ``area_guard(<area>)``. With a session, the session's role must be allowed
for the area (reads and changes separately). Without one, sign-in-required answers 401; open demo mode keeps
the old behaviour so local tools and tests that never sign in still work.
"""

from collections.abc import Callable

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from propdocs_api.identity.session import current_session
from propdocs_api.identity.store import sign_in_required
from propdocs_core.constants import Role
from propdocs_core.db import get_session

READ_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
EVERYONE = frozenset(Role)

ROLE_INFO: dict[str, dict[str, str]] = {
    Role.ADMIN: {"label": "Administrator", "summary": "Everything, including sign-in, access and tokens."},
    Role.DOCUMENT_MANAGER: {"label": "Documents manager",
                            "summary": "Sources, connectors, matching and jobs; can also review matches."},
    Role.REVIEWER: {"label": "Reviewer", "summary": "Confirms or corrects uncertain matches in the review queue."},
    Role.WEBSITE_EDITOR: {"label": "Website editor",
                          "summary": "Words and photos on the public website, and website enquiries."},
    Role.VIEWER: {"label": "Viewer", "summary": "Reads the console; changes nothing."},
}

# area -> (roles that may read, roles that may change). ADMIN is in every set on purpose: no area is hidden from it.
AREAS: dict[str, tuple[frozenset[Role], frozenset[Role]]] = {
    "documents": (frozenset({Role.ADMIN, Role.DOCUMENT_MANAGER, Role.REVIEWER, Role.VIEWER}),
                  frozenset({Role.ADMIN, Role.DOCUMENT_MANAGER, Role.REVIEWER})),
    "matching": (frozenset({Role.ADMIN, Role.DOCUMENT_MANAGER, Role.REVIEWER, Role.VIEWER}),
                 frozenset({Role.ADMIN, Role.DOCUMENT_MANAGER})),
    "operations": (EVERYONE, frozenset({Role.ADMIN, Role.DOCUMENT_MANAGER})),
    "connections": (frozenset({Role.ADMIN, Role.DOCUMENT_MANAGER, Role.VIEWER}),
                    frozenset({Role.ADMIN, Role.DOCUMENT_MANAGER})),
    "website": (frozenset({Role.ADMIN, Role.WEBSITE_EDITOR}), frozenset({Role.ADMIN, Role.WEBSITE_EDITOR})),
    "enquiries": (frozenset({Role.ADMIN, Role.WEBSITE_EDITOR}), frozenset({Role.ADMIN, Role.WEBSITE_EDITOR})),
    "platform": (frozenset({Role.ADMIN}), frozenset({Role.ADMIN})),
}


def permissions(role: str | None) -> dict[str, dict[str, bool]]:
    """What the console may show this role: {area: {read, write}}. No role (open demo mode) sees everything."""
    return {area: {"read": role is None or role in read, "write": role is None or role in write}
            for area, (read, write) in AREAS.items()}


def area_guard(area: str) -> Callable[..., None]:
    """A router dependency that enforces ``AREAS[area]`` for the signed-in role."""
    read, write = AREAS[area]

    def guard(request: Request, session: Session = Depends(get_session)) -> None:
        signed_in = current_session(request)
        if signed_in is None:
            if sign_in_required(session):
                raise HTTPException(401, "sign in required")
            return
        role = signed_in.get("role")
        allowed = read if request.method in READ_METHODS else write
        if role not in allowed:
            label = ROLE_INFO.get(role, {}).get("label", str(role))
            verb = "view" if request.method in READ_METHODS else "change"
            raise HTTPException(403, f"{label} cannot {verb} {area}")

    return guard
