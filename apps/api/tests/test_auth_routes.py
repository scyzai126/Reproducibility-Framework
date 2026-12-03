"""The login flow over HTTP, and the guard it puts on every /agent route."""

import pytest
from fastapi.testclient import TestClient

from app.api import auth_routes
from app.auth import mailer
from app.auth.codes import CodeStore
from app.auth.session import COOKIE_NAME, make_session_token, require_user
from app.config import settings
from app.main import app

APPROVED = "member@yale.edu"
OUTSIDER = "stranger@example.org"
# A cheap /agent route that reads files and never calls a model.
GUARDED = "/agent/assay-papers"


class _Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock():
    return _Clock()


@pytest.fixture
def sent(monkeypatch, clock):
    """Real guard, a fresh code store, an approved list of one, and a mailer that records."""
    app.dependency_overrides.pop(require_user, None)
    monkeypatch.setattr(settings, "AUTH_ALLOWED_EMAILS", APPROVED)
    monkeypatch.setattr(auth_routes, "store", CodeStore(clock=clock))
    outbox: list[tuple[str, str]] = []

    async def _record(email: str, code: str) -> None:
        outbox.append((email, code))

    monkeypatch.setattr(mailer, "send_login_code", _record)
    return outbox


@pytest.fixture
def client(sent):
    # https, because the session cookie is Secure and would not be sent back over http.
    return TestClient(app, base_url="https://testserver")


def _sign_in(client, sent, email=APPROVED):
    assert client.post("/auth/request-code", json={"email": email}).status_code == 200
    return client.post("/auth/verify", json={"email": email, "code": sent[-1][1]})


def test_an_approved_address_is_sent_a_code_and_signs_in_with_it(client, sent):
    response = _sign_in(client, sent, email="  Member@Yale.edu ")
    assert response.status_code == 200
    assert response.json() == {"email": APPROVED}
    assert sent[0][0] == APPROVED
    assert client.get("/auth/me").json() == {"email": APPROVED}


def test_the_session_cookie_is_httponly_secure_and_lax(client, sent):
    header = _sign_in(client, sent).headers["set-cookie"].lower()
    assert header.startswith(f"{COOKIE_NAME}=")
    assert "httponly" in header and "secure" in header and "samesite=lax" in header


def test_an_unapproved_address_gets_the_same_answer_and_no_email(client, sent):
    approved = client.post("/auth/request-code", json={"email": APPROVED})
    outsider = client.post("/auth/request-code", json={"email": OUTSIDER})
    assert outsider.status_code == approved.status_code == 200
    assert outsider.json() == approved.json()
    assert [email for email, _ in sent] == [APPROVED]


def test_an_unapproved_address_cannot_verify(client, sent):
    client.post("/auth/request-code", json={"email": OUTSIDER})
    response = client.post("/auth/verify", json={"email": OUTSIDER, "code": "000000"})
    assert response.status_code == 401


def test_a_wrong_code_is_refused_and_sets_no_cookie(client, sent):
    client.post("/auth/request-code", json={"email": APPROVED})
    wrong = f"{(int(sent[-1][1]) + 1) % 1_000_000:06d}"
    response = client.post("/auth/verify", json={"email": APPROVED, "code": wrong})
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired code"
    assert "set-cookie" not in response.headers
    assert client.get("/auth/me").status_code == 401


def test_an_expired_code_is_refused(client, sent, clock):
    client.post("/auth/request-code", json={"email": APPROVED})
    clock.now += settings.AUTH_CODE_TTL_MINUTES * 60
    response = client.post("/auth/verify", json={"email": APPROVED, "code": sent[-1][1]})
    assert response.status_code == 401


def test_a_code_cannot_be_used_twice(client, sent):
    assert _sign_in(client, sent).status_code == 200
    again = client.post("/auth/verify", json={"email": APPROVED, "code": sent[-1][1]})
    assert again.status_code == 401


def test_asking_again_straight_away_is_rate_limited_for_any_address(client, sent):
    for email in (APPROVED, OUTSIDER):
        assert client.post("/auth/request-code", json={"email": email}).status_code == 200
        assert client.post("/auth/request-code", json={"email": email}).status_code == 429
    assert len(sent) == 1


def test_agent_routes_need_a_session(client, sent):
    assert client.get(GUARDED).status_code == 401
    assert client.get("/health").status_code == 200
    _sign_in(client, sent)
    assert client.get(GUARDED).status_code == 200


def test_every_agent_route_carries_the_guard():
    guarded = [route for route in app.routes if getattr(route, "path", "").startswith("/agent")]
    assert guarded
    for route in guarded:
        assert any(dep.call is require_user for dep in route.dependant.dependencies), route.path


def test_logout_ends_the_session(client, sent):
    _sign_in(client, sent)
    assert client.post("/auth/logout").status_code == 200
    assert client.get("/auth/me").status_code == 401
    assert client.get(GUARDED).status_code == 401


def test_an_address_taken_off_the_list_is_refused_despite_its_cookie(client, sent, monkeypatch):
    _sign_in(client, sent)
    monkeypatch.setattr(settings, "AUTH_ALLOWED_EMAILS", "someone.else@yale.edu")
    assert client.get("/auth/me").status_code == 401
    assert client.get(GUARDED).status_code == 401


def test_a_forged_or_altered_cookie_is_refused(client, sent):
    token = make_session_token(APPROVED)
    for bad in ("not-a-token", token[:-2] + ("AA" if not token.endswith("AA") else "BB")):
        client.cookies.set(COOKIE_NAME, bad)
        assert client.get("/auth/me").status_code == 401


def test_a_session_older_than_its_lifetime_is_refused(client, sent, monkeypatch):
    _sign_in(client, sent)
    monkeypatch.setattr(settings, "AUTH_SESSION_DAYS", -1)
    assert client.get("/auth/me").status_code == 401
