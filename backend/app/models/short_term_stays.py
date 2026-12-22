from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    String, Boolean, DateTime, ForeignKey, Integer, Float, Text, Numeric, Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ShortTermStay(Base):
    __tablename__ = "short_term_stays"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    stay_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    stay_type: Mapped[str] = mapped_column(String(50), default="serviced_apartment", nullable=False, index=True)
    # serviced_apartment, studio, boutique_room, villa_stay, guest_suite, homestay

    # Strict Bengaluru-only location hierarchy
    state_name: Mapped[str] = mapped_column(String(100), default="Karnataka", nullable=False)
    city_name: Mapped[str] = mapped_column(String(100), default="Bengaluru", nullable=False, index=True)
    region_id: Mapped[Optional[int]] = mapped_column(ForeignKey("regions.id"), nullable=True, index=True)
    region_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    location_id: Mapped[Optional[int]] = mapped_column(ForeignKey("locations.id"), nullable=True, index=True)
    locality: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pincode: Mapped[str] = mapped_column(String(12), nullable=False, index=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Hourly & Daily Pricing (INR)
    hourly_rate_inr: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False, index=True)
    daily_rate_inr: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False, index=True)
    min_hours: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    cleaning_fee_inr: Mapped[float] = mapped_column(Numeric(10, 2), default=350, nullable=False)
    security_deposit_inr: Mapped[float] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    tax_rate_pct: Mapped[float] = mapped_column(Float, default=12.0, nullable=False)
    supported_durations_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancellation_policy: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    bathroom_info: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Capacity & Specs
    max_guests: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    bedrooms: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    bathrooms: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    check_in_time: Mapped[str] = mapped_column(String(20), default="12:00 PM", nullable=False)
    check_out_time: Mapped[str] = mapped_column(String(20), default="11:00 AM", nullable=False)
    amenities_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    house_rules: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    images_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    primary_image: Mapped[Optional[str]] = mapped_column(String(600), nullable=True)

    # Ownership & Moderation
    owner_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(30), default="published", nullable=False, index=True)
    # pending_approval, published, suspended, rejected, archived
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_instant_book: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    rating: Mapped[float] = mapped_column(Float, default=4.7, nullable=False)
    review_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    rooms: Mapped[list["ShortTermRoom"]] = relationship(
        back_populates="stay", cascade="all, delete-orphan", order_by="ShortTermRoom.id", lazy="selectin"
    )
    owner_user = relationship("User", foreign_keys=[owner_user_id], lazy="selectin")

    __table_args__ = (
        Index("ix_short_term_stays_search", "city_name", "status", "stay_type"),
    )


class ShortTermRoom(Base):
    __tablename__ = "short_term_rooms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    stay_id: Mapped[int] = mapped_column(ForeignKey("short_term_stays.id", ondelete="CASCADE"), nullable=False, index=True)
    room_name: Mapped[str] = mapped_column(String(150), nullable=False)
    room_type: Mapped[str] = mapped_column(String(60), default="deluxe", nullable=False)
    max_guests: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    hourly_rate_inr: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    daily_rate_inr: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    total_units: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    amenities_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    supported_durations_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    images_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    bathroom_info: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    stay: Mapped["ShortTermStay"] = relationship(back_populates="rooms")


class ShortTermBooking(Base):
    __tablename__ = "short_term_bookings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    stay_id: Mapped[int] = mapped_column(ForeignKey("short_term_stays.id", ondelete="CASCADE"), nullable=False, index=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("short_term_rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    booking_mode: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # hourly, daily
    check_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    check_out_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    duration_hours: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    guests_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    base_amount_inr: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    cleaning_fee_inr: Mapped[float] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    tax_amount_inr: Mapped[float] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    total_amount_inr: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)

    guest_name: Mapped[str] = mapped_column(String(150), nullable=False)
    guest_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    guest_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    special_requests: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    status: Mapped[str] = mapped_column(String(30), default="awaiting_confirmation", nullable=False, index=True)
    # request_submitted, awaiting_confirmation, pending_payment, confirmed, rejected, checked_in, completed, cancelled, refunded
    booking_flow: Mapped[str] = mapped_column(String(20), default="request", nullable=False)  # request, instant
    promo_campaign_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    visitor_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    payment_status: Mapped[str] = mapped_column(String(30), default="unpaid", nullable=False, index=True)
    payment_provider: Mapped[str] = mapped_column(String(40), default="razorpay_test", nullable=False)
    razorpay_order_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    razorpay_payment_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    razorpay_signature: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    stay: Mapped["ShortTermStay"] = relationship(lazy="selectin")
    room: Mapped["ShortTermRoom"] = relationship(lazy="selectin")
    customer = relationship("User", foreign_keys=[customer_user_id], lazy="selectin")

    __table_args__ = (
        Index("ix_st_bookings_conflict_window", "room_id", "status", "check_in_at", "check_out_at"),
    )


class ShortTermPaymentEvent(Base):
    __tablename__ = "short_term_payment_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_id: Mapped[Optional[int]] = mapped_column(ForeignKey("short_term_bookings.id", ondelete="SET NULL"), nullable=True, index=True)
    provider: Mapped[str] = mapped_column(String(40), default="razorpay", nullable=False)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    external_event_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    amount_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    signature_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    payload_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
