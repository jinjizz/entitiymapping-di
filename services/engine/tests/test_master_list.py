"""An organisation's own list: recognised columns, checked rows, and matching that adapts to its formats."""

from pathlib import Path

import pytest

from propdocs_core.constants import DocStatus
from propdocs_engine.master_list import map_columns, read, split_address
from propdocs_engine.matching.router import route
from propdocs_engine.matching.scorer import DocumentInput, PropertyRef, Scorer

EXAMPLE = Path(__file__).resolve().parents[3] / "examples" / "buildings.csv"


def _refs(path: Path) -> list[PropertyRef]:
    return [PropertyRef(i, r["property_code"], r["street_number"], r["street_name"], r["zipcode"])
            for i, r in enumerate(read(path).rows, start=1)]


def test_example_file_is_understood_without_any_configuration() -> None:
    report = read(EXAMPLE)
    assert report.columns["property_code"] == "Asset ID" and report.columns["zipcode"] == "PIN Code"
    assert not report.errors and len(report.rows) == 5
    assert report.rows[0]["street_number"] == "14" and report.rows[0]["street_name"] == "Senapati Bapat Marg"
    assert report.code_formats == {"AAA-9999": 5}


def test_a_new_organisations_documents_match_straight_away() -> None:
    refs = _refs(EXAMPLE)
    scorer = Scorer(refs, {})
    by_code = {p.property_code: p.id for p in refs}
    coded = scorer.score(DocumentInput("lease thn 0102 final.pdf", "", "Premises: 102 Ghodbunder Rd, Thane 400607"), 3)
    assert coded[0].property_id == by_code["THN-0102"] and route(coded).status == DocStatus.AUTO_ACCEPTED
    typo = scorer.score(DocumentInput("BLR-OOO8 site plan.pdf", "", "Site: 8 Outer Ring Road 560037"), 3)
    assert typo[0].property_id == by_code["BLR-0008"]
    address = scorer.score(DocumentInput("brochure.pdf", "", "Property: 31 Gachibowli Main Rd, Hyderabad 500032"), 3)
    assert address[0].property_id == by_code["HYD-0031"]


@pytest.mark.parametrize(("address", "expected"), [
    ("4521 Rainier Ave S, Seattle", ("4521", "Rainier Ave S")),
    ("12A Baker Street", ("12A", "Baker Street")),
    ("Hauptstraße 5, Berlin", ("5", "Hauptstraße")),
    ("100-102 High St", ("100-102", "High St")),
    ("Riverside Works", ("", "Riverside Works")),
])
def test_addresses_split_in_either_order(address: str, expected: tuple[str, str]) -> None:
    assert split_address(address) == expected


def test_problems_are_reported_by_line(tmp_path: Path) -> None:
    path = tmp_path / "list.csv"
    path.write_text("code;address;city;zip\nWH-001;1 Dock Rd;Leeds;LS1 4AP\nWH-001;2 Dock Rd;Leeds;LS1 4AP\n"
                    ";3 Dock Rd;Leeds;LS1 4AP\nB1;Old Mill;Leeds;LS1 4AP\n", "utf-8")
    report = read(path)
    assert [e.split(":")[0] for e in report.errors] == ["line 3", "line 4"]
    assert any("too short" in w for w in report.warnings) and any("no house number" in w for w in report.warnings)
    assert [r["property_code"] for r in report.rows] == ["WH-001", "B1"]


def test_columns_can_be_named_explicitly() -> None:
    assert map_columns(["Ref A", "Where"], {"property_code": "Ref A", "address": "Where"})["address"] == "Where"
    with pytest.raises(ValueError, match="no column"):
        map_columns(["a"], {"property_code": "b"})
