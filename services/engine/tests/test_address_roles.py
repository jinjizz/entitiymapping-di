"""Whose address is it: the failure that filed a lease under the landlord's own office, and its neighbours."""

import pytest

from propdocs_core.constants import AddressRole, DocStatus
from propdocs_engine.matching.address_roles import split_by_role
from propdocs_engine.matching.fellegi_sunter import FellegiSunterModel
from propdocs_engine.matching.probabilistic import ProbabilisticScorer
from propdocs_engine.matching.router import route
from propdocs_engine.matching.scorer import DocumentInput, PropertyRef, Scorer

OFFICE = PropertyRef(1, "98103-004417", "4521", "Rainier Ave S", "98103", "1234004417")
WAREHOUSE = PropertyRef(2, "98103-880099", "88", "Commerce Way NE", "98103", "5550880099")
OTHER = PropertyRef(3, "98052-777000", "15154", "194th St S", "98052", "9990777000")
SCORER = Scorer([OFFICE, WAREHOUSE, OTHER], {})
# A deliberately trusting model: any good address in the right postcode scores close to 1.
TRUSTING = ProbabilisticScorer(SCORER, FellegiSunterModel(
    prior=0.3,
    m={"code": [0.3, 0.2, 0.1, 0.2, 0.2], "address": [0.6, 0.3, 0.05, 0.03, 0.02], "zip": [0.97, 0.03],
       "alias": [0.01, 0.99]},
    u={"code": [1e-4, 1e-4, 1e-4, 1e-4, 0.9996], "address": [1e-4, 1e-3, 0.05, 0.3, 0.6489], "zip": [0.05, 0.95],
       "alias": [1e-4, 0.9999]}), auto_threshold=0.9)


def lease(text: str, name: str = "Lease Building C.pdf") -> DocumentInput:
    return DocumentInput(name, "Old", text, "LEASE")


@pytest.mark.parametrize("text", [
    "LEASE\nLandlord: Northgate, 4521 Rainier Ave S, WA 98103\nPremises: Building C, Commerce Park",
    "LEASE\nThis lease is made by Northgate LLC, with its principal office at 4521 Rainier Ave S, Seattle 98103.",
    "Notices to: 4521 Rainier Avenue South, Seattle, WA 98103\nThe leased space is described in Exhibit A.",
    "Northgate Industrial\n4521 Rainier Ave S, Seattle, WA 98103\n\nDear tenant, thank you for your letter.",
    "LEASE\r\nLandlord: Northgate\r\n4521 Rainier Ave S, WA 98103\r\nPremises: Building C",
])
def test_an_address_that_is_not_the_subject_is_never_filed_automatically(text: str) -> None:
    assert route(TRUSTING.score(lease(text), 3), 0.9).status == DocStatus.NEEDS_REVIEW


@pytest.mark.parametrize("text", [
    "LEASE\nLandlord: Northgate, 4521 Rainier Ave S, WA 98103\nPremises: 88 Commerce Way NE, WA 98103",
    "Lessor, having its office at 4521 Rainier Ave S, 98103, leases the premises located at 88 Commerce Way NE, 98103.",
    "LEASE\nLandlord: Northgate, 4521 Rainier Ave S, WA 98103\n" + "The parties agree as follows. " * 600
    + "\nPremises: 88 Commerce Way NE, WA 98103",
])
def test_the_subject_wins_over_the_landlords_address(text: str) -> None:
    candidates = TRUSTING.score(lease(text), 3)
    assert candidates[0].property_id == WAREHOUSE.id
    assert candidates[0].features["address_role"] == AddressRole.SUBJECT
    assert route(candidates, 0.9).status == DocStatus.AUTO_ACCEPTED


def test_a_comparable_buildings_code_is_not_evidence() -> None:
    doc = DocumentInput("Brochure.pdf", "misc", "Premises: 88 Commerce Way NE, WA 98103\nComparable: 98052-777000")
    top = SCORER.score(doc, 3)[0]
    assert top.property_id == WAREHOUSE.id and top.features["code"] is None


def test_a_code_does_not_override_the_subject_named_in_the_text() -> None:
    doc = DocumentInput("98052-777000 brochure.pdf", "misc", "Premises: 88 Commerce Way NE, WA 98103")
    by_code = next(c for c in SCORER.score(doc, 3) if c.property_id == OTHER.id)
    assert by_code.features["code"] and by_code.features["subject_elsewhere"]
    assert route([by_code], 0.5).status == DocStatus.NEEDS_REVIEW


def test_a_folder_code_alone_needs_confirmation_from_the_file() -> None:
    doc = DocumentInput("scan 12.pdf", "98052-777000", "Meeting about the roof.")
    assert route(SCORER.score(doc, 3), 0.5).status == DocStatus.NEEDS_REVIEW


def test_a_document_about_two_properties_goes_to_a_person() -> None:
    doc = lease("Premises: 88 Commerce Way NE, WA 98103\nPremises: 4521 Rainier Ave S, WA 98103", "Lease.pdf")
    candidates = TRUSTING.score(doc, 3)
    assert candidates[0].features["subjects_named"] == 2
    assert route(candidates, 0.9).status == DocStatus.NEEDS_REVIEW


def test_split_keeps_reading_order_and_drops_only_other_parties() -> None:
    parts = split_by_role("Intro line\nTenant: Cascade LLC, 1 Pike St\nPremises: 2 Oak Ave\nRent: $5")
    assert "Pike" in parts.other and "Pike" not in parts.evidence
    assert parts.subject.strip() == "Premises: 2 Oak Ave"
    assert parts.evidence.index("Intro") < parts.evidence.index("Oak") < parts.evidence.index("Rent")
