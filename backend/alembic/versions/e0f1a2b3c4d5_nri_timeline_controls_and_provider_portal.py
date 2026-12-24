"""Add NRI Property Activity Timeline, owner budget/expense controls, tenant owner-approval, and provider portal columns

Revision ID: e0f1a2b3c4d5
Revises: d9e0f1a2b3c4
Create Date: 2026-12-23 13:05:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "e0f1a2b3c4d5"
down_revision: Union[str, None] = "d9e0f1a2b3c4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    # Ensure all base tables (including property_management_cases) exist on Render/fresh DBs before adding FK tables
    import app.models  # noqa: F401
    from app.db.session import Base
    Base.metadata.create_all(bind=bind, checkfirst=True)

    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())

    if "property_management_cases" in existing:
        cols = {c["name"] for c in inspector.get_columns("property_management_cases")}
        for name, col in [
            ("overseas_address", sa.Column("overseas_address", sa.Text(), nullable=True)),
            ("overseas_phone", sa.Column("overseas_phone", sa.String(40), nullable=True)),
            ("auto_approve_budget_inr", sa.Column("auto_approve_budget_inr", sa.Numeric(12, 2), nullable=False, server_default="2500")),
            ("approval_threshold_inr", sa.Column("approval_threshold_inr", sa.Numeric(12, 2), nullable=False, server_default="5000")),
            ("emergency_maintenance_allowed", sa.Column("emergency_maintenance_allowed", sa.Boolean(), nullable=False, server_default=sa.text("true"))),
        ]:
            if name not in cols:
                op.add_column("property_management_cases", col)

    if "managed_tenants" in existing:
        cols = {c["name"] for c in inspector.get_columns("managed_tenants")}
        if "owner_approval_status" not in cols:
            op.add_column("managed_tenants", sa.Column("owner_approval_status", sa.String(30), nullable=False, server_default="pending"))
        if "owner_approval_notes" not in cols:
            op.add_column("managed_tenants", sa.Column("owner_approval_notes", sa.Text(), nullable=True))

    if "property_service_requests" in existing:
        cols = {c["name"] for c in inspector.get_columns("property_service_requests")}
        if "assigned_provider_user_id" not in cols:
            op.add_column("property_service_requests", sa.Column("assigned_provider_user_id", sa.Integer(), nullable=True))
        if "final_invoice_inr" not in cols:
            op.add_column("property_service_requests", sa.Column("final_invoice_inr", sa.Numeric(12, 2), nullable=True))
        if "owner_completion_approved" not in cols:
            op.add_column("property_service_requests", sa.Column("owner_completion_approved", sa.Boolean(), nullable=False, server_default=sa.text("false")))

    if "property_activity_timeline" not in existing:
        op.create_table(
            "property_activity_timeline",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("case_id", sa.Integer(), sa.ForeignKey("property_management_cases.id", ondelete="CASCADE"), nullable=True),
            sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("actor_name", sa.String(150), nullable=False),
            sa.Column("actor_role", sa.String(50), nullable=False, server_default="system"),
            sa.Column("event_type", sa.String(60), nullable=False),
            sa.Column("title", sa.String(220), nullable=False),
            sa.Column("details", sa.Text(), nullable=True),
            sa.Column("entity_type", sa.String(60), nullable=True),
            sa.Column("entity_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_property_activity_timeline_owner", "property_activity_timeline", ["owner_user_id", "created_at"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())
    if "property_activity_timeline" in existing:
        op.drop_table("property_activity_timeline")
