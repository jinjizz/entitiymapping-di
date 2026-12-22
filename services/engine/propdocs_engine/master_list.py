"""Load an organisation's own master list from a CSV file.

This is the one thing a new organisation must provide. Column names are recognised from common spellings (or given
explicitly), a single "address" column is split, and every problem is reported with its line number before anything
is written. Loading the same file again updates rows by property code, so it can be scheduled.
"""

import csv
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from propdocs_core.models import Property
from propdocs_engine.matching.code_match import MIN_CODE_CHARS, canonical, format_of

# A list without parcel numbers still needs a unique key; the matcher ignores identifiers that start like this.
GENERATED_PIN_PREFIX = "GEN:"

SYNONYMS: dict[str, tuple[str, ...]] = {
    "property_code": ("propertycode", "code", "propertyid", "assetid", "assetcode", "buildingid", "buildingcode",
                      "siteid", "sitecode", "entityid", "entitycode", "reference", "ref", "id"),
    "address": ("address", "fulladdress", "streetaddress", "propertyaddress", "address1", "addressline1"),
    "street_number": ("streetnumber", "housenumber", "buildingnumber", "number", "streetno", "houseno"),
    "street_name": ("streetname", "street", "road"),
    "city": ("city", "town", "locality", "suburb"),
    "state": ("state", "province", "region", "county"),
    "zipcode": ("zipcode", "zip", "postcode", "postalcode", "pincode"),
    "pin": ("pin", "parcel", "parcelnumber", "parcelid", "apn", "taxid", "titlenumber"),
    "building_sqft": ("buildingsqft", "sqft", "area", "buildingarea", "squarefeet", "rentablearea", "gla"),
    "lot_sqft": ("lotsqft", "lotarea", "landarea", "lotsize"),
    "year_built": ("yearbuilt", "built", "constructionyear"),
    "lat": ("lat", "latitude"),
    "long": ("long", "lng", "lon", "longitude"),
}
WHOLE_NUMBERS = ("building_sqft", "lot_sqft", "year_built")
LIMITS = {"property_code": 40, "pin": 48, "street_number": 16, "street_name": 160, "city": 80, "state": 40,
          "zipcode": 16}
_LEADING_NUMBER = re.compile(r"^\s*(\d+[A-Za-z]?(?:[-/]\d+[A-Za-z]?)?)[\s,]+(.+)$")
_TRAILING_NUMBER = re.compile(r"^(.+?)[\s,]+(\d+[A-Za-z]?)\s*$")


@dataclass
class ImportReport:
    """What a file contains and what is wrong with it, in words a person can act on."""

    columns: dict[str, str] = field(default_factory=dict)  # our field -> their column
    ignored_columns: list[str] = field(default_factory=list)
    rows: list[dict] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)  # the row is skipped
    warnings: list[str] = field(default_factory=list)  # the row is loaded, matching may suffer
    code_formats: dict[str, int] = field(default_factory=dict)
    added: int = 0
    updated: int = 0


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def map_columns(header: Iterable[str], explicit: dict[str, str] | None = None) -> dict[str, str]:
    """Our field -> the file's column. ``explicit`` wins; otherwise the first known spelling does."""
    header = list(header)
    mapping = dict(explicit or {})
    for ours, theirs in mapping.items():
        if ours not in SYNONYMS:
            raise ValueError(f"unknown field '{ours}'; choose from {', '.join(SYNONYMS)}")
        if theirs not in header:
            raise ValueError(f"the file has no column '{theirs}'; it has {', '.join(header)}")
    by_key = {_key(h): h for h in reversed(header)}
    taken = set(mapping.values())
    for ours, spellings in SYNONYMS.items():
        match = next((by_key[s] for s in (_key(ours), *spellings) if s in by_key and by_key[s] not in taken), None)
        if ours not in mapping and match:
            mapping[ours] = match
            taken.add(match)
    return mapping


def split_address(address: str) -> tuple[str, str]:
    """("4521", "Rainier Ave S") from "4521 Rainier Ave S, Seattle". Handles number-last ("Hauptstr. 5") too."""
    line = address.strip()
    if match := _LEADING_NUMBER.match(line):
        return match.group(1), match.group(2).split(",")[0].strip()
    first = line.split(",")[0].strip()
    if match := _TRAILING_NUMBER.match(first):
        return match.group(2), match.group(1).strip()
    return "", first


def _whole(value: str) -> int:
    digits = re.sub(r"[^\d.]", "", value)
    return int(float(digits)) if digits and digits != "." else 0


def _coordinate(value: str) -> float:
    try:
        return float(value)
    except ValueError:
        return 0.0


def read(path: Path, explicit: dict[str, str] | None = None) -> ImportReport:
    """Parse and check a file without touching the database."""
    text = path.read_text(encoding="utf-8-sig")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(text.splitlines(), dialect=dialect)
    report = ImportReport(columns=map_columns(reader.fieldnames or [], explicit))
    if "property_code" not in report.columns:
        raise ValueError("no property code column found; name it with --map property_code=<your column>")
    if "address" not in report.columns and "street_name" not in report.columns:
        raise ValueError("no address column found; name it with --map address=<your column>")
    report.ignored_columns = [h for h in reader.fieldnames or [] if h not in report.columns.values()]

    codes: dict[str, int] = {}
    pins: dict[str, int] = {}
    places: dict[tuple[str, str, str], int] = {}
    for line, raw in enumerate(reader, start=2):
        row = {ours: (raw.get(theirs) or "").strip() for ours, theirs in report.columns.items()}
        if not any(row.values()):
            continue
        address = row.pop("address", "")
        if not row.get("street_name"):
            row["street_number"], row["street_name"] = split_address(address)
        code = canonical(row["property_code"])
        problem = (
            "no property code" if not code
            else f"property code {row['property_code']} is already on line {codes[code]}" if code in codes
            else "no address" if not row["street_name"]
            else next((f"{name} is longer than {limit} characters" for name, limit in LIMITS.items()
                       if len(row.get(name, "")) > limit), None)
        )
        if problem:
            report.errors.append(f"line {line}: {problem}")
            continue
        codes[code] = line
        pin = canonical(row.get("pin", ""))
        if pin and pin in pins:
            report.warnings.append(f"line {line}: parcel number {row['pin']} is also on line {pins[pin]}; ignored")
            pin = ""
        if pin:
            pins[pin] = line
        else:
            row["pin"] = f"{GENERATED_PIN_PREFIX}{code}"
        if len(code) < MIN_CODE_CHARS:
            report.warnings.append(f"line {line}: code {row['property_code']} is too short to look for in documents; "
                                   "this property matches on its address only")
        if not row.get("street_number"):
            report.warnings.append(f"line {line}: no house number; address matches will always need a person")
        place = (canonical(row.get("street_number", "")), canonical(row["street_name"]), canonical(row.get("city", "")))
        if place in places:
            report.warnings.append(f"line {line}: same address as line {places[place]}; only a code tells them apart")
        places.setdefault(place, line)
        for name in WHOLE_NUMBERS:
            row[name] = _whole(row.get(name, ""))
        for name in ("lat", "long"):
            row[name] = _coordinate(row.get(name, ""))
        for name in ("street_number", "city", "zipcode"):
            row[name] = row.get(name, "")
        row["state"] = row.get("state") or None
        report.rows.append(row)
        shape = format_of(row["property_code"])
        report.code_formats[shape] = report.code_formats.get(shape, 0) + 1
    return report


def save(session: Session, report: ImportReport) -> ImportReport:
    """Add new properties and update known ones (by property code). Never deletes: hide a property instead."""
    known = {canonical(p.property_code): p for p in session.scalars(select(Property))}
    for row in report.rows:
        existing = known.get(canonical(row["property_code"]))
        if existing is None:
            session.add(Property(**row, condition=3, grade=7, is_listed=True))
            report.added += 1
            continue
        for name, value in row.items():
            if name == "pin" and value.startswith(GENERATED_PIN_PREFIX):
                continue  # keep a parcel number that an earlier file supplied
            if value not in ("", None, 0, 0.0):
                setattr(existing, name, value)
        report.updated += 1
    session.commit()
    return report
