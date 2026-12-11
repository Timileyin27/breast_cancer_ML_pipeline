"""Add user timestamps, rename verification enum, replace OTP challenges

- users.created_at / updated_at: the model had them but no migration created
  them, so every user query failed against a migrated database.
- users.otp_secret is dropped: codes are now random (secrets), not TOTP.
- users.is_verified (verifiedrole) becomes verification_status with
  upper-case values that match the Python enum members.
- otp_challenges (keyed by email, no attempt limit) becomes sign_in_codes
  (keyed by user, with a failed-attempt counter).

Revision ID: 0003_sign_in_codes
Revises: 0002_uuid_enum
Create Date: 2026-12-11 10:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_sign_in_codes"
down_revision: str | None = "0002_uuid_enum"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column(
            "updated_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.drop_column("users", "otp_secret")

    op.execute("ALTER TYPE verifiedrole RENAME TO verification_status")
    op.execute("ALTER TYPE verification_status RENAME VALUE 'verified' TO 'VERIFIED'")
    op.execute(
        "ALTER TYPE verification_status RENAME VALUE 'unverified' TO 'UNVERIFIED'"
    )
    op.alter_column("users", "is_verified", new_column_name="verification_status")

    # Outstanding codes are short-lived; dropping them only means a user
    # mid-sign-in has to ask for a new one.
    op.drop_table("otp_challenges")
    op.create_table(
        "sign_in_codes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code_hash", sa.String(), nullable=False),
        sa.Column("expires_at", sa.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("failed_attempts", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("failed_attempts >= 0"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )


def downgrade() -> None:
    op.drop_table("sign_in_codes")
    op.create_table(
        "otp_challenges",
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("otp_hash", sa.String(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="otp_challenges_pkey"),
    )
    op.create_index("ix_otp_challenges_email", "otp_challenges", ["email"], unique=True)

    op.alter_column("users", "verification_status", new_column_name="is_verified")
    op.execute(
        "ALTER TYPE verification_status RENAME VALUE 'UNVERIFIED' TO 'unverified'"
    )
    op.execute("ALTER TYPE verification_status RENAME VALUE 'VERIFIED' TO 'verified'")
    op.execute("ALTER TYPE verification_status RENAME TO verifiedrole")

    # The old code needs a base32 TOTP secret per user: map md5 hex into the
    # base32 alphabet (A-Z, 2-7) so every restored row gets a valid one.
    op.add_column("users", sa.Column("otp_secret", sa.String(), nullable=True))
    op.execute(
        "UPDATE users SET otp_secret = translate("
        "upper(md5(random()::text || id::text)), '0189', 'GHIJ')"
    )
    op.alter_column("users", "otp_secret", nullable=False)
    op.drop_column("users", "updated_at")
    op.drop_column("users", "created_at")
