"""The login-code email: what goes to SMTP, the no-SMTP fallback, and failing quietly."""

import asyncio
import logging
import smtplib

import pytest

from app.auth import mailer
from app.config import settings


class _FakeSMTP:
    instances: list["_FakeSMTP"] = []

    def __init__(self, host, port, **kwargs):
        self.host, self.port = host, port
        self.calls: list[str] = []
        self.login_args = None
        self.message = None
        _FakeSMTP.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def starttls(self, context=None):
        self.calls.append("starttls")

    def login(self, user, password):
        self.calls.append("login")
        self.login_args = (user, password)

    def send_message(self, message):
        self.calls.append("send")
        self.message = message


@pytest.fixture
def smtp(monkeypatch):
    _FakeSMTP.instances = []
    monkeypatch.setattr(smtplib, "SMTP", _FakeSMTP)
    monkeypatch.setattr(smtplib, "SMTP_SSL", _FakeSMTP)
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.example.org")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_USER", "sender@example.org")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "app-password")
    monkeypatch.setattr(settings, "SMTP_FROM", "")
    return _FakeSMTP.instances


def _send(email="member@yale.edu", code="438902"):
    asyncio.run(mailer.send_login_code(email, code))


def test_the_code_goes_out_over_starttls_after_logging_in(smtp):
    _send()
    (sent,) = smtp
    assert (sent.host, sent.port) == ("smtp.example.org", 587)
    assert sent.calls == ["starttls", "login", "send"]
    assert sent.login_args == ("sender@example.org", "app-password")
    assert sent.message["To"] == "member@yale.edu"
    assert sent.message["From"] == "sender@example.org"
    assert "438902" in sent.message["Subject"]
    assert "438902" in sent.message.get_content()


def test_port_465_uses_implicit_tls_and_no_starttls(smtp, monkeypatch):
    monkeypatch.setattr(settings, "SMTP_PORT", 465)
    _send()
    assert smtp[0].calls == ["login", "send"]


def test_smtp_from_overrides_the_account_as_sender(smtp, monkeypatch):
    monkeypatch.setattr(settings, "SMTP_FROM", "Reproducibility <no-reply@example.org>")
    _send()
    assert smtp[0].message["From"] == "Reproducibility <no-reply@example.org>"


def test_without_a_host_nothing_is_sent_and_the_code_is_logged(smtp, monkeypatch, caplog):
    monkeypatch.setattr(settings, "SMTP_HOST", "")
    with caplog.at_level(logging.WARNING, logger=mailer.logger.name):
        _send()
    assert smtp == []
    assert "438902" in caplog.text


def test_a_failed_send_is_logged_and_does_not_raise(smtp, monkeypatch, caplog):
    def _refuse(self, message):
        raise smtplib.SMTPException("relay refused")

    monkeypatch.setattr(_FakeSMTP, "send_message", _refuse)
    with caplog.at_level(logging.ERROR, logger=mailer.logger.name):
        _send()
    assert "Could not send the login code" in caplog.text
