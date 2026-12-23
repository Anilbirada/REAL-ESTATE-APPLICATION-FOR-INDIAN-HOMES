"""Add preferred_language to user_profiles and content_translations cache table

Revision ID: d9e0f1a2b3c4
Revises: c8d9e0f1a2b3
Create Date: 2026-12-23 12:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "d9e0f1a2b3c4"
down_revision: Union[str, None] = "c8d9e0f1a2b3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "user_profiles" in existing_tables:
        cols = {c["name"] for c in inspector.get_columns("user_profiles")}
        if "preferred_language" not in cols:
            op.add_column(
                "user_profiles",
                sa.Column("preferred_language", sa.String(16), nullable=False, server_default="en-IN"),
            )

    if "content_translations" not in existing_tables:
        op.create_table(
            "content_translations",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("cache_key", sa.String(64), nullable=False, unique=True),
            sa.Column("target_language", sa.String(16), nullable=False),
            sa.Column("provider", sa.String(40), nullable=False),
            sa.Column("source_text", sa.Text(), nullable=False),
            sa.Column("translated_text", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_content_translations_cache_key", "content_translations", ["cache_key"], unique=True)
        op.create_index("ix_content_translations_target_language", "content_translations", ["target_language"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    if "content_translations" in existing_tables:
        op.drop_table("content_translations")
    if "user_profiles" in existing_tables:
        cols = {c["name"] for c in inspector.get_columns("user_profiles")}
        if "preferred_language" in cols:
            op.drop_column("user_profiles", "preferred_language")
