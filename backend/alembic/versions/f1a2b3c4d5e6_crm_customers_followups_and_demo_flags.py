"""CRM customers, follow-ups, pipeline metadata, and safe is_demo flags.

Revision ID: f1a2b3c4d5e6
Revises: e0f1a2b3c4d5
Create Date: 2026-12-23
"""
from alembic import op
import sqlalchemy as sa


revision = "f1a2b3c4d5e6"
down_revision = "e0f1a2b3c4d5"
branch_labels = None
depends_on = None


def _col_exists(table: str, col: str) -> bool:
    insp = sa.inspect(op.get_bind())
    return any(c["name"] == col for c in insp.get_columns(table))


def _table_exists(table: str) -> bool:
    insp = sa.inspect(op.get_bind())
    return table in insp.get_table_names()


def upgrade() -> None:
    if not _table_exists("crm_customers"):
        op.create_table(
            "crm_customers",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("customer_code", sa.String(40), nullable=False, unique=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("assigned_agent_id", sa.Integer(), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
            sa.Column("full_name", sa.String(150), nullable=False),
            sa.Column("email", sa.String(255), nullable=True),
            sa.Column("phone", sa.String(25), nullable=False),
            sa.Column("normalized_phone", sa.String(25), nullable=False),
            sa.Column("normalized_email", sa.String(255), nullable=True),
            sa.Column("customer_type", sa.String(30), nullable=False, server_default="buyer"),
            sa.Column("property_interest", sa.String(30), nullable=True),
            sa.Column("preferred_location", sa.String(120), nullable=True),
            sa.Column("budget_min_inr", sa.Numeric(14, 2), nullable=True),
            sa.Column("budget_max_inr", sa.Numeric(14, 2), nullable=True),
            sa.Column("status", sa.String(30), nullable=False, server_default="active"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_crm_customers_norm_phone", "crm_customers", ["normalized_phone"])
        op.create_index("ix_crm_customers_type", "crm_customers", ["customer_type"])
        op.create_index("ix_crm_customers_is_demo", "crm_customers", ["is_demo"])

    if not _table_exists("crm_followups"):
        op.create_table(
            "crm_followups",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("followup_code", sa.String(40), nullable=False, unique=True),
            sa.Column("lead_id", sa.Integer(), sa.ForeignKey("leads.id", ondelete="CASCADE"), nullable=False),
            sa.Column("customer_id", sa.Integer(), sa.ForeignKey("crm_customers.id", ondelete="SET NULL"), nullable=True),
            sa.Column("assigned_agent_id", sa.Integer(), sa.ForeignKey("agents.id", ondelete="SET NULL"), nullable=True),
            sa.Column("created_by_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("contact_method", sa.String(30), nullable=False, server_default="phone"),
            sa.Column("notes", sa.Text(), nullable=False),
            sa.Column("outcome", sa.Text(), nullable=True),
            sa.Column("next_followup_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("status", sa.String(30), nullable=False, server_default="pending"),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_crm_followups_lead", "crm_followups", ["lead_id"])
        op.create_index("ix_crm_followups_status", "crm_followups", ["status"])
        op.create_index("ix_crm_followups_sched", "crm_followups", ["scheduled_at"])

    for col, coltype in [
        ("customer_id", sa.Integer()),
        ("preferred_contact_method", sa.String(30)),
        ("source", sa.String(50)),
        ("is_demo", sa.Boolean()),
    ]:
        if not _col_exists("enquiries", col):
            op.add_column("enquiries", sa.Column(col, coltype, nullable=True))

    for col, coltype in [
        ("lead_code", sa.String(40)),
        ("customer_id", sa.Integer()),
        ("customer_type", sa.String(30)),
        ("listing_purpose", sa.String(30)),
        ("property_type", sa.String(50)),
        ("preferred_location", sa.String(120)),
        ("budget_max_inr", sa.Numeric(14, 2)),
        ("last_contacted_at", sa.DateTime(timezone=True)),
        ("is_demo", sa.Boolean()),
    ]:
        if not _col_exists("leads", col):
            op.add_column("leads", sa.Column(col, coltype, nullable=True))

    for col, coltype in [
        ("customer_id", sa.Integer()),
        ("lead_id", sa.Integer()),
        ("is_demo", sa.Boolean()),
    ]:
        if not _col_exists("site_visits", col):
            op.add_column("site_visits", sa.Column(col, coltype, nullable=True))


def downgrade() -> None:
    if _table_exists("crm_followups"):
        op.drop_table("crm_followups")
    if _table_exists("crm_customers"):
        op.drop_table("crm_customers")
