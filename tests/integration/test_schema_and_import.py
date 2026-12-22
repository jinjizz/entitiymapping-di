"""Schema upgrades run once, and an organisation's own list loads, updates and never deletes."""

from pathlib import Path

import pytest
from sqlalchemy import func, select

from propdocs_core.db import init_db, session_scope
from propdocs_core.migrations import MIGRATIONS
from propdocs_core.models import Property, SchemaMigration

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "buildings.csv"


@pytest.fixture(scope="module", autouse=True)
def restore_demo():
    yield
    from propdocs_engine.cli.run_pipeline import main as run_pipeline
    from propdocs_engine.cli.seed_all import main as seed_all

    seed_all()
    run_pipeline()


def test_every_migration_is_recorded_exactly_once() -> None:
    init_db()
    init_db()
    with session_scope() as session:
        assert session.scalars(select(SchemaMigration.version).order_by(SchemaMigration.version)).all() == [
            version for version, *_ in MIGRATIONS]


def test_import_checks_first_then_adds_then_updates(capsys: pytest.CaptureFixture[str]) -> None:
    from propdocs_engine.cli.import_properties import main

    def count() -> int:
        with session_scope() as session:
            return session.scalar(select(func.count()).select_from(Property)) or 0

    init_db()
    before = count()
    assert main([str(EXAMPLE), "--check"]) == 0
    assert count() == before
    assert main([str(EXAMPLE)]) == 0 and count() == before + 5
    assert main([str(EXAMPLE)]) == 0 and count() == before + 5
    assert "updated 5" in capsys.readouterr().out
    with session_scope() as session:
        thane = session.scalar(select(Property).where(Property.property_code == "THN-0102"))
        assert thane.full_address == "102 Ghodbunder Road, Thane, Maharashtra 400607"
