"""Import every model here so Alembic's autogenerate sees all tables."""

from app.models.users import SignInCode, User, VerificationStatus

__all__ = ["SignInCode", "User", "VerificationStatus"]
