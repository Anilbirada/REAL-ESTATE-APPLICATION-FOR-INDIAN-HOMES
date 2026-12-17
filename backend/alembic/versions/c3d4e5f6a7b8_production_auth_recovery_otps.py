"""add recovery_otps table and case-insensitive email unique index

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-12-17 12:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "recovery_otps" not in existing_tables:
        op.create_table(
            "recovery_otps",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=True),
            sa.Column("channel", sa.String(length=16), nullable=False),
            sa.Column("target", sa.String(length=255), nullable=False),
            sa.Column("otp_hash", sa.String(length=128), nullable=False),
            sa.Column("purpose", sa.String(length=32), nullable=False, server_default="password_reset"),
            sa.Column("attempts_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_used", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("invalidated", sa.Boolean(), nullable=False, server_default=sa.text("0")),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_recovery_otps_user_id", "recovery_otps", ["user_id"])
        op.create_index("ix_recovery_otps_channel", "recovery_otps", ["channel"])
        op.create_index("ix_recovery_otps_target", "recovery_otps", ["target"])
        op.create_index(
            "ix_recovery_otps_target_active",
            "recovery_otps",
            ["target", "purpose", "is_used", "invalidated"],
        )

    # Case-insensitive unique index on users.email
    existing_indexes = {idx["name"] for idx in inspector.get_indexes("users")}
    if "uq_users_email_lower" not in existing_indexes:
        op.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_users_email_lower ON users (lower(email))")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_users_email_lower")
    op.drop_index("ix_recovery_otps_target_active", table_name="recovery_otps")
    op.drop_index("ix_recovery_otps_target", table_name="recovery_otps")
    op.drop_index("ix_recovery_otps_channel", table_name="recovery_otps")
    op.drop_index("ix_recovery_otps_user_id", table_name="recovery_otps")
    op.drop_table("recovery_otps")
