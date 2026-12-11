"""Request dependencies: current user, login, CSRF and rate limits."""

from collections.abc import Callable

from fastapi import Depends, Form, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.users import User
from app.security import AUTH_COOKIE, csrf_token_matches, verify_access_token
from app.utils.rate_limit import rate_limiter

TOO_MANY_REQUESTS_MESSAGE = "Too many attempts. Please wait a minute and try again."


class LoginRequired(Exception):
    """Raised by require_user; the handler redirects to the sign-in page."""


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    token = request.cookies.get(AUTH_COOKIE)
    user_id = verify_access_token(token) if token else None
    return db.get(User, user_id) if user_id else None


def require_user(
    request: Request, user: User | None = Depends(get_current_user)
) -> User:
    if user is None:
        raise LoginRequired(request.url.path)
    return user


def verify_csrf(request: Request, csrf_token: str = Form("")) -> None:
    if not csrf_token_matches(request, csrf_token):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            detail="Your session expired. Please reload the page and try again.",
        )


def client_ip(request: Request) -> str:
    # uvicorn --proxy-headers already puts the real client address here.
    return request.client.host if request.client else "unknown"


def enforce_rate_limit(scope: str, key: str, max_requests: int) -> None:
    """Raise a 429 once `key` has used up `max_requests` in the window."""
    if not settings.rate_limit_enabled:
        return
    allowed = rate_limiter.allow(
        scope, key, max_requests, settings.rate_limit_window_seconds
    )
    if not allowed:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, detail=TOO_MANY_REQUESTS_MESSAGE
        )


def limit_per_ip(scope: str, setting_name: str) -> Callable[[Request], None]:
    """Dependency factory: rate-limit a route per client IP."""

    def _dependency(request: Request) -> None:
        enforce_rate_limit(
            f"{scope}:ip", client_ip(request), getattr(settings, setting_name)
        )

    return _dependency
