"""Tokens, code helpers, form schemas and settings, without a database."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.config import Settings
from app.schemas.auth import SignUpForm, VerifyCodeForm
from app.security import (
    create_access_token,
    generate_sign_in_code,
    hash_sign_in_code,
    is_safe_next_path,
    sign_in_code_matches,
    verify_access_token,
)
from app.utils.forms import validate_form


def test_access_token_round_trip():
    user_id = uuid.uuid4()
    assert verify_access_token(create_access_token(user_id)) == user_id


def test_expired_or_garbage_token_is_rejected():
    long_ago = datetime.now(UTC) - timedelta(days=1)
    assert verify_access_token(create_access_token(uuid.uuid4(), now=long_ago)) is None
    assert verify_access_token("not.a.token") is None


def test_generated_codes_are_six_digits():
    codes = {generate_sign_in_code() for _ in range(200)}
    assert all(len(c) == 6 and c.isdigit() for c in codes)
    assert len(codes) > 1


def test_code_hash_is_bound_to_the_user():
    alice, bob = uuid.uuid4(), uuid.uuid4()
    code_hash = hash_sign_in_code(alice, "123456")
    assert sign_in_code_matches(alice, "123456", code_hash)
    assert not sign_in_code_matches(bob, "123456", code_hash)
    assert not sign_in_code_matches(alice, "123457", code_hash)


@pytest.mark.parametrize(
    ("path", "safe"),
    [
        ("/admin/account", True),
        ("/admin/account?tab=1", True),
        ("//evil.example", False),
        ("/\\evil.example", False),
        ("https://evil.example", False),
        ("", False),
        (None, False),
    ],
)
def test_is_safe_next_path(path, safe):
    assert is_safe_next_path(path) is safe


@pytest.mark.parametrize(
    ("username", "valid"),
    [
        ("ab", False),
        ("abc", True),
        ("a" * 50, True),
        ("a" * 51, False),
        ("ada lovelace", False),
        ("ada.l-ove_1", True),
        ("  ada  ", True),
    ],
)
def test_username_rules(username, valid):
    form, errors = validate_form(
        SignUpForm, {"username": username, "email": "a@example.com"}
    )
    assert (form is not None) is valid
    if form:
        assert form.username == username.strip()


def test_email_is_trimmed_and_lower_cased():
    form, _ = validate_form(
        SignUpForm, {"username": "ada", "email": "  Ada@Example.COM "}
    )
    assert form.email == "ada@example.com"


@pytest.mark.parametrize(
    ("code", "valid"),
    [("123456", True), (" 123456 ", True), ("12345", False), ("12a456", False)],
)
def test_code_form_rules(code, valid):
    form, _ = validate_form(VerifyCodeForm, {"code": code})
    assert (form is not None) is valid


@pytest.mark.parametrize(
    ("database_url", "expected_prefix"),
    [
        ("postgres://u:p@h/db", "postgresql+psycopg2://u:p@h/db"),
        ("postgresql://u:p@h/db", "postgresql+psycopg2://u:p@h/db"),
        ("postgresql+psycopg2://u:p@h/db", "postgresql+psycopg2://u:p@h/db"),
    ],
)
def test_database_url_gets_the_psycopg2_driver(database_url, expected_prefix):
    configured = Settings(
        secret_key="s", session_secret_key="s", database_url=database_url
    )
    assert configured.sqlalchemy_database_url == expected_prefix


def test_sqlite_url_is_refused():
    with pytest.raises(ValueError):
        Settings(secret_key="s", session_secret_key="s", database_url="sqlite:///x.db")
