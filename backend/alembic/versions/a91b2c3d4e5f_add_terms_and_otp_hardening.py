"""Add terms_version, terms_accepted_at on users and purpose, attempts_count on phone_otps.

Revision ID: a91b2c3d4e5f
Revises: f8e3a59cd930
Create Date: 2026-12-16 14:40:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "a91b2c3d4e5f"
down_revision: Union[str, None] = "f8e3a59cd930"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("terms_version", sa.String(length=30), nullable=True))
        batch_op.add_column(sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True))

    with op.batch_alter_table("phone_otps") as batch_op:
        batch_op.add_column(sa.Column("purpose", sa.String(length=30), server_default="verification", nullable=False))
        batch_op.add_column(sa.Column("attempts_count", sa.Integer(), server_default="0", nullable=False))


def downgrade() -> None:
    with op.batch_alter_table("phone_otps") as batch_op:
        batch_op.drop_column("attempts_count")
        batch_op.drop_column("purpose")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("terms_accepted_at")
        batch_op.drop_column("terms_version")
