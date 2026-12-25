"""What the database itself guarantees, and what survives a change of the encryption key.

The Postgres parts are skipped on SQLite; the checks on GitHub run both."""

import json
import os
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, OperationalError, ProgrammingError

from propdocs_core.config import SETTINGS
from propdocs_core.constants import PUBLIC_DOC_TYPES, DocStatus
from propdocs_core.db import ENGINE, SESSION_FACTORY, get_public_session, session_scope
from propdocs_core.models import Assignment, AuditLog, Document, Enquiry, PlatformEvent, Property, User

POSTGRES = pytest.mark.skipif(ENGINE.dialect.name != "postgresql", reason="only Postgres has these guarantees")


@pytest.fixture(scope="module")
def client() -> TestClient:
    from propdocs_api.main import APP
    from propdocs_engine.cli.run_pipeline import main as run_pipeline
    from propdocs_engine.cli.seed_all import main as seed_all

    seed_all()
    run_pipeline()
    return TestClient(APP)


@pytest.fixture
def public(client: TestClient):  # noqa: ANN201
    """A database session as the website's requests have it."""
    opened = get_public_session()
    yield next(opened)
    opened.close()


@POSTGRES
def test_the_database_hides_what_is_not_published(client: TestClient, public) -> None:  # noqa: ANN001
    with session_scope() as session:
        published = set(session.scalars(select(Assignment.document_id).where(Assignment.is_published.is_(True))))
        everything = session.scalar(select(func.count()).select_from(Assignment))
        hidden = session.scalar(select(Property.id).order_by(Property.id).limit(1))
        session.get(Property, hidden).is_listed = False
    assert public.scalar(text("SELECT current_user")) == SETTINGS.DB_PUBLIC_ROLE
    # No filter in any of these: a forgotten one must not matter.
    assert set(public.scalars(select(Assignment.document_id))) == published and len(published) < everything
    assert public.scalar(select(func.count()).select_from(Property).where(Property.id == hidden)) == 0
    assert set(public.scalars(select(Document.doc_type).distinct())) <= PUBLIC_DOC_TYPES
    with session_scope() as session:
        session.get(Property, hidden).is_listed = True


@POSTGRES
@pytest.mark.parametrize("question", [
    select(Document.text_excerpt), select(User.email), select(AuditLog.id), select(Enquiry.email),
    text('SELECT draft FROM "SITE_CONTENT"'), text('SELECT value FROM "APP_SETTINGS"'),
    text('UPDATE "ASSIGNMENTS" SET is_published = true'), text('DELETE FROM "ENQUIRIES"'),
])
def test_the_website_cannot_ask_for_anything_else(public, question) -> None:  # noqa: ANN001
    with pytest.raises(ProgrammingError, match="permission denied"):
        public.execute(question)


@POSTGRES
def test_the_role_does_not_stay_on_the_connection(public) -> None:  # noqa: ANN001
    public.execute(text("SELECT 1"))
    public.commit()
    with SESSION_FACTORY() as session:  # likely the same pooled connection
        assert session.scalar(text("SELECT current_user")) != SETTINGS.DB_PUBLIC_ROLE


@POSTGRES
@pytest.mark.parametrize("model", [AuditLog, PlatformEvent])
def test_history_cannot_be_rewritten_even_by_the_owner(client: TestClient, model) -> None:  # noqa: ANN001
    client.post("/api/auth/demo/ADMIN")
    for attempt in (f'UPDATE "{model.__tablename__}" SET actor = \'nobody\'', f'DELETE FROM "{model.__tablename__}"',
                    f'TRUNCATE "{model.__tablename__}"'):
        with SESSION_FACTORY() as session, pytest.raises(DBAPIError, match="append-only"):
            session.execute(text(attempt))


@POSTGRES
def test_services_work_with_a_login_that_owns_nothing(client: TestClient) -> None:
    with ENGINE.begin() as conn:
        conn.exec_driver_sql("DROP ROLE IF EXISTS pdr_test_service")
        conn.exec_driver_sql("CREATE ROLE pdr_test_service LOGIN PASSWORD 'test'")
        conn.exec_driver_sql(f'GRANT "{SETTINGS.DB_APP_ROLE}" TO pdr_test_service')
    script = """
import json
from fastapi.testclient import TestClient
from sqlalchemy import text
from propdocs_api.main import APP
from propdocs_core.db import ENGINE
api, out = TestClient(APP), {}
row = api.get("/api/admin/documents", params={"status": "NEEDS_REVIEW", "page_size": 1}).json()["items"][0]
long = "x" * 180 + "@northgate.example"
out["decide"] = api.post(f"/api/admin/documents/{row['id']}/assign", json={}, headers={"X-Actor": long}).status_code
out["website"] = api.get("/api/listings/properties").json()["total"]
out["security"] = api.get("/api/admin/system").json()["row_security"]["active"]
for name, sql in {"schema": 'ALTER TABLE "DOCUMENTS" ADD COLUMN x int', "history": 'DELETE FROM "AUDIT_LOG"',
                  "policy": 'DROP POLICY pdr_public ON "DOCUMENTS"'}.items():
    try:
        with ENGINE.begin() as conn:
            conn.execute(text(sql))
        out[name] = "allowed"
    except Exception as exc:
        out[name] = "refused"
print("RESULT " + json.dumps(out))
"""
    url = ENGINE.url.set(username="pdr_test_service", password="test").render_as_string(hide_password=False)
    done = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=120,
                          env={**os.environ, "PDR_DATABASE_URL": url, "PDR_MANAGE_SCHEMA": "false"})
    lines = [line for line in done.stdout.splitlines() if line.startswith("RESULT ")]
    assert lines, done.stderr[-2000:]
    out = json.loads(lines[0].removeprefix("RESULT "))
    assert out.pop("website") > 0
    assert out == {"decide": 200, "security": True, "schema": "refused", "history": "refused", "policy": "refused"}


@POSTGRES
def test_services_wait_for_a_schema_that_is_behind(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from propdocs_core import migrations

    migrations.wait_until_current(ENGINE, seconds=1)
    monkeypatch.setattr(migrations, "MIGRATIONS", (*migrations.MIGRATIONS, (999, "the next release", lambda _: None)))
    with pytest.raises(RuntimeError, match="needs 999"):
        migrations.wait_until_current(ENGINE, seconds=0)


def test_a_decision_and_its_effect_on_the_website_are_one(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from propdocs_api.services import review

    with session_scope() as session:
        doc_id = session.scalar(select(Assignment.document_id).where(Assignment.is_published.is_(True)).limit(1))

    def _power_cut(*_: object) -> None:
        raise OperationalError("COMMIT", {}, Exception("server closed the connection"))

    monkeypatch.setattr(review, "refresh_publication", _power_cut)
    with SESSION_FACTORY() as session, pytest.raises(OperationalError):
        review.discard(session, doc_id, "reviewer@test")
    with SESSION_FACTORY() as session:  # nothing happened, rather than half of it
        assert session.get(Document, doc_id).status != DocStatus.DISCARDED
        assert session.scalar(select(Assignment.is_published).where(Assignment.document_id == doc_id))
    monkeypatch.undo()
    with SESSION_FACTORY() as session:
        review.discard(session, doc_id, "reviewer@test")
    assert client.get(f"/api/listings/documents/{doc_id}/file").status_code == 404


def test_secrets_survive_a_change_of_key(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from propdocs_api.cli.rotate_secrets import rotate
    from propdocs_core.crypto import SecretUnreadableError, decrypt_secret
    from propdocs_core.models import IdentityProvider

    url, form = "/api/admin/platform/identity/google", {"hosted_domain": "northgate.example", "client_id": "x"}
    assert client.put(url, json={"config": form, "secret": "kept-safe"}).status_code == 200

    def stored() -> str:
        with SESSION_FACTORY() as session:
            return session.get(IdentityProvider, "GOOGLE").secret_encrypted

    old, new = SETTINGS.SECRET_KEY, "a-new-long-random-value-a-new-long-random-value"
    monkeypatch.setattr(SETTINGS, "SECRET_KEY", new)
    with pytest.raises(SecretUnreadableError):
        decrypt_secret(stored())
    monkeypatch.setattr(SETTINGS, "SECRET_KEY_PREVIOUS", old)
    with session_scope() as session:
        assert "sign-in, GOOGLE" in rotate(session, check=True)[0]
    with session_scope() as session:
        moved, lost = rotate(session)
    assert "sign-in, GOOGLE" in moved and not lost
    monkeypatch.setattr(SETTINGS, "SECRET_KEY_PREVIOUS", "")
    assert decrypt_secret(stored()) == "kept-safe"
    with session_scope() as session:
        assert rotate(session, check=True) == ([], [])
    monkeypatch.setattr(SETTINGS, "SECRET_KEY", old)  # leave the shared test database as it was
    monkeypatch.setattr(SETTINGS, "SECRET_KEY_PREVIOUS", new)
    with session_scope() as session:
        rotate(session)
