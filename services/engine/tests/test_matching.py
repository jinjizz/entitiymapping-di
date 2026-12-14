from propdocs_core.constants import DocStatus
from propdocs_core.text import normalize
from propdocs_engine.matching.code_match import CodeHitKind, CodeIndex
from propdocs_engine.matching.router import route
from propdocs_engine.matching.scorer import Candidate, DocumentInput, PropertyRef, Scorer

PROPS = [
    PropertyRef(1, "98103-004417", "4521", "Rainier Ave S", "98103", "1234004417"),
    PropertyRef(2, "98103-004471", "88", "Commerce Way NE", "98103", "5550004471"),
    PropertyRef(3, "98052-777000", "15154", "194th St S", "98052", "9990777000"),
]


def test_normalize_expands_and_abbreviates_consistently() -> None:
    assert normalize("4521 Rainier Avenue South") == normalize("4521 rainier ave s")
    assert normalize("FINAL lease v2 scan", drop_noise=True) == "lease"


def test_code_index_exact_lookalike_and_transposition() -> None:
    index = CodeIndex({p.id: p.property_code for p in PROPS}, {p.id: p.pin for p in PROPS})
    hits = index.scan("98103-004417 lease.pdf", "FILENAME")
    assert [(h.property_id, h.kind) for h in hits] == [(1, CodeHitKind.EXACT)]
    assert index.scan("98103-OO4417", "FILENAME")[0].kind == CodeHitKind.NEAR
    swapped = {h.property_id for h in index.scan("98052-770700", "TEXT")}
    assert 3 in swapped
    assert index.scan("Parcel No. 9990777000", "TEXT")[0].kind == CodeHitKind.PARCEL


def test_scorer_exact_code_beats_address_only() -> None:
    scorer = Scorer(PROPS, {})
    doc = DocumentInput("98103-004417 brochure.pdf", "misc", "Property: 4521 Rainier Ave S, Seattle, WA 98103")
    top = scorer.score(doc, 3)[0]
    assert top.property_id == 1 and top.score > 0.95 and "CODE_EXACT" in top.reason


def test_scorer_fuzzy_address_with_typo_lands_in_review_band() -> None:
    scorer = Scorer(PROPS, {})
    doc = DocumentInput("4521 Rainer Avenue South Brochure.pdf", "TO SORT",
                        "Premises: 4521 Rainer Avenue South WA 98103")
    top = scorer.score(doc, 3)[0]
    assert top.property_id == 1 and 0.5 <= top.score < 0.85


def test_alias_is_scoped_to_doc_type() -> None:
    scorer = Scorer(PROPS, {("rainer brochure", "BROCHURE"): 1})
    same = scorer.score(DocumentInput("Rainer Brochure.pdf", "", "", "BROCHURE"), 1)[0]
    other = scorer.score(DocumentInput("Rainer Brochure.pdf", "", "", "LEASE"), 1)[0]
    assert same.score == 0.95 and "ALIAS" in same.reason
    assert "ALIAS" not in other.reason


def test_router_thresholds_and_ambiguity() -> None:
    assert route([Candidate(1, 0.97, "")]).status == DocStatus.AUTO_ACCEPTED
    assert route([Candidate(1, 0.70, "")]).status == DocStatus.NEEDS_REVIEW
    assert route([Candidate(1, 0.30, "")]).status == DocStatus.REJECTED
    assert route([Candidate(1, 0.90, ""), Candidate(2, 0.88, "")]).status == DocStatus.NEEDS_REVIEW
    assert route([]).status == DocStatus.REJECTED
