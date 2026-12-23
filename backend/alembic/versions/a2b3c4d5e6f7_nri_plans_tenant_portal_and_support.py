"""Management service plans, subscriptions, tenant applications, and NRI support tickets.

Revision ID: a2b3c4d5e6f7
Revises: f1a2b3c4d5e6
Create Date: 2026-12-23
"""
from alembic import op
import sqlalchemy as sa


revision = "a2b3c4d5e6f7"
down_revision = "f1a2b3c4d5e6"
branch_labels = None
depends_on = None


def _table_exists(table: str) -> bool:
    insp = sa.inspect(op.get_bind())
    return table in insp.get_table_names()


def upgrade() -> None:
    if not _table_exists("management_service_plans"):
        op.create_table(
            "management_service_plans",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("slug", sa.String(60), nullable=False, unique=True),
            sa.Column("name", sa.String(140), nullable=False),
            sa.Column("tagline", sa.String(255), nullable=True),
            sa.Column("monthly_fee_inr", sa.Numeric(12, 2), nullable=False, server_default="0"),
            sa.Column("percentage_fee_pct", sa.Numeric(5, 2), nullable=False, server_default="0"),
            sa.Column("onboarding_fee_inr", sa.Numeric(12, 2), nullable=False, server_default="0"),
            sa.Column("inspection_fee_inr", sa.Numeric(12, 2), nullable=False, server_default="0"),
            sa.Column("maintenance_coord_fee_pct", sa.Numeric(5, 2), nullable=False, server_default="0"),
            sa.Column("gst_pct", sa.Numeric(5, 2), nullable=False, server_default="18"),
            sa.Column("inclusions_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("exclusions_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("terms_summary", sa.Text(), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("display_order", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _table_exists("management_service_subscriptions"):
        op.create_table(
            "management_service_subscriptions",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("subscription_code", sa.String(40), nullable=False, unique=True),
            sa.Column("case_id", sa.Integer(), sa.ForeignKey("property_management_cases.id", ondelete="CASCADE"), nullable=False),
            sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("plan_id", sa.Integer(), sa.ForeignKey("management_service_plans.id", ondelete="RESTRICT"), nullable=False),
            sa.Column("agreed_monthly_fee_inr", sa.Numeric(12, 2), nullable=False, server_default="0"),
            sa.Column("agreed_percentage_fee_pct", sa.Numeric(5, 2), nullable=False, server_default="0"),
            sa.Column("agreed_onboarding_fee_inr", sa.Numeric(12, 2), nullable=False, server_default="0"),
            sa.Column("agreed_gst_pct", sa.Numeric(5, 2), nullable=False, server_default="18"),
            sa.Column("terms_accepted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("status", sa.String(30), nullable=False, server_default="requested"),
            sa.Column("admin_notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _table_exists("tenant_rental_applications"):
        op.create_table(
            "tenant_rental_applications",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("application_code", sa.String(40), nullable=False, unique=True),
            sa.Column("case_id", sa.Integer(), sa.ForeignKey("property_management_cases.id", ondelete="CASCADE"), nullable=False),
            sa.Column("tenant_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("full_name", sa.String(150), nullable=False),
            sa.Column("phone", sa.String(30), nullable=False),
            sa.Column("email", sa.String(255), nullable=True),
            sa.Column("employer_name", sa.String(200), nullable=True),
            sa.Column("monthly_income_inr", sa.Numeric(14, 2), nullable=True),
            sa.Column("move_in_date", sa.Date(), nullable=True),
            sa.Column("occupants_count", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("kyc_status", sa.String(30), nullable=False, server_default="pending"),
            sa.Column("owner_decision", sa.String(30), nullable=False, server_default="pending"),
            sa.Column("status", sa.String(30), nullable=False, server_default="submitted"),
            sa.Column("admin_notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )

    if not _table_exists("nri_support_tickets"):
        op.create_table(
            "nri_support_tickets",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("ticket_code", sa.String(40), nullable=False, unique=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("case_id", sa.Integer(), sa.ForeignKey("property_management_cases.id", ondelete="SET NULL"), nullable=True),
            sa.Column("category", sa.String(50), nullable=False, server_default="general_support"),
            sa.Column("subject", sa.String(200), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("priority", sa.String(20), nullable=False, server_default="medium"),
            sa.Column("status", sa.String(30), nullable=False, server_default="open"),
            sa.Column("admin_response", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    for tbl in ("nri_support_tickets", "tenant_rental_applications", "management_service_subscriptions", "management_service_plans"):
        if _table_exists(tbl):
            op.drop_table(tbl)
