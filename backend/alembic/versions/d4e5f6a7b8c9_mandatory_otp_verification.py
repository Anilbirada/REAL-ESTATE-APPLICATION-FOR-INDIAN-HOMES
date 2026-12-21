"""mandatory otp verification for registration and login

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-12-18 12:30:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    user_cols = {c["name"] for c in inspector.get_columns("users")}
    if "email_verified" not in user_cols:
        op.add_column("users", sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.false()))
    if "mobile_verified" not in user_cols:
        op.add_column("users", sa.Column("mobile_verified", sa.Boolean(), nullable=False, server_default=sa.false()))
    if "account_status" not in user_cols:
        op.add_column("users", sa.Column("account_status", sa.String(length=30), nullable=False, server_default="active"))
    if "normalized_email" not in user_cols:
        op.add_column("users", sa.Column("normalized_email", sa.String(length=255), nullable=True))
    if "normalized_mobile" not in user_cols:
        op.add_column("users", sa.Column("normalized_mobile", sa.String(length=25), nullable=True))

    # Backfill normalized_email, normalized_mobile, and email_verified from existing verified status
    # Never auto-mark unverified contacts as verified!
    op.execute(
        "UPDATE users SET normalized_email = lower(trim(email)) WHERE normalized_email IS NULL AND email IS NOT NULL"
    )
    op.execute(
        "UPDATE users SET normalized_mobile = trim(phone) WHERE normalized_mobile IS NULL AND phone IS NOT NULL AND trim(phone) != ''"
    )
    op.execute(
        "UPDATE users SET email_verified = is_verified WHERE is_verified = true"
    )

    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_normalized_email ON users (normalized_email)")
    op.execute("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_normalized_mobile ON users (normalized_mobile)")

    otp_cols = {c["name"] for c in inspector.get_columns("recovery_otps")}
    if "verified_at" not in otp_cols:
        op.add_column("recovery_otps", sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True))
    if "locked_until" not in otp_cols:
        op.add_column("recovery_otps", sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True))

    if "pending_registrations" not in existing_tables:
        op.create_table(
            "pending_registrations",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("registration_token", sa.String(length=64), nullable=False),
            sa.Column("full_name", sa.String(length=150), nullable=False),
            sa.Column("role_name", sa.String(length=50), nullable=False, server_default="buyer"),
            sa.Column("normalized_email", sa.String(length=255), nullable=False),
            sa.Column("normalized_mobile", sa.String(length=25), nullable=False),
            sa.Column("password_hash", sa.String(length=255), nullable=False),
            sa.Column("terms_version", sa.String(length=30), nullable=False, server_default="2026.1"),
            sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("mobile_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("mobile_verified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_pending_registrations_registration_token", "pending_registrations", ["registration_token"], unique=True)
        op.create_index("ix_pending_registrations_normalized_email", "pending_registrations", ["normalized_email"])
        op.create_index("ix_pending_registrations_normalized_mobile", "pending_registrations", ["normalized_mobile"])


def downgrade() -> None:
    op.drop_index("ix_pending_registrations_normalized_mobile", table_name="pending_registrations")
    op.drop_index("ix_pending_registrations_normalized_email", table_name="pending_registrations")
    op.drop_index("ix_pending_registrations_registration_token", table_name="pending_registrations")
    op.drop_table("pending_registrations")
    op.drop_column("recovery_otps", "locked_until")
    op.drop_column("recovery_otps", "verified_at")
    op.execute("DROP INDEX IF EXISTS ix_users_normalized_mobile")
    op.execute("DROP INDEX IF EXISTS ix_users_normalized_email")
    op.drop_column("users", "normalized_mobile")
    op.drop_column("users", "normalized_email")
    op.drop_column("users", "account_status")
    op.drop_column("users", "mobile_verified")
    op.drop_column("users", "email_verified")
