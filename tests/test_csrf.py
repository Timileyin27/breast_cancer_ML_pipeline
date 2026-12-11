"""CSRF protection, with the real verify_csrf dependency switched on."""

import re

from app.models.users import User


def _csrf_token(page_html: str) -> str:
    return re.search(r'name="csrf_token" value="([^"]+)"', page_html).group(1)


def test_post_without_csrf_token_is_rejected(csrf_client, db):
    response = csrf_client.post(
        "/auth/sign-up", data={"username": "ada", "email": "ada@example.com"}
    )
    assert response.status_code == 403
    assert "text/html" in response.headers["content-type"]
    assert "Your session expired" in response.text
    assert db.query(User).count() == 0


def test_post_with_wrong_csrf_token_is_rejected(csrf_client):
    csrf_client.get("/auth/sign-up")
    response = csrf_client.post(
        "/auth/sign-up",
        data={"username": "ada", "email": "ada@example.com", "csrf_token": "forged"},
    )
    assert response.status_code == 403


def test_post_with_token_from_the_form_is_accepted(csrf_client, db):
    token = _csrf_token(csrf_client.get("/auth/sign-up").text)
    response = csrf_client.post(
        "/auth/sign-up",
        data={"username": "ada", "email": "ada@example.com", "csrf_token": token},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert db.query(User).count() == 1


def test_sign_out_requires_csrf_token(csrf_client):
    assert csrf_client.post("/auth/sign-out").status_code == 403
