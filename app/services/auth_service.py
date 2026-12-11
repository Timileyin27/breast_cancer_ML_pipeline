"""Sign-up and email-code sign-in rules.

A user has at most one live code. Issuing a new one replaces the old, a
correct code is deleted on use, and too many wrong guesses burn the code.
"""

import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.integrations import email
from app.models.users import SignInCode, User, VerificationStatus
from app.security import (
    generate_sign_in_code,
    hash_sign_in_code,
    sign_in_code_matches,
)

logger = logging.getLogger(__name__)

# Five guesses at a 1-in-a-million code keeps the odds of a lucky guess
# negligible while forgiving a couple of typos.
MAX_FAILED_CODE_ATTEMPTS = 5


class EmailTaken(Exception):
    """An account already uses this email address."""


class UsernameTaken(Exception):
    """An account already uses this username."""


class InvalidSignInCode(Exception):
    """The code is wrong, expired, used up or was never issued.

    The message is safe to show to the user.
    """


# --------------------------------------------------------------------------
# Accounts
# --------------------------------------------------------------------------
def get_user_by_email(db: Session, email_address: str) -> User | None:
    return db.scalar(select(User).where(User.email == email_address.lower()))


def _username_exists(db: Session, username: str) -> bool:
    return db.scalar(select(User.id).where(User.username == username)) is not None


def register_user(db: Session, *, username: str, email_address: str) -> User:
    """Create an unverified account. Raises EmailTaken or UsernameTaken."""
    if get_user_by_email(db, email_address):
        raise EmailTaken
    if _username_exists(db, username):
        raise UsernameTaken

    user = User(
        username=username,
        email=email_address.lower(),
        verification_status=VerificationStatus.UNVERIFIED,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # Someone registered the same email/username between our check and
        # the insert; report it the same way as the checks above.
        db.rollback()
        if get_user_by_email(db, email_address):
            raise EmailTaken from None
        raise UsernameTaken from None
    db.refresh(user)
    return user


# --------------------------------------------------------------------------
# Sign-in codes
# --------------------------------------------------------------------------
def issue_sign_in_code(db: Session, user: User, now: datetime) -> str:
    """Store a fresh code for `user`, replacing any older one, and return it."""
    code = generate_sign_in_code()
    db.execute(SignInCode.__table__.delete().where(SignInCode.user_id == user.id))
    db.add(
        SignInCode(
            user_id=user.id,
            code_hash=hash_sign_in_code(user.id, code),
            expires_at=now + timedelta(minutes=settings.otp_expire_minutes),
            failed_attempts=0,
        )
    )
    db.commit()
    return code


def send_sign_in_code(db: Session, email_address: str, now: datetime) -> bool:
    """Email a new code if an account exists. Returns False if there is none.

    Raises email.EmailError if the code could not be sent.
    """
    user = get_user_by_email(db, email_address)
    if user is None:
        return False
    code = issue_sign_in_code(db, user, now)
    email.send_sign_in_code(to=user.email, username=user.username, code=code)
    logger.info("Sign-in code sent to user %s", user.id)
    return True


def verify_sign_in_code(
    db: Session, email_address: str, code: str, now: datetime
) -> User:
    """Check a code, mark the user verified and return them.

    Raises InvalidSignInCode with a message for the page.
    """
    user = get_user_by_email(db, email_address)
    if user is None:
        raise InvalidSignInCode("That code is not valid. Request a new one.")

    # Lock the row so parallel guesses can't slip past the attempt limit.
    stored = db.scalar(
        select(SignInCode).where(SignInCode.user_id == user.id).with_for_update()
    )
    if stored is None:
        db.rollback()
        raise InvalidSignInCode("That code is not valid. Request a new one.")

    if now >= stored.expires_at:
        db.delete(stored)
        db.commit()
        raise InvalidSignInCode("That code has expired. Request a new one.")

    if not sign_in_code_matches(user.id, code, stored.code_hash):
        stored.failed_attempts += 1
        if stored.failed_attempts >= MAX_FAILED_CODE_ATTEMPTS:
            db.delete(stored)
            db.commit()
            logger.warning("Sign-in code burned after too many tries: user %s", user.id)
            raise InvalidSignInCode("Too many wrong tries. Request a new code.")
        db.commit()
        raise InvalidSignInCode(
            "That code doesn't match. Check the email and try again."
        )

    db.delete(stored)
    user.verification_status = VerificationStatus.VERIFIED
    db.commit()
    db.refresh(user)
    logger.info("User %s signed in with an email code", user.id)
    return user


# --------------------------------------------------------------------------
# Non-critical notifications: a failure is logged, never raised.
# --------------------------------------------------------------------------
def send_welcome_email(user_id: uuid.UUID, to: str, username: str) -> None:
    try:
        email.send_welcome(to=to, username=username)
    except email.EmailError:
        logger.warning("Welcome email failed for user %s", user_id, exc_info=True)


def send_sign_in_alert(
    user_id: uuid.UUID, to: str, username: str, ip_address: str, now: datetime
) -> None:
    try:
        email.send_sign_in_alert(
            to=to,
            username=username,
            ip_address=ip_address,
            signed_in_at=now.strftime("%d %b %Y, %H:%M UTC"),
        )
    except email.EmailError:
        logger.warning("Sign-in alert failed for user %s", user_id, exc_info=True)
