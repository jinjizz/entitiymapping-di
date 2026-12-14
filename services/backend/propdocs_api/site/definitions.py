"""What the website editor may change: each page's fixed sections and the fields inside them.

Editors change words, numbers and contact details inside fixed sections. They never add, remove or reorder
sections, or touch layout, colours or fonts: the design stays the developers' and the brand's. The website
falls back to these defaults until something is published, so an empty database still renders a full site.

Field kinds: ``text`` (one line), ``textarea`` (paragraph), ``email``, ``phone``, ``url`` and ``list``
(fixed-length list of items with the given sub-fields; ``min == max`` keeps the design intact).
"""

import re
from typing import Any

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE = re.compile(r"^[+()\d][\d\s().-]{6,24}$")
URL = re.compile(r"^(https://|/)[^\s]*$")


def _f(key: str, label: str, kind: str = "text", max_len: int = 120, **extra: Any) -> dict:
    return {"key": key, "label": label, "kind": kind, "max": max_len, **extra}


PAGES: dict[str, dict] = {
    "home": {
        "label": "Home page",
        "path": "/",
        "sections": [
            {"id": "hero", "label": "Hero", "fields": [
                _f("eyebrow", "Eyebrow", max_len=60),
                _f("headline", "Headline", max_len=90),
                _f("subhead", "Introduction", "textarea", 280),
                _f("search_placeholder", "Search box hint", max_len=60),
            ]},
            {"id": "pillars", "label": "Why Northgate", "fields": [
                _f("title", "Section title", max_len=80),
                _f("items", "Pillars", "list", min=3, max_items=3, item_fields=[
                    _f("title", "Title", max_len=50), _f("body", "Text", "textarea", 200)]),
            ]},
            {"id": "markets", "label": "Markets", "fields": [
                _f("title", "Section title", max_len=80), _f("intro", "Introduction", "textarea", 240)]},
            {"id": "cta", "label": "Call to action", "fields": [
                _f("title", "Title", max_len=80), _f("body", "Text", "textarea", 220),
                _f("button", "Button label", max_len=30)]},
        ],
        "defaults": {
            "hero": {"eyebrow": "Puget Sound industrial portfolio",
                     "headline": "Industrial space, ready when your operation is.",
                     "subhead": "Warehouse, distribution and flex buildings across 24 Puget Sound markets. Every "
                                "brochure, site plan and floor plan is verified by our team before it is published.",
                     "search_placeholder": "Address, city, ZIP or property code"},
            "pillars": {"title": "Leasing information you can rely on", "items": [
                {"title": "Verified documents", "body": "Every brochure and plan is matched to its building and "
                                                        "checked by a person before it appears here."},
                {"title": "Always current", "body": "Documents withdrawn or replaced at source come off the "
                                                    "listing automatically, so you never act on a stale plan."},
                {"title": "One leasing team", "body": "Quote any property code and the same team answers, "
                                                      "within one business day."}]},
            "markets": {"title": "Where we operate",
                        "intro": "Infill and last-mile locations close to the ports, I-5 and I-405 corridors."},
            "cta": {"title": "Looking for space in the Puget Sound?",
                    "body": "Tell us your size, timing and market. Our leasing team shortlists buildings and sends "
                            "the documents directly.", "button": "Talk to leasing"},
        },
    },
    "property": {
        "label": "Property page",
        "path": "/properties/36",
        "sections": [
            {"id": "documents", "label": "Documents panel", "fields": [
                _f("verified_badge", "Verified badge", max_len=40),
                _f("empty_title", "No documents: title", max_len=60),
                _f("empty_body", "No documents: text", "textarea", 200)]},
            {"id": "leasing", "label": "Leasing card", "fields": [
                _f("title", "Title", max_len=60), _f("body", "Text", "textarea", 200),
                _f("button", "Button label", max_len=30)]},
        ],
        "defaults": {
            "documents": {"verified_badge": "Verified by our team", "empty_title": "Documents are being prepared",
                          "empty_body": "Brochures and plans for this building are not published yet. Contact "
                                        "leasing and we will send them directly."},
            "leasing": {"title": "Interested in this building?",
                        "body": "Quote the property code and our leasing team will respond within one business day.",
                        "button": "Email leasing"},
        },
    },
    "company": {
        "label": "Contact & footer",
        "path": "/",
        "sections": [
            {"id": "contact", "label": "Leasing contact", "fields": [
                _f("email", "Leasing email", "email"), _f("phone", "Leasing phone", "phone", 30),
                _f("office", "Office address", max_len=120), _f("hours", "Office hours", max_len=60)]},
            {"id": "footer", "label": "Footer", "fields": [
                _f("blurb", "About text", "textarea", 240), _f("notice", "Legal notice", "textarea", 300)]},
        ],
        "defaults": {
            "contact": {"email": "leasing@northgate.example", "phone": "+1 (206) 555-0142",
                        "office": "1201 Third Avenue, Suite 400, Seattle, WA 98101", "hours": "Mon–Fri, 8am–6pm PT"},
            "footer": {"blurb": "Warehouse, distribution and flex space across the Puget Sound. Every document "
                                "on this site is reviewed before it is published.",
                       "notice": "Demonstration build. Northgate Industrial is a fictional brand. Property "
                                 "attributes derive from King County public data (CC0); street addresses, property "
                                 "codes and documents are synthetic."},
        },
    },
}


class ContentError(ValueError):
    """Submitted content does not fit the page definition."""


def _check_value(field: dict, value: Any, where: str) -> Any:
    kind = field["kind"]
    if kind == "list":
        if not isinstance(value, list) or not field["min"] <= len(value) <= field["max_items"]:
            raise ContentError(f"{where}: needs {field['min']} items")
        return [{sub["key"]: _check_value(sub, (item or {}).get(sub["key"], ""), f"{where}[{i}].{sub['key']}")
                 for sub in field["item_fields"]} for i, item in enumerate(value)]
    text = str(value if value is not None else "").strip()
    if not text:
        raise ContentError(f"{where}: cannot be empty")
    if len(text) > field["max"]:
        raise ContentError(f"{where}: at most {field['max']} characters")
    pattern = {"email": EMAIL, "phone": PHONE, "url": URL}.get(kind)
    if pattern and not pattern.match(text):
        raise ContentError(f"{where}: not a valid {kind}")
    return text


def validate(page_id: str, content: dict) -> dict:
    """The content, cleaned, with exactly the defined sections and fields; raises ContentError."""
    page = PAGES.get(page_id)
    if page is None:
        raise ContentError(f"unknown page {page_id!r}")
    clean: dict = {}
    for section in page["sections"]:
        given = content.get(section["id"]) or {}
        clean[section["id"]] = {f["key"]: _check_value(f, given.get(f["key"]), f"{section['label']} → {f['label']}")
                                for f in section["fields"]}
    return clean
