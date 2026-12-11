"""Shared fixtures: a migrated test database, captured emails and clients."""

from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config import PROJECT_DIR, settings
from app.database import get_db
from app.dependencies import verify_csrf
from app.integrations import email
from app.main import app
from app.utils.rate_limit import rate_limiter
from tests.helpers import SentEmail, latest_code, sign_up, submit_code

TEST_DATABASE_URL = make_url(settings.sqlalchemy_database_url).set(
    database=f"{settings.postgres_db}_test"
)
# Cookies are Secure, so the test client must speak https to get them back.
BASE_URL = "https://testserver"


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """A fresh schema built by running every migration, as production does."""
    assert TEST_DATABASE_URL.database.endswith("_test"), "refusing a non-test DB"
    url = TEST_DATABASE_URL.render_as_string(hide_password=False)
    test_engine = create_engine(url)
    with test_engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))

    alembic_config = Config(str(PROJECT_DIR / "alembic.ini"))
    alembic_config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    alembic_config.attributes["use_configured_url"] = True
    command.upgrade(alembic_config, "head")

    yield test_engine
    test_engine.dispose()


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker[Session]:
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE users CASCADE"))
    return sessionmaker(bind=engine, autoflush=False)


@pytest.fixture
def db(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    with session_factory() as session:
        yield session


@pytest.fixture
def sent_emails(monkeypatch: pytest.MonkeyPatch) -> list[SentEmail]:
    """Capture emails instead of calling Resend."""
    outbox: list[SentEmail] = []

    def fake_send_email(*, to: str, subject: str, html: str, text: str) -> None:
        outbox.append(SentEmail(to=to, subject=subject, html=html, text=text))

    monkeypatch.setattr(email, "send_email", fake_send_email)
    return outbox


def _make_client(session_factory: sessionmaker[Session], skip_csrf: bool) -> TestClient:
    def override_get_db() -> Iterator[Session]:
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    if skip_csrf:
        app.dependency_overrides[verify_csrf] = lambda: None
    rate_limiter.reset()
    return TestClient(app, base_url=BASE_URL)


@pytest.fixture
def client(session_factory, sent_emails) -> Iterator[TestClient]:
    """A browser-like client. CSRF is skipped; test_csrf covers it."""
    with _make_client(session_factory, skip_csrf=True) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def csrf_client(session_factory, sent_emails) -> Iterator[TestClient]:
    """A client with CSRF checks switched on."""
    with _make_client(session_factory, skip_csrf=False) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def signed_in_client(client: TestClient, sent_emails) -> TestClient:
    sign_up(client)
    response = submit_code(client, latest_code(sent_emails))
    assert response.status_code == 303
    return client
