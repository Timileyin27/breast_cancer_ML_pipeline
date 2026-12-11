"""Sign-up, sign-in, code entry and sign-out pages, end to end."""

from collections.abc import Callable

import pytest

from app.integrations import email
from app.integrations.email import EmailError
from app.models.users import User, VerificationStatus
from app.services import auth_service
from tests.helpers import latest_code, sign_up, submit_code


def _location(response) -> str:
    return response.headers["location"].removeprefix("https://testserver")


@pytest.fixture
def fixed_codes(monkeypatch) -> Callable[..., None]:
    """Make the service issue the given codes, in order."""

    def _use(*codes: str) -> None:
        queue = iter(codes)
        monkeypatch.setattr(auth_service, "generate_sign_in_code", lambda: next(queue))

    return _use


# --------------------------------------------------------------------------
# Root and plumbing
# --------------------------------------------------------------------------
def test_root_sends_anonymous_visitor_to_sign_up(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 303
    assert _location(response) == "/auth/sign-up"


def test_root_sends_signed_in_user_to_account(signed_in_client):
    response = signed_in_client.get("/", follow_redirects=False)
    assert _location(response) == "/admin/account"


def test_health_check(client):
    assert client.get("/healthz").json() == {"status": "alive"}


def test_unknown_page_gets_html_404(client):
    response = client.get("/no-such-page")
    assert response.status_code == 404
    assert "text/html" in response.headers["content-type"]
    assert "We couldn't find that page" in response.text


def test_stylesheet_is_served(client):
    response = client.get("/static/css/main.css")
    assert response.status_code == 200
    assert "--color-brand" in response.text


# --------------------------------------------------------------------------
# Sign up
# --------------------------------------------------------------------------
def test_sign_up_page_renders_form_with_csrf_token(client):
    response = client.get("/auth/sign-up")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Create your account" in response.text
    assert 'name="csrf_token"' in response.text


def test_sign_up_emails_a_code_and_redirects_to_code_page(client, sent_emails, db):
    response = sign_up(client, "ada", "Ada@Example.com")

    assert response.status_code == 303
    assert _location(response) == "/auth/sign-in/code"
    user = db.query(User).one()
    assert user.email == "ada@example.com"
    assert user.verification_status == VerificationStatus.UNVERIFIED
    subjects = [m.subject for m in sent_emails]
    assert any("sign-in code" in s for s in subjects)
    assert any("Welcome" in s for s in subjects)

    page = client.get("/auth/sign-in/code")
    assert "ada@example.com" in page.text
    assert "Your account is ready" in page.text


def test_sign_up_rerenders_with_errors_and_keeps_input(client, db):
    response = client.post("/auth/sign-up", data={"username": "ab", "email": "nope"})

    assert response.status_code == 400
    assert "is-invalid" in response.text
    assert "Username must be 3 to 50 characters." in response.text
    assert "Enter a valid email address." in response.text
    assert 'value="ab"' in response.text
    assert db.query(User).count() == 0


def test_sign_up_rejects_duplicate_email_case_insensitively(client):
    sign_up(client, "lin", "lin@example.com")
    client.cookies.clear()

    response = sign_up(client, "lin2", "LIN@example.com")
    assert response.status_code == 400
    assert "An account already uses this email" in response.text


def test_sign_up_rejects_duplicate_username(client):
    sign_up(client, "lin", "lin@example.com")
    client.cookies.clear()

    response = sign_up(client, "lin", "other@example.com")
    assert response.status_code == 400
    assert "That username is taken" in response.text


def test_sign_up_keeps_account_when_code_email_fails(client, monkeypatch, db):
    def broken_send(**_):
        raise EmailError("provider down")

    monkeypatch.setattr(email, "send_email", broken_send)
    response = sign_up(client)

    assert response.status_code == 303
    assert db.query(User).count() == 1
    page = client.get("/auth/sign-in/code")
    assert "we couldn&#39;t send your code" in page.text


# --------------------------------------------------------------------------
# Sign in
# --------------------------------------------------------------------------
def test_full_sign_in_flow_sets_secure_cookie_and_shows_account(
    client, sent_emails, db
):
    sign_up(client)
    client.cookies.clear()
    sent_emails.clear()

    response = client.post(
        "/auth/sign-in", data={"email": "ada@example.com"}, follow_redirects=False
    )
    assert response.status_code == 303
    assert _location(response) == "/auth/sign-in/code"

    response = submit_code(client, latest_code(sent_emails))
    assert response.status_code == 303
    assert _location(response) == "/admin/account"
    cookie = response.headers["set-cookie"]
    for flag in ("access_token=", "HttpOnly", "Secure", "SameSite=lax"):
        assert flag in cookie

    account = client.get("/admin/account")
    assert "Welcome, ada" in account.text
    assert "Verified" in account.text
    assert db.query(User).one().verification_status == VerificationStatus.VERIFIED
    assert any("New sign-in" in m.subject for m in sent_emails)


def test_sign_in_for_unknown_email_looks_the_same_but_sends_nothing(
    client, sent_emails
):
    response = client.post(
        "/auth/sign-in", data={"email": "ghost@example.com"}, follow_redirects=False
    )
    assert response.status_code == 303
    assert _location(response) == "/auth/sign-in/code"
    assert "If an account uses that email" in client.get("/auth/sign-in/code").text
    assert sent_emails == []


def test_sign_in_with_invalid_email_rerenders_form(client):
    response = client.post("/auth/sign-in", data={"email": "not-an-email"})
    assert response.status_code == 400
    assert "Enter a valid email address." in response.text


def test_wrong_code_rerenders_with_error(client, fixed_codes):
    fixed_codes("123456")
    sign_up(client)
    response = submit_code(client, "000000")
    assert response.status_code == 400
    assert "doesn&#39;t match" in response.text


@pytest.mark.parametrize("bad_code", ["", "12345", "1234567", "abcdef"])
def test_malformed_code_is_rejected_by_validation(client, bad_code):
    sign_up(client)
    response = submit_code(client, bad_code)
    assert response.status_code == 400
    assert "Enter the 6-digit code from your email." in response.text


def test_code_is_single_use(client, fixed_codes):
    fixed_codes("123456", "654321")
    sign_up(client)
    assert submit_code(client, "123456").status_code == 303

    client.post("/auth/sign-out")
    client.post("/auth/sign-in", data={"email": "ada@example.com"})
    response = submit_code(client, "123456")
    assert response.status_code == 400


def test_resend_replaces_the_previous_code(client, fixed_codes):
    fixed_codes("111111", "222222")
    sign_up(client)
    response = client.post("/auth/sign-in/code/resend", follow_redirects=False)
    assert response.status_code == 303
    assert _location(response) == "/auth/sign-in/code"

    assert submit_code(client, "111111").status_code == 400
    assert submit_code(client, "222222").status_code == 303


def test_code_page_without_pending_sign_in_redirects_to_sign_in(client):
    response = client.get("/auth/sign-in/code", follow_redirects=False)
    assert _location(response) == "/auth/sign-in"


def test_signed_in_user_visiting_sign_in_goes_to_account(signed_in_client):
    for path in ("/auth/sign-in", "/auth/sign-up"):
        response = signed_in_client.get(path, follow_redirects=False)
        assert _location(response) == "/admin/account"


def test_sign_in_returns_to_next_path(client, sent_emails):
    sign_up(client)
    client.cookies.clear()
    client.get("/auth/sign-in", params={"next": "/admin/account?tab=1"})
    client.post("/auth/sign-in", data={"email": "ada@example.com"})

    response = submit_code(client, latest_code(sent_emails))
    assert _location(response) == "/admin/account?tab=1"


@pytest.mark.parametrize(
    "next_path", ["https://evil.example", "//evil.example", "/\\evil"]
)
def test_sign_in_ignores_off_site_next(client, sent_emails, next_path):
    sign_up(client)
    client.cookies.clear()
    client.get("/auth/sign-in", params={"next": next_path})
    client.post("/auth/sign-in", data={"email": "ada@example.com"})

    response = submit_code(client, latest_code(sent_emails))
    assert _location(response) == "/admin/account"


# --------------------------------------------------------------------------
# Sign out
# --------------------------------------------------------------------------
def test_sign_out_clears_cookie_and_protects_account(signed_in_client):
    response = signed_in_client.post("/auth/sign-out", follow_redirects=False)
    assert response.status_code == 303
    assert _location(response) == "/auth/sign-in"
    assert "access_token" not in signed_in_client.cookies

    page = signed_in_client.get("/auth/sign-in")
    assert "You&#39;ve been signed out." in page.text
    protected = signed_in_client.get("/admin/account", follow_redirects=False)
    assert protected.status_code == 303
