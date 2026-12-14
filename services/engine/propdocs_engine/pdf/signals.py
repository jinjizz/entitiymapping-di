"""Structured signals pulled from extracted text (dates, parcel numbers)."""

import re
from datetime import date

_COMMENCEMENT = re.compile(r"commencement(?:\s+date)?\s*[:\-]\s*(\d{4})-(\d{2})-(\d{2})", re.IGNORECASE)
_AMENDMENT = re.compile(r"\b(amendment|amended and restated|supersedes)\b", re.IGNORECASE)


def commencement_date(text: str) -> date | None:
    match = _COMMENCEMENT.search(text)
    if not match:
        return None
    try:
        return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
    except ValueError:
        return None


def is_amendment(text: str) -> bool:
    return bool(_AMENDMENT.search(text))
