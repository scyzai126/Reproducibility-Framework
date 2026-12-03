"""The one-time code rules: expiry, single use, the miss cap, replacement, request limits."""

import pytest

from app.auth import codes
from app.auth.codes import CodeStore, RateLimited, allowed_emails, is_allowed, normalize_email
from app.config import settings

EMAIL = "someone@example.org"


class _Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock():
    return _Clock()


@pytest.fixture
def store(clock):
    return CodeStore(clock=clock)


def _wrong(code: str) -> str:
    return f"{(int(code) + 1) % 10**codes.CODE_DIGITS:0{codes.CODE_DIGITS}d}"


def test_email_is_trimmed_and_lowercased():
    assert normalize_email("  Some.One@Yale.EDU ") == "some.one@yale.edu"


def test_the_approved_list_ignores_case_spaces_and_empty_items(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_ALLOWED_EMAILS", " A@yale.edu, ,b@example.org,")
    assert allowed_emails() == {"a@yale.edu", "b@example.org"}
    assert is_allowed("a@YALE.edu ")
    assert not is_allowed("c@yale.edu")


def test_an_empty_list_approves_nobody(monkeypatch):
    monkeypatch.setattr(settings, "AUTH_ALLOWED_EMAILS", "")
    assert not is_allowed("")
    assert not is_allowed(EMAIL)


def test_a_code_is_six_digits_and_works_once(store):
    code = store.issue(EMAIL)
    assert len(code) == codes.CODE_DIGITS and code.isdigit()
    assert store.verify(EMAIL, code)
    assert not store.verify(EMAIL, code)


def test_a_code_is_tied_to_its_address(store):
    code = store.issue(EMAIL)
    assert not store.verify("other@example.org", code)
    assert store.verify(EMAIL, code)


def test_a_code_expires(store, clock, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_CODE_TTL_MINUTES", 10)
    code = store.issue(EMAIL)
    clock.now += 10 * 60
    assert not store.verify(EMAIL, code)


def test_a_code_still_works_just_before_it_expires(store, clock, monkeypatch):
    monkeypatch.setattr(settings, "AUTH_CODE_TTL_MINUTES", 10)
    code = store.issue(EMAIL)
    clock.now += 10 * 60 - 1
    assert store.verify(EMAIL, code)


def test_a_new_code_replaces_the_old_one(store):
    old = store.issue(EMAIL)
    new = store.issue(EMAIL)
    if old != new:  # one time in a million they are the same six digits
        assert not store.verify(EMAIL, old)
    assert store.verify(EMAIL, new)


def test_too_many_misses_kill_the_code(store):
    code = store.issue(EMAIL)
    for _ in range(codes.MAX_ATTEMPTS):
        assert not store.verify(EMAIL, _wrong(code))
    assert not store.verify(EMAIL, code)


def test_fewer_misses_leave_the_code_alive(store):
    code = store.issue(EMAIL)
    for _ in range(codes.MAX_ATTEMPTS - 1):
        assert not store.verify(EMAIL, _wrong(code))
    assert store.verify(EMAIL, code)


def test_a_second_request_inside_the_cooldown_is_refused(store, clock):
    store.note_request(EMAIL)
    clock.now += codes.REQUEST_COOLDOWN_S - 1
    with pytest.raises(RateLimited):
        store.note_request(EMAIL)
    clock.now += 1
    store.note_request(EMAIL)


def test_the_hourly_limit_is_per_address_and_lifts_after_an_hour(store, clock):
    for _ in range(codes.REQUESTS_PER_HOUR):
        store.note_request(EMAIL)
        clock.now += codes.REQUEST_COOLDOWN_S
    with pytest.raises(RateLimited):
        store.note_request(EMAIL)
    store.note_request("other@example.org")
    clock.now += 3600
    store.note_request(EMAIL)


def test_the_request_history_is_bounded(store, monkeypatch):
    monkeypatch.setattr(codes, "MAX_TRACKED_EMAILS", 3)
    for i in range(10):
        store.note_request(f"user{i}@example.org")
    assert len(store._requests) == 3
