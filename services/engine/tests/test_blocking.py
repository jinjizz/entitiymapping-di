"""Lookups learned from the master list: code and postcode formats, and blocking that does not scan the list."""

import random

from propdocs_core.constants import CodeHitKind
from propdocs_core.text import normalize
from propdocs_engine.matching.blocking import CROWDED_POSTCODE, AddressIndex, PostcodeIndex
from propdocs_engine.matching.code_match import CodeIndex, canonical
from propdocs_engine.matching.scorer import DocumentInput, PropertyRef, Scorer


def _one_edit(a: str, b: str) -> bool:
    """The definition, checked the slow way: one substitution or one swap of neighbours."""
    diffs = [i for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y]
    return len(diffs) == 1 or (len(diffs) == 2 and diffs[1] == diffs[0] + 1
                               and a[diffs[0]] == b[diffs[1]] and a[diffs[1]] == b[diffs[0]])


def test_near_code_lookup_equals_a_full_scan() -> None:
    rng = random.Random(3)
    codes = {i: f"98{rng.randint(0, 9)}0{rng.randint(0, 3)}-00{rng.randint(0, 9999):04d}" for i in range(400)}
    codes = {i: c for i, c in codes.items() if list(codes.values()).count(c) == 1}
    index = CodeIndex(codes)
    for code in rng.sample(sorted(codes.values()), 60):
        typo = list(code)
        typo[rng.randrange(6, 12)] = rng.choice("0123456789")
        token = canonical("".join(typo))
        if token in {canonical(c) for c in codes.values()}:
            continue
        expected = {i for i, c in codes.items() if _one_edit(token, canonical(c))}
        assert {h.property_id for h in index.scan("".join(typo), "TEXT")} == expected


def test_code_formats_come_from_the_list() -> None:
    index = CodeIndex({1: "BLD-0042", 2: "BLD-0777", 3: "WH/2024/19"})
    assert [(h.property_id, h.kind) for h in index.scan("lease bld 0042.pdf", "FILENAME")] == [(1, CodeHitKind.EXACT)]
    assert index.scan("BLD-OO42", "TEXT")[0].kind == CodeHitKind.NEAR
    assert index.scan("BLD-0778", "TEXT")[0].property_id == 2
    assert index.scan("ref WH-2024-19", "TEXT")[0].property_id == 3
    assert index.scan("BLD-00421", "TEXT") == []


def test_postcodes_in_any_format() -> None:
    assert PostcodeIndex(["98103", "98052"]).find("Seattle 98103, ref 12345, near 98199") == {"98103", "98199"}
    assert PostcodeIndex(["SW1A 1AA", "M1 1AE"]).find("Whitehall, sw1a1aa") == {"SW1A1AA"}
    assert PostcodeIndex(["400601", "400093"]).find("Thane 400601. Invoice 123456") == {"400601"}
    # A national list cannot call every five-digit number a postcode, only ones it knows.
    assert PostcodeIndex(["10001", "98103"]).find("Invoice 55555, New York 10001") == {"10001"}


def test_accents_and_case_do_not_matter() -> None:
    assert normalize("Königstraße 5") == normalize("KONIGSTRASSE 5")


def test_blocking_finds_the_property_without_a_postcode_and_stays_small_in_a_crowded_one() -> None:
    rows = [PropertyRef(i, f"98103-{i:06d}", str(1000 + i), f"{i % 400}th Ave", "98103") for i in range(1, 3000)]
    scorer = Scorer(rows, {})
    doc = DocumentInput("flyer.pdf", "misc", "Premises: 1702 302th Avenue")
    assert scorer.block(scorer.read(doc)) == {702}
    crowded = DocumentInput("flyer.pdf", "misc", "Premises: 1702 302th Avenue, 98103")
    assert 702 in scorer.block(scorer.read(crowded)) and len(scorer.block(scorer.read(crowded))) <= CROWDED_POSTCODE


def test_index_tolerates_missing_fields() -> None:
    index = AddressIndex([(1, "", "Harbour Estate", ""), (2, "5", "Dock Rd", "E1 6AN")])
    assert index.near_numbers(["5", "dock", "rd"]) == {2}
