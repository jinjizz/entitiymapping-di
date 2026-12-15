"""The Overview's KPIs: every figure is a count the database can back up, and the publish invariant is reported."""

import pytest
from fastapi.testclient import TestClient

from propdocs_api.services.executive import TREND_DAYS


@pytest.fixture(scope="module")
def overview() -> dict:
    from propdocs_api.main import APP
    from propdocs_engine.cli.run_pipeline import main as run_pipeline
    from propdocs_engine.cli.seed_all import main as seed_all

    seed_all()
    run_pipeline()
    response = TestClient(APP).get("/api/admin/overview")
    assert response.status_code == 200, response.text
    return response.json()


def test_overview_counts_are_consistent(overview: dict) -> None:
    site, auto, risk = overview["website"], overview["automation"], overview["risk"]
    assert 0 < site["with_public_documents"] <= site["listed"]
    assert site["coverage"] == round(site["with_public_documents"] / site["listed"], 4)
    assert 0 < auto["filed_automatically"] <= auto["documents"]
    assert 0 <= auto["rate"] <= 1
    assert risk["published_without_approval"] == 0  # the hard invariant
    assert risk["waiting_for_people"] > 0  # the synthetic corpus always leaves some for a person


def test_overview_trend_covers_a_fortnight_ending_today(overview: dict) -> None:
    trend = overview["trend"]
    assert len(trend) == TREND_DAYS
    assert trend == sorted(trend, key=lambda d: d["day"])
    assert sum(d["auto"] for d in trend) > 0  # the run just now filed documents automatically
