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
    Role.ADMIN: {"label": "Administrator", "summary": "Everything, plus people, sign-in and settings."},
    Role.DOCUMENT_MANAGER: {"label": "Documents team",
                            "summary": "Connects sources, checks matches in the review queue, runs the matcher."},
    Role.WEBSITE_EDITOR: {"label": "Website team",
                          "summary": "Edits the website and properties, attaches documents, answers enquiries."},
}

DOCS = frozenset({Role.ADMIN, Role.DOCUMENT_MANAGER})
SITE = frozenset({Role.ADMIN, Role.WEBSITE_EDITOR})

# area -> (roles that may read, roles that may change). ADMIN is in every set on purpose: no area is hidden from it.
# Attaching a document to a property is a "documents" change, so both teams may make it; it goes through the same
# human-approval path as the review queue, so the publication rule is unchanged.
AREAS: dict[str, tuple[frozenset[Role], frozenset[Role]]] = {
    "documents": (EVERYONE, EVERYONE),
    "properties": (EVERYONE, EVERYONE),
    "matching": (DOCS, DOCS),
    "operations": (EVERYONE, DOCS),
    "connections": (DOCS, DOCS),
    "website": (SITE, SITE),
    "enquiries": (SITE, SITE),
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
        signed_in = current_session(request, session)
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
