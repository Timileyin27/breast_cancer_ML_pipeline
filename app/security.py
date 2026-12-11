"""JWT access tokens, CSRF tokens and sign-in code helpers."""

import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import Request
from jose import JWTError, jwt

from app.config import settings

AUTH_COOKIE = "access_token"
CSRF_SESSION_KEY = "csrf_token"
CSRF_TOKEN_BYTES = 32  # 256 bits: unguessable
SIGN_IN_CODE_LENGTH = 6  # digits; matches what the email and form expect


# --------------------------------------------------------------------------
# Access tokens
# --------------------------------------------------------------------------
def create_access_token(user_id: uuid.UUID, now: datetime | None = None) -> str:
    issued_at = now or datetime.now(UTC)
    expires_at = issued_at + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": str(user_id), "exp": expires_at}
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def verify_access_token(token: str) -> uuid.UUID | None:
    """Return the user id in a valid, unexpired token, otherwise None."""
    try:
        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.algorithm]
        )
        return uuid.UUID(payload["sub"])
    except (JWTError, KeyError, TypeError, ValueError):
        return None


# --------------------------------------------------------------------------
# CSRF
# --------------------------------------------------------------------------
def get_csrf_token(request: Request) -> str:
    token = request.session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(CSRF_TOKEN_BYTES)
        request.session[CSRF_SESSION_KEY] = token
    return token


def csrf_token_matches(request: Request, submitted: str) -> bool:
    expected = request.session.get(CSRF_SESSION_KEY, "")
    return bool(expected) and hmac.compare_digest(submitted, expected)


# --------------------------------------------------------------------------
# Sign-in codes
# --------------------------------------------------------------------------
def generate_sign_in_code() -> str:
    return f"{secrets.randbelow(10**SIGN_IN_CODE_LENGTH):0{SIGN_IN_CODE_LENGTH}d}"


def hash_sign_in_code(user_id: uuid.UUID, code: str) -> str:
    """Keyed hash so a leaked table can't be brute-forced offline in seconds;
    the user id stops one hash being replayed for another account."""
    message = f"{user_id}:{code}".encode()
    return hmac.new(settings.secret_key.encode(), message, hashlib.sha256).hexdigest()


def sign_in_code_matches(user_id: uuid.UUID, code: str, code_hash: str) -> bool:
    return hmac.compare_digest(hash_sign_in_code(user_id, code), code_hash)


# --------------------------------------------------------------------------
# Redirects
# --------------------------------------------------------------------------
def is_safe_next_path(path: str | None) -> bool:
    """Only follow `next` to a relative path on this site, never off-site."""
    return bool(path) and path.startswith("/") and not path.startswith(("//", "/\\"))
