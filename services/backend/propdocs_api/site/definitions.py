"""Field rules for the website editor: kinds, validation and the photo library. Pages are in ``pages.py``.

Editors change words, photos, numbers and contact details inside fixed sections. They never add, remove or
reorder sections, or touch layout, colours or fonts: the design stays the developers' and the brand's.

Field kinds: ``text`` (one line), ``textarea`` (paragraph), ``rich`` (paragraphs with **bold**, *italic* and
[links](/path)), ``email``, ``phone``, ``url``, ``image`` (a photo from ``PHOTO_LIBRARY``) and ``list`` (items
with the given sub-fields, between ``min`` and ``max_items``; ``min == max`` keeps a design-bound count fixed).
Any field may be ``optional``. Text may use ``PLACEHOLDERS``; the website fills them in.
"""

import re
from typing import Any

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE = re.compile(r"^[+()\d][\d\s().-]{6,24}$")
URL = re.compile(r"^(https://|/)[^\s]*$")
RICH_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")

PHOTO_LIBRARY: list[dict[str, str]] = [
    {"src": "/images/hero.jpg", "label": "Aerial: distribution park with solar roofs"},
    {"src": "/images/interior.jpg", "label": "Interior: high-bay racking"},
    {"src": "/images/cta.jpg", "label": "Interior: pallet storage floor"},
    {"src": "/images/exterior-01.jpg", "label": "Exterior: grey distribution warehouse"},
    {"src": "/images/exterior-02.jpg", "label": "Exterior: industrial estate entrance"},
    {"src": "/images/exterior-03.jpg", "label": "Exterior: warehouse with loading road"},
    {"src": "/images/exterior-04.jpg", "label": "Exterior: logistics hub and car park"},
    {"src": "/images/exterior-05.jpg", "label": "Exterior: glass-front logistics centre"},
    {"src": "/images/exterior-06.jpg", "label": "Aerial: two long warehouses"},
]
PHOTOS = {p["src"] for p in PHOTO_LIBRARY}
PLACEHOLDERS: dict[str, str] = {
    "{buildings}": "Number of listed buildings", "{markets}": "Number of markets",
    "{documents}": "Number of verified documents", "{phone}": "Leasing phone", "{email}": "Leasing email",
}


class ContentError(ValueError):
    """Submitted content does not fit the page definition."""


def _count_rule(field: dict) -> str:
    low, high = field["min"], field["max_items"]
    return f"exactly {low}" if low == high else f"between {low} and {high}"


def _check_value(field: dict, value: Any, where: str) -> Any:
    kind = field["kind"]
    if kind == "list":
        if not isinstance(value, list) or not field["min"] <= len(value) <= field["max_items"]:
            raise ContentError(f"{where}: needs {_count_rule(field)} items")
        return [{sub["key"]: _check_value(sub, (item or {}).get(sub["key"], ""), f"{where} {i + 1} → {sub['label']}")
                 for sub in field["item_fields"]} for i, item in enumerate(value)]
    text = str(value if value is not None else "").strip()
    if not text:
        if field.get("optional"):
            return ""
        raise ContentError(f"{where}: cannot be empty")
    if kind == "image":
        if text not in PHOTOS:
            raise ContentError(f"{where}: choose a photo from the library")
        return text
    if kind == "rich":
        for _, href in RICH_LINK.findall(text):
            if not URL.match(href):
                raise ContentError(f"{where}: links must start with https:// or /")
    if len(text) > field["max"]:
        raise ContentError(f"{where}: at most {field['max']} characters")
    pattern = {"email": EMAIL, "phone": PHONE, "url": URL}.get(kind)
    if pattern and not pattern.match(text):
        raise ContentError(f"{where}: not a valid {kind}")
    return text


def field(key: str, label: str, kind: str = "text", max_len: int = 120, **extra: Any) -> dict:
    """One field definition; ``extra`` carries min/max_items/item_fields for lists, optional, help."""
    return {"key": key, "label": label, "kind": kind, "max": max_len, **extra}


def validate(page_id: str, content: dict) -> dict:
    """The content, cleaned, with exactly the defined sections and fields; raises ContentError."""
    from propdocs_api.site.pages import PAGES  # pages import the field helpers above

    page = PAGES.get(page_id)
    if page is None:
        raise ContentError(f"unknown page {page_id!r}")
    clean: dict = {}
    for section in page["sections"]:
        given = content.get(section["id"]) or {}
        clean[section["id"]] = {f["key"]: _check_value(f, given.get(f["key"]), f"{section['label']} → {f['label']}")
                                for f in section["fields"]}
    return clean
