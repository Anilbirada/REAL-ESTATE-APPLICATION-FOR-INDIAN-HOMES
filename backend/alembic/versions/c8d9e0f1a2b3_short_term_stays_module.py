"""Add Short-Term Stay tables (short_term_stays, short_term_rooms, short_term_bookings, short_term_payment_events)

Revision ID: c8d9e0f1a2b3
Revises: b7c8d9e0f1a2
Create Date: 2026-12-21 23:40:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "c8d9e0f1a2b3"
down_revision: Union[str, None] = "b7c8d9e0f1a2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())

    if "short_term_stays" not in existing:
        op.create_table(
            "short_term_stays",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("stay_code", sa.String(40), nullable=False, unique=True),
            sa.Column("slug", sa.String(255), nullable=False, unique=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("stay_type", sa.String(50), nullable=False, server_default="serviced_apartment"),
            sa.Column("state_name", sa.String(100), nullable=False, server_default="Karnataka"),
            sa.Column("city_name", sa.String(100), nullable=False, server_default="Bengaluru"),
            sa.Column("region_id", sa.Integer(), sa.ForeignKey("regions.id"), nullable=True),
            sa.Column("region_name", sa.String(120), nullable=True),
            sa.Column("location_id", sa.Integer(), sa.ForeignKey("locations.id"), nullable=True),
            sa.Column("locality", sa.String(150), nullable=False),
            sa.Column("address", sa.Text(), nullable=True),
            sa.Column("pincode", sa.String(12), nullable=False),
            sa.Column("latitude", sa.Float(), nullable=True),
            sa.Column("longitude", sa.Float(), nullable=True),
            sa.Column("hourly_rate_inr", sa.Numeric(10, 2), nullable=False),
            sa.Column("daily_rate_inr", sa.Numeric(10, 2), nullable=False),
            sa.Column("min_hours", sa.Integer(), nullable=False, server_default="3"),
            sa.Column("cleaning_fee_inr", sa.Numeric(10, 2), nullable=False, server_default="350"),
            sa.Column("tax_rate_pct", sa.Float(), nullable=False, server_default="12.0"),
            sa.Column("max_guests", sa.Integer(), nullable=False, server_default="2"),
            sa.Column("bedrooms", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("bathrooms", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("check_in_time", sa.String(20), nullable=False, server_default="12:00 PM"),
            sa.Column("check_out_time", sa.String(20), nullable=False, server_default="11:00 AM"),
            sa.Column("amenities_json", sa.Text(), nullable=True),
            sa.Column("house_rules", sa.Text(), nullable=True),
            sa.Column("images_json", sa.Text(), nullable=True),
            sa.Column("primary_image", sa.String(600), nullable=True),
            sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("status", sa.String(30), nullable=False, server_default="published"),
            sa.Column("is_featured", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("is_instant_book", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("rating", sa.Float(), nullable=False, server_default="4.7"),
            sa.Column("review_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_short_term_stays_search", "short_term_stays", ["city_name", "status", "stay_type"])

    if "short_term_rooms" not in existing:
        op.create_table(
            "short_term_rooms",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("stay_id", sa.Integer(), sa.ForeignKey("short_term_stays.id", ondelete="CASCADE"), nullable=False),
            sa.Column("room_name", sa.String(150), nullable=False),
            sa.Column("room_type", sa.String(60), nullable=False, server_default="deluxe"),
            sa.Column("max_guests", sa.Integer(), nullable=False, server_default="2"),
            sa.Column("hourly_rate_inr", sa.Numeric(10, 2), nullable=False),
            sa.Column("daily_rate_inr", sa.Numeric(10, 2), nullable=False),
            sa.Column("total_units", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("amenities_json", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_short_term_rooms_stay_id", "short_term_rooms", ["stay_id"])

    if "short_term_bookings" not in existing:
        op.create_table(
            "short_term_bookings",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("booking_code", sa.String(40), nullable=False, unique=True),
            sa.Column("stay_id", sa.Integer(), sa.ForeignKey("short_term_stays.id", ondelete="CASCADE"), nullable=False),
            sa.Column("room_id", sa.Integer(), sa.ForeignKey("short_term_rooms.id", ondelete="CASCADE"), nullable=False),
            sa.Column("customer_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("booking_mode", sa.String(20), nullable=False),
            sa.Column("check_in_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("check_out_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("duration_hours", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("duration_days", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("guests_count", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("base_amount_inr", sa.Numeric(12, 2), nullable=False),
            sa.Column("cleaning_fee_inr", sa.Numeric(10, 2), nullable=False, server_default="0"),
            sa.Column("tax_amount_inr", sa.Numeric(10, 2), nullable=False, server_default="0"),
            sa.Column("total_amount_inr", sa.Numeric(12, 2), nullable=False),
            sa.Column("guest_name", sa.String(150), nullable=False),
            sa.Column("guest_phone", sa.String(30), nullable=False),
            sa.Column("guest_email", sa.String(255), nullable=True),
            sa.Column("special_requests", sa.Text(), nullable=True),
            sa.Column("status", sa.String(30), nullable=False, server_default="pending_payment"),
            sa.Column("payment_status", sa.String(30), nullable=False, server_default="unpaid"),
            sa.Column("payment_provider", sa.String(40), nullable=False, server_default="razorpay_test"),
            sa.Column("razorpay_order_id", sa.String(100), nullable=True),
            sa.Column("razorpay_payment_id", sa.String(100), nullable=True),
            sa.Column("razorpay_signature", sa.String(200), nullable=True),
            sa.Column("cancellation_reason", sa.Text(), nullable=True),
            sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index(
            "ix_st_bookings_conflict_window",
            "short_term_bookings",
            ["room_id", "status", "check_in_at", "check_out_at"],
        )

    if "short_term_payment_events" not in existing:
        op.create_table(
            "short_term_payment_events",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("booking_id", sa.Integer(), sa.ForeignKey("short_term_bookings.id", ondelete="SET NULL"), nullable=True),
            sa.Column("provider", sa.String(40), nullable=False, server_default="razorpay"),
            sa.Column("event_type", sa.String(80), nullable=False),
            sa.Column("external_event_id", sa.String(120), nullable=True),
            sa.Column("amount_inr", sa.Numeric(12, 2), nullable=False, server_default="0"),
            sa.Column("signature_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("payload_json", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())
    for tbl in ["short_term_payment_events", "short_term_bookings", "short_term_rooms", "short_term_stays"]:
        if tbl in existing:
            op.drop_table(tbl)
