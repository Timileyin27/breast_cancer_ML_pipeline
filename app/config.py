"""Application settings: the ONLY place environment variables are read."""

from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

PROJECT_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Breast Cancer ML Pipeline"

    # Security
    secret_key: str  # signs JWTs and keys the OTP hashes
    session_secret_key: str  # signs the session cookie (flash, CSRF, pending sign-in)
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    otp_expire_minutes: int = 5
    cookie_secure: bool = True  # set False only for local plain-http testing

    # Database: either a full DATABASE_URL or the POSTGRES_* parts.
    database_url: str = ""
    postgres_user: str = "postgres"
    postgres_password: str = ""
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "breast_cancer"

    # Rate limits: requests allowed per client per window.
    rate_limit_enabled: bool = True
    rate_limit_window_seconds: int = 60
    rate_limit_register_requests: int = 5
    rate_limit_otp_request_requests: int = 3
    rate_limit_otp_verify_requests: int = 5

    # Email (Resend)
    resend_api_key: str = ""
    resend_base_url: str = "https://api.resend.com"
    email_from: str = "Breast Cancer ML Pipeline <onboarding@resend.dev>"
    email_enabled: bool = True
    email_timeout_seconds: float = 10.0

    @field_validator("secret_key", "session_secret_key")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("must be set in .env")
        return value

    @field_validator("database_url")
    @classmethod
    def _postgres_only(cls, value: str) -> str:
        if value.strip().startswith("sqlite"):
            raise ValueError("SQLite is not supported; use a PostgreSQL URL")
        return value.strip()

    @property
    def sqlalchemy_database_url(self) -> str:
        """DATABASE_URL with the psycopg2 driver, or one built from POSTGRES_*."""
        url = self.database_url
        # Render/Railway hand out postgres:// URLs; SQLAlchemy needs the driver.
        for prefix in ("postgres://", "postgresql://"):
            if url.startswith(prefix):
                return "postgresql+psycopg2://" + url.removeprefix(prefix)
        if url:
            return url
        return URL.create(
            drivername="postgresql+psycopg2",
            username=self.postgres_user,
            password=self.postgres_password or None,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        ).render_as_string(hide_password=False)


settings = Settings()
