"""Convert IDs to UUID and users.is_verified to verifiedrole enum

Revision ID: 0002_uuid_enum
Revises: 0001_initial
Create Date: 2026-12-09 19:26:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_uuid_enum"
down_revision: str | Sequence[str] | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

verified_role_enum = postgresql.ENUM("verified", "unverified", name="verifiedrole")


def upgrade() -> None:
    verified_role_enum.create(op.get_bind(), checkfirst=True)

    # Convert users.is_verified from BOOLEAN to verifiedrole enum preserving data
    op.execute(
        """
        ALTER TABLE users
        ALTER COLUMN is_verified TYPE verifiedrole
        USING (
            CASE
                WHEN is_verified THEN 'verified'::verifiedrole
                ELSE 'unverified'::verifiedrole
            END
        )
        """
    )

    # Convert users.id from INTEGER to UUID preserving existing rows
    op.add_column(
        "users",
        sa.Column(
            "id_uuid",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
    )
    op.drop_index("ix_users_id", table_name="users")
    op.drop_constraint("users_pkey", "users", type_="primary")
    op.drop_column("users", "id")
    op.alter_column("users", "id_uuid", new_column_name="id", server_default=None)
    op.create_primary_key("users_pkey", "users", ["id"])

    # Convert otp_challenges.id from INTEGER to UUID preserving existing rows
    op.add_column(
        "otp_challenges",
        sa.Column(
            "id_uuid",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
    )
    op.drop_index("ix_otp_challenges_id", table_name="otp_challenges")
    op.drop_constraint("otp_challenges_pkey", "otp_challenges", type_="primary")
    op.drop_column("otp_challenges", "id")
    op.alter_column(
        "otp_challenges", "id_uuid", new_column_name="id", server_default=None
    )
    op.create_primary_key("otp_challenges_pkey", "otp_challenges", ["id"])


def downgrade() -> None:
    # Revert otp_challenges.id from UUID to SERIAL INTEGER
    op.add_column(
        "otp_challenges",
        sa.Column("id_int", sa.Integer(), autoincrement=True, nullable=True),
    )
    op.execute(
        """
        WITH numbered AS (
            SELECT ctid, row_number() OVER () AS rn FROM otp_challenges
        )
        UPDATE otp_challenges o
        SET id_int = n.rn
        FROM numbered n
        WHERE o.ctid = n.ctid
        """
    )
    op.drop_constraint("otp_challenges_pkey", "otp_challenges", type_="primary")
    op.drop_column("otp_challenges", "id")
    op.alter_column("otp_challenges", "id_int", new_column_name="id", nullable=False)
    op.create_primary_key("otp_challenges_pkey", "otp_challenges", ["id"])
    op.create_index("ix_otp_challenges_id", "otp_challenges", ["id"], unique=False)

    # Revert users.id from UUID to SERIAL INTEGER
    op.add_column(
        "users",
        sa.Column("id_int", sa.Integer(), autoincrement=True, nullable=True),
    )
    op.execute(
        """
        WITH numbered AS (
            SELECT ctid, row_number() OVER () AS rn FROM users
        )
        UPDATE users u
        SET id_int = n.rn
        FROM numbered n
        WHERE u.ctid = n.ctid
        """
    )
    op.drop_constraint("users_pkey", "users", type_="primary")
    op.drop_column("users", "id")
    op.alter_column("users", "id_int", new_column_name="id", nullable=False)
    op.create_primary_key("users_pkey", "users", ["id"])
    op.create_index("ix_users_id", "users", ["id"], unique=False)

    # Revert users.is_verified from verifiedrole enum to BOOLEAN
    op.execute(
        """
        ALTER TABLE users
        ALTER COLUMN is_verified TYPE BOOLEAN
        USING (is_verified = 'verified'::verifiedrole)
        """
    )
    verified_role_enum.drop(op.get_bind(), checkfirst=True)
