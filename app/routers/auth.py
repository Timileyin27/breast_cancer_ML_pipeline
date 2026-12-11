"""Sign-up, email-code sign-in and sign-out pages.

Flow: sign up or enter email -> we email a code -> enter code -> cookie set.
The email being signed in is kept in the session between steps, never in a
form field the browser could change.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.dependencies import (
    client_ip,
    enforce_rate_limit,
    get_current_user,
    limit_per_ip,
    verify_csrf,
)
from app.integrations.email import EmailError
from app.models.users import User
from app.schemas.auth import SignInForm, SignUpForm, VerifyCodeForm
from app.security import (
    AUTH_COOKIE,
    CSRF_SESSION_KEY,
    create_access_token,
    is_safe_next_path,
)
from app.services import auth_service
from app.templating import flash, templates
from app.utils.forms import validate_form

router = APIRouter(prefix="/auth", tags=["Auth"])

PENDING_EMAIL_KEY = "pending_sign_in_email"
NEXT_PATH_KEY = "next_path"
SEND_FAILED_MESSAGE = "We couldn't send your code just now. Please try again shortly."


def _redirect(url: object) -> RedirectResponse:
    return RedirectResponse(str(url), status_code=status.HTTP_303_SEE_OTHER)


def _begin_code_step(request: Request, email_address: str) -> RedirectResponse:
    request.session[PENDING_EMAIL_KEY] = email_address
    return _redirect(request.url_for("enter_code_form"))


def _sign_in(request: Request, user: User) -> RedirectResponse:
    """Set the auth cookie and send the user where they were heading."""
    next_path = request.session.pop(NEXT_PATH_KEY, None)
    request.session.pop(PENDING_EMAIL_KEY, None)
    # New privilege level, new CSRF token.
    request.session.pop(CSRF_SESSION_KEY, None)

    target = (
        next_path if is_safe_next_path(next_path) else request.url_for("view_account")
    )
    response = _redirect(target)
    response.set_cookie(
        AUTH_COOKIE,
        create_access_token(user.id),
        max_age=settings.access_token_expire_minutes * 60,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )
    return response


# --------------------------------------------------------------------------
# Sign up
# --------------------------------------------------------------------------
@router.get("/sign-up", response_class=HTMLResponse, include_in_schema=False)
def sign_up_form(
    request: Request, current_user: User | None = Depends(get_current_user)
) -> Response:
    if current_user:
        return _redirect(request.url_for("view_account"))
    return templates.TemplateResponse(
        request, "auth/sign_up.html", {"form": {}, "errors": {}}
    )


@router.post(
    "/sign-up",
    response_class=HTMLResponse,
    include_in_schema=False,
    dependencies=[
        Depends(verify_csrf),
        Depends(limit_per_ip("sign-up", "rate_limit_register_requests")),
    ],
)
def sign_up(
    request: Request,
    background_tasks: BackgroundTasks,
    username: str = Form(""),
    email: str = Form(""),
    db: Session = Depends(get_db),
) -> Response:
    raw = {"username": username, "email": email}
    form, errors = validate_form(SignUpForm, raw)
    if form:
        try:
            user = auth_service.register_user(
                db, username=form.username, email_address=form.email
            )
        except auth_service.EmailTaken:
            errors = {"email": "An account already uses this email. Sign in instead."}
        except auth_service.UsernameTaken:
            errors = {"username": "That username is taken. Try another one."}
    if errors:
        return templates.TemplateResponse(
            request,
            "auth/sign_up.html",
            {"form": raw, "errors": errors},
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    background_tasks.add_task(
        auth_service.send_welcome_email, user.id, user.email, user.username
    )
    try:
        auth_service.send_sign_in_code(db, user.email, datetime.now(UTC))
        flash(
            request,
            "Your account is ready. Enter the code we just emailed you.",
            "success",
        )
    except EmailError:
        flash(
            request,
            "Your account is ready, but we couldn't send your code. "
            "Try “Send a new code” in a moment.",
            "warning",
        )
    return _begin_code_step(request, user.email)


# --------------------------------------------------------------------------
# Sign in: ask for a code
# --------------------------------------------------------------------------
@router.get("/sign-in", response_class=HTMLResponse, include_in_schema=False)
def sign_in_form(
    request: Request,
    next: str | None = None,
    current_user: User | None = Depends(get_current_user),
) -> Response:
    if current_user:
        return _redirect(request.url_for("view_account"))
    if is_safe_next_path(next):
        request.session[NEXT_PATH_KEY] = next
    return templates.TemplateResponse(
        request, "auth/sign_in.html", {"form": {}, "errors": {}}
    )


@router.post(
    "/sign-in",
    response_class=HTMLResponse,
    include_in_schema=False,
    dependencies=[
        Depends(verify_csrf),
        Depends(limit_per_ip("sign-in", "rate_limit_otp_request_requests")),
    ],
)
def request_sign_in_code(
    request: Request, email: str = Form(""), db: Session = Depends(get_db)
) -> Response:
    raw = {"email": email}
    form, errors = validate_form(SignInForm, raw)
    if errors:
        return templates.TemplateResponse(
            request,
            "auth/sign_in.html",
            {"form": raw, "errors": errors},
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    enforce_rate_limit(
        "sign-in:email", form.email, settings.rate_limit_otp_request_requests
    )
    try:
        auth_service.send_sign_in_code(db, form.email, datetime.now(UTC))
    except EmailError:
        flash(request, SEND_FAILED_MESSAGE, "danger")
        return _redirect(request.url_for("sign_in_form"))
    # Same message whether or not the account exists, so this page can't be
    # used to find out who has signed up.
    flash(
        request, "If an account uses that email, a sign-in code is on its way.", "info"
    )
    return _begin_code_step(request, form.email)


# --------------------------------------------------------------------------
# Sign in: enter the code
# --------------------------------------------------------------------------
@router.get("/sign-in/code", response_class=HTMLResponse, include_in_schema=False)
def enter_code_form(request: Request) -> Response:
    pending_email = request.session.get(PENDING_EMAIL_KEY)
    if not pending_email:
        return _redirect(request.url_for("sign_in_form"))
    return templates.TemplateResponse(
        request, "auth/enter_code.html", {"email": pending_email, "errors": {}}
    )


@router.post(
    "/sign-in/code",
    response_class=HTMLResponse,
    include_in_schema=False,
    dependencies=[
        Depends(verify_csrf),
        Depends(limit_per_ip("verify-code", "rate_limit_otp_verify_requests")),
    ],
)
def verify_code(
    request: Request,
    background_tasks: BackgroundTasks,
    code: str = Form(""),
    db: Session = Depends(get_db),
) -> Response:
    pending_email = request.session.get(PENDING_EMAIL_KEY)
    if not pending_email:
        flash(request, "Enter your email to get a new sign-in code.", "info")
        return _redirect(request.url_for("sign_in_form"))

    form, errors = validate_form(VerifyCodeForm, {"code": code})
    if form:
        enforce_rate_limit(
            "verify-code:email", pending_email, settings.rate_limit_otp_verify_requests
        )
        now = datetime.now(UTC)
        try:
            user = auth_service.verify_sign_in_code(db, pending_email, form.code, now)
        except auth_service.InvalidSignInCode as exc:
            errors = {"code": str(exc)}
    if errors:
        return templates.TemplateResponse(
            request,
            "auth/enter_code.html",
            {"email": pending_email, "errors": errors},
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    background_tasks.add_task(
        auth_service.send_sign_in_alert,
        user.id,
        user.email,
        user.username,
        client_ip(request),
        now,
    )
    flash(request, f"Welcome, {user.username}. You're signed in.", "success")
    return _sign_in(request, user)


@router.post(
    "/sign-in/code/resend",
    response_class=HTMLResponse,
    include_in_schema=False,
    dependencies=[
        Depends(verify_csrf),
        Depends(limit_per_ip("sign-in", "rate_limit_otp_request_requests")),
    ],
)
def resend_code(request: Request, db: Session = Depends(get_db)) -> Response:
    pending_email = request.session.get(PENDING_EMAIL_KEY)
    if not pending_email:
        return _redirect(request.url_for("sign_in_form"))

    enforce_rate_limit(
        "sign-in:email", pending_email, settings.rate_limit_otp_request_requests
    )
    try:
        auth_service.send_sign_in_code(db, pending_email, datetime.now(UTC))
    except EmailError:
        flash(request, SEND_FAILED_MESSAGE, "danger")
    else:
        flash(
            request, "If an account uses that email, a new code is on its way.", "info"
        )
    return _redirect(request.url_for("enter_code_form"))


# --------------------------------------------------------------------------
# Sign out
# --------------------------------------------------------------------------
@router.post("/sign-out", include_in_schema=False, dependencies=[Depends(verify_csrf)])
def sign_out(request: Request) -> RedirectResponse:
    request.session.clear()
    flash(request, "You've been signed out.", "info")
    response = _redirect(request.url_for("sign_in_form"))
    response.delete_cookie(
        AUTH_COOKIE, httponly=True, secure=settings.cookie_secure, samesite="lax"
    )
    return response
