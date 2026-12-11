"""The sliding-window limiter and the limits on the sign-in routes."""

from itertools import count

import pytest

from app import dependencies
from app.config import settings
from app.utils.rate_limit import InMemoryRateLimiter
from tests.helpers import sign_up, submit_code


@pytest.fixture(autouse=True)
def limits_on(monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", True)


def test_allows_up_to_the_limit_then_blocks():
    limiter = InMemoryRateLimiter()
    results = [limiter.allow("s", "k", 3, 60, now=100.0) for _ in range(4)]
    assert results == [True, True, True, False]


def test_window_slides():
    limiter = InMemoryRateLimiter()
    assert limiter.allow("s", "k", 1, 60, now=100.0)
    assert not limiter.allow("s", "k", 1, 60, now=159.9)
    assert limiter.allow("s", "k", 1, 60, now=160.0)


def test_keys_and_scopes_are_independent():
    limiter = InMemoryRateLimiter()
    assert limiter.allow("s", "a", 1, 60, now=0.0)
    assert limiter.allow("s", "b", 1, 60, now=0.0)
    assert limiter.allow("other", "a", 1, 60, now=0.0)


def test_sign_in_requests_are_limited_per_ip_with_friendly_page(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_otp_request_requests", 2)
    for i in range(2):
        client.post("/auth/sign-in", data={"email": f"u{i}@example.com"})

    response = client.post("/auth/sign-in", data={"email": "u9@example.com"})
    assert response.status_code == 429
    assert "text/html" in response.headers["content-type"]
    assert "Too many attempts" in response.text


def test_code_guesses_are_limited_per_email(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_otp_verify_requests", 2)
    sign_up(client)
    # Every guess comes from a new IP, so only the per-email limit can trip.
    fresh_ips = count()
    monkeypatch.setattr(
        dependencies, "client_ip", lambda _: f"10.0.0.{next(fresh_ips)}"
    )
    statuses = [submit_code(client, "000000").status_code for _ in range(3)]
    assert statuses == [400, 400, 429]


def test_limits_can_be_switched_off(client, monkeypatch):
    monkeypatch.setattr(settings, "rate_limit_enabled", False)
    monkeypatch.setattr(settings, "rate_limit_otp_request_requests", 1)
    for _ in range(3):
        response = client.post("/auth/sign-in", data={"email": "a@example.com"})
        assert response.status_code != 429
