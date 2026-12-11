"""The Resend integration, with the HTTP call replaced."""

import httpx
import pytest

from app.config import settings
from app.integrations import email
from app.integrations.email import EmailError


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setattr(settings, "email_enabled", True)
    monkeypatch.setattr(settings, "resend_api_key", "re_test")
    monkeypatch.setattr(email.time, "sleep", lambda _: None)


@pytest.fixture
def resend(monkeypatch):
    """Queue fake responses (or exceptions) for _post_to_resend."""
    calls: list[dict] = []
    replies: list = []

    def fake_post(payload: dict) -> httpx.Response:
        calls.append(payload)
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return httpx.Response(reply)

    monkeypatch.setattr(email, "_post_to_resend", fake_post)
    return calls, replies


def _send() -> None:
    email.send_email(to="a@example.com", subject="Hi", html="<p>Hi</p>", text="Hi")


def test_disabled_email_raises(monkeypatch):
    monkeypatch.setattr(settings, "email_enabled", False)
    with pytest.raises(EmailError, match="disabled"):
        _send()


def test_missing_api_key_raises(monkeypatch):
    monkeypatch.setattr(settings, "email_enabled", True)
    monkeypatch.setattr(settings, "resend_api_key", "  ")
    with pytest.raises(EmailError, match="RESEND_API_KEY"):
        _send()


def test_sends_the_expected_payload(configured, resend):
    calls, replies = resend
    replies.append(200)
    _send()
    assert calls == [
        {
            "from": settings.email_from,
            "to": ["a@example.com"],
            "subject": "Hi",
            "html": "<p>Hi</p>",
            "text": "Hi",
        }
    ]


def test_retries_once_on_server_error(configured, resend):
    calls, replies = resend
    replies.extend([503, 200])
    _send()
    assert len(calls) == 2


def test_retries_once_on_timeout_then_gives_up(configured, resend):
    calls, replies = resend
    replies.extend([httpx.ReadTimeout("slow"), httpx.ReadTimeout("slow")])
    with pytest.raises(EmailError, match="timed out"):
        _send()
    assert len(calls) == email.MAX_ATTEMPTS


def test_does_not_retry_client_errors(configured, resend):
    calls, replies = resend
    replies.append(422)
    with pytest.raises(EmailError, match="422"):
        _send()
    assert len(calls) == 1


def test_code_email_escapes_html_but_not_text(monkeypatch):
    sent = {}
    monkeypatch.setattr(email, "send_email", lambda **kwargs: sent.update(kwargs))
    email.send_sign_in_code(to="a@example.com", username="<b>O'Neil</b>", code="123456")

    assert "&lt;b&gt;" in sent["html"]
    assert "<b>O'Neil</b>" in sent["text"]
    assert "123456" in sent["html"]
    assert "code is: 123456" in sent["text"]
