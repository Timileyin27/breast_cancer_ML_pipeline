"""Sign-in code rules, tested without HTTP and with a fixed clock."""

from datetime import UTC, datetime, timedelta

import pytest

from app.config import settings
from app.models.users import SignInCode, User, VerificationStatus
from app.services import auth_service
from app.services.auth_service import (
    MAX_FAILED_CODE_ATTEMPTS,
    EmailTaken,
    InvalidSignInCode,
    UsernameTaken,
)

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
LIFETIME = timedelta(minutes=settings.otp_expire_minutes)


@pytest.fixture
def user(db) -> User:
    return auth_service.register_user(
        db, username="ada", email_address="ada@example.com"
    )


@pytest.fixture
def code(db, user) -> str:
    return auth_service.issue_sign_in_code(db, user, NOW)


# --------------------------------------------------------------------------
# Registration
# --------------------------------------------------------------------------
def test_register_stores_lower_case_email_and_starts_unverified(db):
    user = auth_service.register_user(
        db, username="ada", email_address="Ada@Example.COM"
    )
    assert user.email == "ada@example.com"
    assert user.verification_status == VerificationStatus.UNVERIFIED
    assert user.created_at is not None


def test_register_rejects_taken_email_and_username(db, user):
    with pytest.raises(EmailTaken):
        auth_service.register_user(
            db, username="other", email_address="ADA@example.com"
        )
    with pytest.raises(UsernameTaken):
        auth_service.register_user(db, username="ada", email_address="new@example.com")


def test_register_turns_insert_race_into_domain_error(db, user, monkeypatch):
    # Simulate the other request winning between our check and our insert.
    monkeypatch.setattr(auth_service, "get_user_by_email", lambda *_: None)
    monkeypatch.setattr(auth_service, "_username_exists", lambda *_: False)
    with pytest.raises(UsernameTaken):
        auth_service.register_user(db, username="ada", email_address="x@example.com")


# --------------------------------------------------------------------------
# Codes
# --------------------------------------------------------------------------
def test_code_is_stored_hashed(db, user, code):
    stored = db.query(SignInCode).one()
    assert stored.code_hash != code
    assert code not in stored.code_hash


def test_correct_code_verifies_user_and_is_consumed(db, code):
    user = auth_service.verify_sign_in_code(db, "ada@example.com", code, NOW)
    assert user.verification_status == VerificationStatus.VERIFIED
    assert db.query(SignInCode).count() == 0


def test_code_cannot_be_used_twice(db, code):
    auth_service.verify_sign_in_code(db, "ada@example.com", code, NOW)
    with pytest.raises(InvalidSignInCode):
        auth_service.verify_sign_in_code(db, "ada@example.com", code, NOW)


def test_code_works_until_just_before_expiry(db, code):
    just_before = NOW + LIFETIME - timedelta(seconds=1)
    assert auth_service.verify_sign_in_code(db, "ada@example.com", code, just_before)


def test_code_is_rejected_at_expiry(db, code):
    with pytest.raises(InvalidSignInCode, match="expired"):
        auth_service.verify_sign_in_code(db, "ada@example.com", code, NOW + LIFETIME)
    assert db.query(SignInCode).count() == 0


def test_new_code_replaces_old_one(db, user, monkeypatch):
    codes = iter(["111111", "222222"])
    monkeypatch.setattr(auth_service, "generate_sign_in_code", lambda: next(codes))
    auth_service.issue_sign_in_code(db, user, NOW)
    auth_service.issue_sign_in_code(db, user, NOW)

    assert db.query(SignInCode).count() == 1
    with pytest.raises(InvalidSignInCode):
        auth_service.verify_sign_in_code(db, "ada@example.com", "111111", NOW)
    assert auth_service.verify_sign_in_code(db, "ada@example.com", "222222", NOW)


def _wrong(code: str) -> str:
    return "000000" if code != "000000" else "111111"


def test_correct_code_still_works_after_one_fewer_than_max_wrong_tries(db, code):
    for _ in range(MAX_FAILED_CODE_ATTEMPTS - 1):
        with pytest.raises(InvalidSignInCode, match="doesn't match"):
            auth_service.verify_sign_in_code(db, "ada@example.com", _wrong(code), NOW)
    assert auth_service.verify_sign_in_code(db, "ada@example.com", code, NOW)


def test_code_is_burned_after_max_wrong_tries(db, code):
    for _ in range(MAX_FAILED_CODE_ATTEMPTS - 1):
        with pytest.raises(InvalidSignInCode):
            auth_service.verify_sign_in_code(db, "ada@example.com", _wrong(code), NOW)
    with pytest.raises(InvalidSignInCode, match="Too many"):
        auth_service.verify_sign_in_code(db, "ada@example.com", _wrong(code), NOW)

    with pytest.raises(InvalidSignInCode):
        auth_service.verify_sign_in_code(db, "ada@example.com", code, NOW)


def test_unknown_email_gets_the_generic_error(db):
    with pytest.raises(InvalidSignInCode, match="not valid"):
        auth_service.verify_sign_in_code(db, "ghost@example.com", "123456", NOW)


def test_send_code_for_unknown_email_sends_nothing(db, sent_emails):
    assert auth_service.send_sign_in_code(db, "ghost@example.com", NOW) is False
    assert sent_emails == []


# --------------------------------------------------------------------------
# Non-critical emails
# --------------------------------------------------------------------------
def test_welcome_email_failure_is_logged_not_raised(monkeypatch, caplog, user):
    def broken(**_):
        raise auth_service.email.EmailError("down")

    monkeypatch.setattr(auth_service.email, "send_email", broken)
    auth_service.send_welcome_email(user.id, user.email, user.username)
    assert "Welcome email failed" in caplog.text
    assert user.email not in caplog.text
