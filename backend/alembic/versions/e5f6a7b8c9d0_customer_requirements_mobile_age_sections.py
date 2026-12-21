"""customer requirements: mobile-only accounts, building_age, company_managed, resale

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-12-20 12:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "e5f6a7b8c9d0"
down_revision: Union[str, None] = "d4e5f6a7b8c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column("email", existing_type=sa.String(length=255), nullable=True)

    with op.batch_alter_table("pending_registrations") as batch_op:
        batch_op.alter_column("normalized_email", existing_type=sa.String(length=255), nullable=True)

    prop_cols = {c["name"] for c in inspector.get_columns("properties")}
    with op.batch_alter_table("properties") as batch_op:
        if "building_age" not in prop_cols:
            batch_op.add_column(sa.Column("building_age", sa.String(length=40), nullable=True))
            batch_op.create_index("ix_properties_building_age", ["building_age"], unique=False)
        if "is_company_managed" not in prop_cols:
            batch_op.add_column(
                sa.Column("is_company_managed", sa.Boolean(), nullable=False, server_default=sa.false())
            )
            batch_op.create_index("ix_properties_is_company_managed", ["is_company_managed"], unique=False)
        if "is_resale" not in prop_cols:
            batch_op.add_column(
                sa.Column("is_resale", sa.Boolean(), nullable=False, server_default=sa.false())
            )
            batch_op.create_index("ix_properties_is_resale", ["is_resale"], unique=False)

    # Safely backfill building_age from property_age_years for existing records
    op.execute(
        """
        UPDATE properties
        SET building_age = CASE
            WHEN property_age_years IS NULL OR property_age_years <= 0 THEN 'New Building'
            WHEN property_age_years = 1 THEN '1 Year Property'
            WHEN property_age_years = 2 THEN '2 Year Property'
            WHEN property_age_years = 3 THEN '3 Years'
            WHEN property_age_years = 4 THEN '4 Years'
            WHEN property_age_years = 5 THEN '5 Years'
            WHEN property_age_years BETWEEN 6 AND 10 THEN '5–10 Years'
            ELSE '10+ Years'
        END
        WHERE building_age IS NULL
        """
    )


def downgrade() -> None:
    with op.batch_alter_table("properties") as batch_op:
        batch_op.drop_index("ix_properties_is_resale")
        batch_op.drop_index("ix_properties_is_company_managed")
        batch_op.drop_index("ix_properties_building_age")
        batch_op.drop_column("is_resale")
        batch_op.drop_column("is_company_managed")
        batch_op.drop_column("building_age")
