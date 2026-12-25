"""SAML sign-in: the right answer gets in, and each way of forging or reusing one does not."""

import base64
import zlib
from urllib.parse import parse_qs, urlparse

import pytest
from fastapi.testclient import TestClient
from lxml import etree

from .directory import ENTITY, SSO_URL, TWO_FACTORS, Directory

ACS = "http://localhost:8081/api/auth/saml/acs"
AUDIENCE = "http://localhost:8081/api/auth/saml/metadata"
OURS, STRANGER = Directory(), Directory()
CONFIG = {"idp_entity_id": ENTITY, "sso_url": SSO_URL, "certificate": OURS.certificate,
          "allowed_domains": "northgate.example"}


@pytest.fixture(scope="module")
def app():  # noqa: ANN201
    from propdocs_api.main import APP

    admin = TestClient(APP)
    url = "/api/admin/platform/identity/saml"
    assert admin.put(url, json={"config": {**CONFIG, "certificate": "nonsense"}, "enabled": True}).status_code == 422
    assert admin.put(url, json={"config": CONFIG, "enabled": False}).status_code == 200
    tested = admin.post(f"{url}/test", json={"config": CONFIG}).json()
    assert tested["ok"], tested
    assert admin.put(url, json={"config": CONFIG, "enabled": True}).json()["enabled"]
    return APP


def _start(app) -> tuple[TestClient, str]:  # noqa: ANN001
    """A browser that has just been sent to the directory, and the id of its request."""
    browser = TestClient(app, base_url="https://testserver", follow_redirects=False)  # the cookie is a secure one
    sent = browser.get("/api/auth/login/saml")
    assert sent.status_code == 303 and sent.headers["location"].startswith(SSO_URL)
    packed = parse_qs(urlparse(sent.headers["location"]).query)["SAMLRequest"][0]
    request = etree.fromstring(zlib.decompress(base64.b64decode(packed), -15))
    assert request.get("AssertionConsumerServiceURL") == ACS
    assert "samesite=none" in sent.headers["set-cookie"].lower() and "secure" in sent.headers["set-cookie"].lower()
    return browser, request.get("ID")


def _answer(browser: TestClient, saml: str) -> str:
    done = browser.post("/api/auth/saml/acs", data={"SAMLResponse": saml},
                        headers={"Origin": "https://directory.example", "Sec-Fetch-Site": "cross-site"})
    assert done.status_code == 303
    return done.headers["location"]


def _refusal(location: str) -> str:
    """Why it was refused: every test names its reason, or a broken directory would make them all pass."""
    return parse_qs(urlparse(location).query)["error"][0]


def test_a_signed_answer_signs_the_person_in(app) -> None:  # noqa: ANN001
    browser, request_id = _start(app)
    assert _answer(browser, OURS.answer(request_id, ACS, AUDIENCE)) == "http://localhost:8081/"
    user = browser.get("/api/auth/me").json()["user"]
    assert user["email"] == "saml.person@northgate.example" and user["name"] == "Sam L. Person"
    assert user["provider"] == "SAML"


@pytest.mark.parametrize(("reason", "change"), [
    ("not signed", {"sign": False}),
    ("not a valid audience", {"audience": "https://other.example"}),
    ("expired", {"minutes_ago": 60}),
    ("domain", {"email": "someone@elsewhere.example"}),
])
def test_wrong_answers_are_refused(app, reason: str, change: dict) -> None:  # noqa: ANN001
    browser, request_id = _start(app)
    settings = {"audience": AUDIENCE, **change}
    assert reason in _refusal(_answer(browser, OURS.answer(request_id, ACS, **settings)))
    assert not browser.get("/api/auth/me").json()["signed_in"]


def test_a_strangers_signature_is_refused(app) -> None:  # noqa: ANN001
    browser, request_id = _start(app)
    assert "Signature validation failed" in _refusal(_answer(browser, STRANGER.answer(request_id, ACS, AUDIENCE)))


def test_an_answer_changed_after_signing_is_refused(app) -> None:  # noqa: ANN001
    browser, request_id = _start(app)
    good = base64.b64decode(OURS.answer(request_id, ACS, AUDIENCE))
    forged = base64.b64encode(good.replace(b"saml.person@", b"boss.person@")).decode()
    assert "Signature validation failed" in _refusal(_answer(browser, forged))


def test_an_answer_works_once_and_only_in_its_own_browser(app) -> None:  # noqa: ANN001
    browser, request_id = _start(app)
    answer = OURS.answer(request_id, ACS, AUDIENCE)
    other, _ = _start(app)
    assert "InResponseTo" in _refusal(_answer(other, answer))  # another browser's request
    nobody = TestClient(app, base_url="https://testserver", follow_redirects=False)
    assert "started elsewhere" in _refusal(_answer(nobody, answer))
    cookies = dict(browser.cookies)
    assert "error" not in _answer(browser, answer)
    replay = TestClient(app, base_url="https://testserver", cookies=cookies, follow_redirects=False)
    assert "already used" in _refusal(_answer(replay, answer))


def test_the_directory_can_vouch_for_a_second_factor(app, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: ANN001
    from propdocs_core.config import SETTINGS

    monkeypatch.setattr(SETTINGS, "SECOND_FACTOR", "EVERYONE")
    browser, request_id = _start(app)
    _answer(browser, OURS.answer(request_id, ACS, AUDIENCE))
    assert browser.get("/api/auth/me").json()["second_step"] == "SET_UP"
    browser, request_id = _start(app)
    _answer(browser, OURS.answer(request_id, ACS, AUDIENCE, context=TWO_FACTORS))
    assert browser.get("/api/auth/me").json()["signed_in"]


def test_metadata_describes_this_console(app) -> None:  # noqa: ANN001
    page = TestClient(app).get("/api/auth/saml/metadata")
    assert page.headers["content-type"].startswith("application/samlmetadata+xml")
    assert ACS in page.text and AUDIENCE in page.text
