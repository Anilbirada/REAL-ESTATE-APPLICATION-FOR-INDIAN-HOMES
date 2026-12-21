"""Add post_category, category-specific fields, 4-role ownership/contact separation, and agent_code

Revision ID: b7c8d9e0f1a2
Revises: a1b2c3d4e5f6
Create Date: 2026-12-21 22:50:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "b7c8d9e0f1a2"
down_revision: Union[str, None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "agents" in existing_tables:
        agent_cols = {c["name"] for c in inspector.get_columns("agents")}
        if "agent_code" not in agent_cols:
            op.add_column("agents", sa.Column("agent_code", sa.String(40), nullable=True))
            op.create_index("ix_agents_agent_code", "agents", ["agent_code"], unique=True)

    if "properties" in existing_tables:
        prop_cols = {c["name"] for c in inspector.get_columns("properties")}
        new_cols = [
            ("post_category", sa.Column("post_category", sa.String(60), nullable=True)),
            ("project_name", sa.Column("project_name", sa.String(150), nullable=True)),
            ("bachelors_allowed", sa.Column("bachelors_allowed", sa.Boolean(), nullable=True)),
            ("meals_included", sa.Column("meals_included", sa.Boolean(), nullable=True)),
            ("plot_length_ft", sa.Column("plot_length_ft", sa.Float(), nullable=True)),
            ("plot_breadth_ft", sa.Column("plot_breadth_ft", sa.Float(), nullable=True)),
            ("washrooms", sa.Column("washrooms", sa.Integer(), nullable=True)),
            ("extra_specs", sa.Column("extra_specs", sa.Text(), nullable=True)),
            ("created_by_user_id", sa.Column("created_by_user_id", sa.Integer(), nullable=True)),
            ("listing_contact_user_id", sa.Column("listing_contact_user_id", sa.Integer(), nullable=True)),
            (
                "listing_contact_type",
                sa.Column("listing_contact_type", sa.String(20), nullable=False, server_default="owner"),
            ),
        ]
        for col_name, col_obj in new_cols:
            if col_name not in prop_cols:
                op.add_column("properties", col_obj)

        # Backfill created_by_user_id and listing_contact fields for existing rows
        op.execute(
            sa.text(
                "UPDATE properties SET created_by_user_id = owner_user_id "
                "WHERE created_by_user_id IS NULL AND owner_user_id IS NOT NULL"
            )
        )
        op.execute(
            sa.text(
                "UPDATE properties SET listing_contact_type = 'agent' "
                "WHERE agent_id IS NOT NULL AND posted_by_type = 'agent'"
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())
    if "properties" in existing_tables:
        prop_cols = {c["name"] for c in inspector.get_columns("properties")}
        for col_name in [
            "listing_contact_type",
            "listing_contact_user_id",
            "created_by_user_id",
            "extra_specs",
            "washrooms",
            "plot_breadth_ft",
            "plot_length_ft",
            "meals_included",
            "bachelors_allowed",
            "project_name",
            "post_category",
        ]:
            if col_name in prop_cols:
                op.drop_column("properties", col_name)
    if "agents" in existing_tables:
        agent_cols = {c["name"] for c in inspector.get_columns("agents")}
        if "agent_code" in agent_cols:
            op.drop_column("agents", "agent_code")
