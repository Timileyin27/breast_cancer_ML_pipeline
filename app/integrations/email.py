"""The only module that talks to the email provider (Resend).

Everything else calls the send_* functions below and catches EmailError.
"""

import logging
import time

import httpx

from app.config import settings
from app.templating import templates

logger = logging.getLogger(__name__)

# Retry once on timeouts, 429 and 5xx: Resend blips are brief, and a sign-in
# code that never arrives is worse than a short wait.
MAX_ATTEMPTS = 2
RETRY_BACKOFF_SECONDS = 0.5
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


class EmailError(Exception):
    """Anything that stopped an email from being handed to the provider."""


def _render(template_name: str, context: dict) -> str:
    return templates.get_template(f"emails/{template_name}").render(
        app_name=settings.app_name, **context
    )


def _post_to_resend(payload: dict) -> httpx.Response:
    return httpx.post(
        f"{settings.resend_base_url.rstrip('/')}/emails",
        json=payload,
        headers={"Authorization": f"Bearer {settings.resend_api_key.strip()}"},
        timeout=settings.email_timeout_seconds,
    )


def send_email(*, to: str, subject: str, html: str, text: str) -> None:
    """Hand one email to Resend, or raise EmailError."""
    if not settings.email_enabled:
        raise EmailError("Email delivery is disabled (EMAIL_ENABLED=false)")
    if not settings.resend_api_key.strip():
        raise EmailError("RESEND_API_KEY is not set")

    payload = {
        "from": settings.email_from,
        "to": [to],
        "subject": subject,
        "html": html,
        "text": text,
    }
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = _post_to_resend(payload)
        except httpx.TimeoutException as exc:
            if attempt == MAX_ATTEMPTS:
                raise EmailError("Resend timed out") from exc
        except httpx.HTTPError as exc:
            raise EmailError("Could not reach Resend") from exc
        else:
            if response.is_success:
                return
            if (
                response.status_code not in RETRYABLE_STATUS_CODES
                or attempt == MAX_ATTEMPTS
            ):
                raise EmailError(f"Resend returned HTTP {response.status_code}")
        logger.warning("Resend attempt %s failed; retrying", attempt)
        time.sleep(RETRY_BACKOFF_SECONDS * attempt)


# --------------------------------------------------------------------------
# The emails this app sends
# --------------------------------------------------------------------------
def send_sign_in_code(*, to: str, username: str, code: str) -> None:
    context = {
        "username": username,
        "code": code,
        "expire_minutes": settings.otp_expire_minutes,
    }
    send_email(
        to=to,
        subject=f"Your {settings.app_name} sign-in code",
        html=_render("sign_in_code.html", context),
        text=_render("sign_in_code.txt", context),
    )


def send_welcome(*, to: str, username: str) -> None:
    context = {"username": username, "email": to}
    send_email(
        to=to,
        subject=f"Welcome to {settings.app_name}",
        html=_render("welcome.html", context),
        text=_render("welcome.txt", context),
    )


def send_sign_in_alert(
    *, to: str, username: str, ip_address: str, signed_in_at: str
) -> None:
    context = {
        "username": username,
        "email": to,
        "ip_address": ip_address,
        "signed_in_at": signed_in_at,
    }
    send_email(
        to=to,
        subject=f"New sign-in to {settings.app_name}",
        html=_render("sign_in_alert.html", context),
        text=_render("sign_in_alert.txt", context),
    )
