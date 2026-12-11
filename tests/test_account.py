"""The account page and login enforcement."""

from datetime import UTC, datetime, timedelta

from jose import jwt

from app.config import settings
from app.models.users import User
from app.security import create_access_token


def test_anonymous_visitor_is_sent_to_sign_in_with_next(client):
    response = client.get("/admin/account", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"].endswith(
        "/auth/sign-in?next=%2Fadmin%2Faccount"
    )


def test_account_page_shows_user_details(signed_in_client):
    response = signed_in_client.get("/admin/account")
    assert response.status_code == 200
    assert "Welcome, ada" in response.text
    assert "ada@example.com" in response.text
    assert "Member since" in response.text


def test_tampered_token_is_treated_as_signed_out(client):
    forged = jwt.encode({"sub": "not-a-uuid"}, "wrong-key", algorithm="HS256")
    client.cookies.set("access_token", forged)
    response = client.get("/admin/account", follow_redirects=False)
    assert response.status_code == 303


def test_expired_token_is_treated_as_signed_out(signed_in_client, db):
    user = db.query(User).one()
    long_ago = datetime.now(UTC) - timedelta(
        minutes=settings.access_token_expire_minutes + 1
    )
    # Replace (not add to) the cookie the sign-in set.
    signed_in_client.cookies.clear()
    signed_in_client.cookies.set(
        "access_token", create_access_token(user.id, now=long_ago)
    )
    response = signed_in_client.get("/admin/account", follow_redirects=False)
    assert response.status_code == 303


def test_token_for_deleted_user_is_treated_as_signed_out(signed_in_client, db):
    db.query(User).delete()
    db.commit()
    response = signed_in_client.get("/admin/account", follow_redirects=False)
    assert response.status_code == 303
