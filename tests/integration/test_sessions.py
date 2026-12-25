"""Sessions that can be ended, the second step, tokens with an end, requests from other sites, and provisioning."""

import time
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update

from propdocs_core.config import SETTINGS
from propdocs_core.db import session_scope
from propdocs_core.models import ApiToken, User, UserSession


@pytest.fixture(autouse=True)
def _demo(monkeypatch: pytest.MonkeyPatch) -> None:
    import propdocs_api.main  # noqa: F401  (starts as a demo; production would refuse these settings)

    monkeypatch.setattr(SETTINGS, "DEMO_LOGIN", True)
    monkeypatch.setattr(SETTINGS, "ENVIRONMENT", "production")  # sign-in is required, no headers are believed


def _browser(role: str = "ADMIN") -> TestClient:
    from propdocs_api.main import APP

    browser = TestClient(APP, follow_redirects=False)
    assert browser.post(f"/api/auth/demo/{role}").status_code == 200
    return browser


def _id(browser: TestClient, admin: TestClient) -> int:
    email = browser.get("/api/auth/me").json()["user"]["email"]
    return admin.get("/api/admin/platform/users", params={"q": email}).json()["items"][0]["id"]


def _code(secret: str, steps: int = 0) -> str:
    import base64

    from cryptography.hazmat.primitives.hashes import SHA1
    from cryptography.hazmat.primitives.twofactor.totp import TOTP

    return TOTP(base64.b32decode(secret), 6, SHA1(), 30).generate(time.time() + 30 * steps).decode()


# ---- sessions ------------------------------------------------------------------------------------------------


def test_taking_access_away_works_on_the_next_click() -> None:
    admin, editor = _browser(), _browser("WEBSITE_EDITOR")
    person = _id(editor, admin)
    assert editor.get("/api/admin/enquiries").status_code == 200
    admin.patch(f"/api/admin/platform/users/{person}", json={"role": "DOCUMENT_MANAGER"})
    assert editor.get("/api/admin/enquiries").status_code == 403  # the same session, the new role
    admin.patch(f"/api/admin/platform/users/{person}", json={"active": False, "role": "WEBSITE_EDITOR"})
    assert editor.get("/api/admin/enquiries").status_code == 401
    admin.patch(f"/api/admin/platform/users/{person}", json={"active": True})
    assert editor.get("/api/admin/enquiries").status_code == 401  # giving access back revives no old browser


def test_signing_out_ends_the_session_and_not_only_the_cookie() -> None:
    browser, copy = _browser(), _browser()
    copy.cookies.clear()
    copy.cookies.update(browser.cookies)
    assert copy.get("/api/admin/documents").status_code == 200
    browser.post("/api/auth/logout")
    assert copy.get("/api/admin/documents").status_code == 401


def test_sign_out_everywhere() -> None:
    laptop, phone, other = _browser("DOCUMENT_MANAGER"), _browser("DOCUMENT_MANAGER"), _browser()
    laptop.post("/api/auth/logout", params={"everywhere": True})
    assert phone.get("/api/admin/documents").status_code == 401
    assert other.get("/api/admin/documents").status_code == 200
    phone = _browser("DOCUMENT_MANAGER")
    assert other.post(f"/api/admin/platform/users/{_id(phone, other)}/sign-out").json()["ended"] == 1
    assert phone.get("/api/admin/documents").status_code == 401


def test_sessions_end_when_idle_and_after_their_time() -> None:
    long_ago = datetime.now(UTC) - timedelta(minutes=SETTINGS.SESSION_IDLE_MINUTES + 1)
    for change in ({"last_seen_at": long_ago}, {"expires_at": long_ago}):
        browser = _browser()
        with session_scope() as session:
            newest = session.scalar(select(UserSession.id).order_by(UserSession.id.desc()).limit(1))
            session.execute(update(UserSession).where(UserSession.id == newest).values(**change))
        assert browser.get("/api/admin/documents").status_code == 401


def test_only_the_hash_of_a_session_is_stored() -> None:
    browser = _browser()
    with session_scope() as session:
        assert browser.cookies["pdr_session"] not in set(session.scalars(select(UserSession.token_hash)))


# ---- the second step -----------------------------------------------------------------------------------------


@pytest.fixture
def forget_phones():  # noqa: ANN201
    yield
    with session_scope() as session:
        session.execute(update(User).values(totp_secret_encrypted=None, totp_confirmed_at=None, totp_last_step=None,
                                            recovery_hashes=None))


@pytest.mark.usefixtures("forget_phones")
def test_administrators_set_up_a_second_step_and_then_need_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "SECOND_FACTOR", "ADMINS")
    assert _browser("WEBSITE_EDITOR").get("/api/auth/me").json()["signed_in"]  # the policy is about administrators

    first = _browser()
    assert first.get("/api/auth/me").json()["second_step"] == "SET_UP"
    assert first.get("/api/admin/documents").status_code == 401  # not signed in yet, whatever the cookie says
    shown = first.post("/api/auth/second-step/begin").json()
    assert shown["qr"].startswith("data:image/svg+xml")
    assert first.post("/api/auth/second-step", json={"code": "000000"}).status_code == 422
    before = first.cookies["pdr_session"]
    done = first.post("/api/auth/second-step", json={"code": _code(shown["secret"])}).json()
    assert done["signed_in"] and len(done["recovery_codes"]) == 10
    assert first.cookies["pdr_session"] != before  # a token seen before the second step is worth nothing
    assert first.get("/api/admin/documents").status_code == 200
    with session_scope() as session:
        assert shown["secret"] not in str(session.scalars(select(User.totp_secret_encrypted)).all())

    second = _browser()
    assert second.get("/api/auth/me").json()["second_step"] == "ENTER_CODE"
    assert second.post("/api/auth/second-step/begin").status_code == 409  # a stolen password cannot add its own phone
    used = second.post("/api/auth/second-step", json={"code": _code(shown["secret"])})
    assert used.status_code == 422  # the code that was just used
    assert second.post("/api/auth/second-step", json={"code": _code(shown["secret"], 1)}).status_code == 200

    lost = _browser()
    spare = done["recovery_codes"][0].lower()
    assert lost.post("/api/auth/second-step", json={"code": spare}).status_code == 200
    assert lost.get("/api/admin/documents").status_code == 200


@pytest.mark.usefixtures("forget_phones")
def test_a_recovery_code_works_once_and_an_administrator_can_reset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SETTINGS, "SECOND_FACTOR", "OFF")
    admin, person = _browser(), _browser("DOCUMENT_MANAGER")
    shown = person.post("/api/auth/second-step/begin").json()  # nobody asked for it; they want it
    codes = person.post("/api/auth/second-step", json={"code": _code(shown["secret"])}).json()["recovery_codes"]
    again = _browser("DOCUMENT_MANAGER")
    assert again.get("/api/auth/me").json()["second_step"] == "ENTER_CODE"  # whoever has one is always asked
    assert again.post("/api/auth/second-step", json={"code": codes[0]}).status_code == 200
    third = _browser("DOCUMENT_MANAGER")
    assert third.post("/api/auth/second-step", json={"code": codes[0]}).status_code == 422
    assert admin.delete(f"/api/admin/platform/users/{_id(person, admin)}/second-factor").status_code == 200
    assert person.get("/api/admin/documents").status_code == 401
    assert _browser("DOCUMENT_MANAGER").get("/api/auth/me").json()["signed_in"]


@pytest.mark.usefixtures("forget_phones")
def test_guessing_codes_is_slow(monkeypatch: pytest.MonkeyPatch) -> None:
    from propdocs_api.identity import second_factor

    monkeypatch.setattr(second_factor, "TRIES", 0)
    browser = _browser("WEBSITE_EDITOR")
    browser.post("/api/auth/second-step/begin")
    answer = browser.post("/api/auth/second-step", json={"code": "123456"})
    assert answer.status_code == 422 and "too many" in answer.json()["detail"]


# ---- other sites, tokens -------------------------------------------------------------------------------------


def test_another_website_cannot_use_a_signed_in_browser() -> None:
    admin = _browser()
    for headers in ({"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"},
                    {"Origin": "https://evil.example"}, {"Origin": "http://localhost:5174"}):
        assert admin.post("/api/auth/logout", headers=headers).status_code == 403, headers
    assert admin.get("/api/admin/documents", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 200
    ours = {"Sec-Fetch-Site": "same-origin", "Origin": SETTINGS.ADMIN_PUBLIC_URL}
    assert admin.post("/api/auth/logout", headers=ours).status_code == 303


def test_tokens_end_and_have_one_purpose() -> None:
    admin = _browser()
    make = lambda **more: admin.post("/api/admin/platform/tokens", json={"label": "t", **more})  # noqa: E731
    assert make(days=9999).status_code == 422
    mcp, scim = make(days=1).json(), make(scope="SCIM").json()
    ask = lambda token, path: admin.get(path, headers={"Authorization": f"Bearer {token}"}).status_code  # noqa: E731
    assert ask(scim["token"], "/scim/v2/Users") == 200
    assert ask(mcp["token"], "/scim/v2/Users") == 401 and ask(scim["token"], "/platform/mcp") == 401
    with session_scope() as session:
        session.execute(update(ApiToken).where(ApiToken.id == scim["id"])
                        .values(expires_at=datetime.now(UTC) - timedelta(seconds=1)))
    assert ask(scim["token"], "/scim/v2/Users") == 401


def test_a_token_outlives_a_change_of_the_secret_key(monkeypatch: pytest.MonkeyPatch) -> None:
    token = _browser().post("/api/admin/platform/tokens", json={"label": "t", "scope": "SCIM"}).json()["token"]
    from propdocs_api.main import APP

    ask = lambda: TestClient(APP).get("/scim/v2/Users", headers={"Authorization": f"Bearer {token}"})  # noqa: E731
    old = SETTINGS.SECRET_KEY
    monkeypatch.setattr(SETTINGS, "SECRET_KEY", "another-long-random-value-another-long-random-value")
    assert ask().status_code == 401
    monkeypatch.setattr(SETTINGS, "SECRET_KEY_PREVIOUS", old)
    assert ask().status_code == 200


# ---- provisioning --------------------------------------------------------------------------------------------


def test_the_directory_creates_changes_and_removes_people() -> None:
    from propdocs_api.identity.session import issue_session
    from propdocs_api.main import APP

    token = _browser().post("/api/admin/platform/tokens", json={"label": "Okta", "scope": "SCIM"}).json()["token"]
    scim = TestClient(APP, headers={"Authorization": f"Bearer {token}"})
    find = lambda: scim.get("/scim/v2/Users", params={"filter": 'userName eq "New.Person@northgate.example"'})  # noqa: E731,E501
    assert find().json()["totalResults"] == 0
    body = {"schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"], "userName": "New.Person@northgate.example",
            "externalId": "00u1", "name": {"givenName": "New", "familyName": "Person"}, "active": True}
    made = scim.post("/scim/v2/Users", json=body)
    assert made.status_code == 201 and made.headers["content-type"] == "application/scim+json"
    where = f"/scim/v2/Users/{made.json()['id']}"
    again = scim.post("/scim/v2/Users", json=body)
    assert again.status_code == 409 and again.json()["scimType"] == "uniqueness"
    assert find().json()["Resources"][0]["displayName"] == "New Person"

    with session_scope() as session:  # they sign in
        from starlette.requests import Request
        from starlette.responses import Response

        issue_session(session, Request({"type": "http", "headers": [], "client": ("10.0.0.1", 1)}), Response(),
                      session.get(User, int(made.json()["id"])), "OIDC")
    entra = {"schemas": [], "Operations": [{"op": "Replace", "path": "active", "value": "False"}]}
    assert scim.patch(where, json=entra).json()["active"] is False
    with session_scope() as session:
        rows = session.scalars(select(UserSession.revoked_at).where(UserSession.user_id == int(made.json()["id"])))
        assert all(rows.all())
    okta = {"schemas": [], "Operations": [{"op": "replace", "value": {"active": True, "department": "Leasing"}}]}
    assert scim.patch(where, json=okta).json()["active"] is True
    assert scim.delete(where).status_code == 204
    assert scim.get(where).json()["active"] is False  # kept for the history, without access
    assert scim.get("/scim/v2/Users/999999").status_code == 404
    assert scim.get("/scim/v2/Users", params={"filter": 'title co "x"'}).json()["scimType"] == "invalidFilter"


def test_the_first_real_person_administers_even_when_the_directory_made_the_account() -> None:
    from propdocs_api.identity import accounts

    with session_scope() as session:
        session.execute(update(User).where(User.provider.not_in(accounts.NOT_REAL_PEOPLE)).values(
            role="DOCUMENT_MANAGER"))
        session.add(User(email="first@northgate.example", provider="SCIM", subject="1", role="DOCUMENT_MANAGER"))
        session.flush()
        assert accounts.admit(session, "OIDC", "first@northgate.example", "First", "1").role == "ADMIN"
        assert accounts.admit(session, "OIDC", "second@northgate.example", "Second", "2").role == "DOCUMENT_MANAGER"
        session.rollback()
