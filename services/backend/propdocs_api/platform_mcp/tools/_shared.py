"""Conventions every platform tool follows, in one place.

* Return plain JSON (dicts, lists, str, numbers). Ids are the console's ids, so a person can open the same row.
* Cap every list with ``limited`` so no client can pull the whole database in one call.
* A missing row is an answer, not an exception: return ``not_found(...)``.
"""

from propdocs_core.models import Property

MAX_ROWS = 50


def limited(requested: int) -> int:
    return max(1, min(requested, MAX_ROWS))


def not_found(kind: str, ident: int) -> dict:
    return {"error": f"no {kind} {ident}"}


def address(prop: Property) -> str:
    return f"{prop.street_number} {prop.street_name}, {prop.city}, WA {prop.zipcode}"
