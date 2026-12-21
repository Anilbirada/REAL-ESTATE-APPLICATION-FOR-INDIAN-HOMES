from datetime import datetime, date, timezone
from typing import Optional
from sqlalchemy import (
    String, Boolean, DateTime, Date, ForeignKey, Integer, Text, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PhoneOTP(Base):
    __tablename__ = "phone_otps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    phone: Mapped[str] = mapped_column(String(25), nullable=False, index=True)
    otp_code: Mapped[str] = mapped_column(String(10), nullable=False)
    purpose: Mapped[str] = mapped_column(String(30), default="verification", nullable=False)
    attempts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class RecoveryOTP(Base):
    """Hashed, single-use, 5-minute OTP for secure account recovery (Email & SMS)."""
    __tablename__ = "recovery_otps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    channel: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # "email" | "sms"
    target: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    otp_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    purpose: Mapped[str] = mapped_column(String(32), default="password_reset", nullable=False)
    attempts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    invalidated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        Index("ix_recovery_otps_target_active", "target", "purpose", "is_used", "invalidated"),
    )


class PropertyReport(Base):
    __tablename__ = "property_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    reporter_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reason: Mapped[str] = mapped_column(String(80), nullable=False)  # spam, duplicate, fake_price, wrong_location, fraud, broker_as_owner
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="open", nullable=False, index=True)  # open, reviewed, resolved, dismissed
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    property = relationship("Property", lazy="selectin")


class Advertisement(Base):
    __tablename__ = "advertisements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ad_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    advertiser_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    approved_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    # Advertiser & Business Info
    advertiser_name: Mapped[str] = mapped_column(String(150), nullable=False)
    business_name: Mapped[str] = mapped_column(String(200), nullable=False)
    contact_person: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    mobile: Mapped[str] = mapped_column(String(25), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    whatsapp: Mapped[Optional[str]] = mapped_column(String(25), nullable=True)

    # Creative & Destination
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="real_estate_projects", nullable=False, index=True)
    ad_format: Mapped[str] = mapped_column(String(40), default="horizontal_banner", nullable=False)
    # large_banner, small_card, horizontal_banner, square_ad, sponsored_property, video_ad, featured_project
    image_url: Mapped[Optional[str]] = mapped_column(String(600), nullable=True)
    video_url: Mapped[Optional[str]] = mapped_column(String(600), nullable=True)
    destination_url: Mapped[str] = mapped_column(String(500), nullable=False)

    # Placement & Bengaluru Targeting
    placement: Mapped[str] = mapped_column(String(60), default="homepage_below_search", nullable=False, index=True)
    # homepage_hero, homepage_below_search, between_sections, recently_launched, properties_sale, properties_rent, search_results, locality_page, property_detail, sidebar, dedicated_section
    target_region_id: Mapped[Optional[int]] = mapped_column(ForeignKey("regions.id", ondelete="SET NULL"), nullable=True, index=True)
    target_locality_id: Mapped[Optional[int]] = mapped_column(ForeignKey("locations.id", ondelete="SET NULL"), nullable=True, index=True)
    target_audience: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    # Schedule & Package
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    package_type: Mapped[str] = mapped_column(String(40), default="free_promo", nullable=False)  # free_promo, standard, premium_featured
    is_admin_created: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending_approval", nullable=False, index=True)
    # pending_approval, approved, active, paused, rejected, expired
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Analytics Counters
    impressions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unique_impressions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clicks_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    target_region = relationship("Region", lazy="selectin")
    target_locality = relationship("Location", lazy="selectin")


class AdvertisementEvent(Base):
    __tablename__ = "advertisement_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    advertisement_id: Mapped[int] = mapped_column(ForeignKey("advertisements.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(20), nullable=False)  # impression, click
    session_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (
        Index("ix_ad_events_unique_lookup", "advertisement_id", "event_type", "session_hash"),
    )


class HomepageMedia(Base):
    __tablename__ = "homepage_media"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    media_type: Mapped[str] = mapped_column(String(20), default="video", nullable=False)  # video, image
    media_url: Mapped[str] = mapped_column(String(600), nullable=False)
    poster_url: Mapped[Optional[str]] = mapped_column(String(600), nullable=True)
    headline: Mapped[Optional[str]] = mapped_column(String(250), nullable=True)
    subheadline: Mapped[Optional[str]] = mapped_column(String(400), nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class CategoryMedia(Base):
    __tablename__ = "category_media"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category_key: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    # buy, rent, commercial, pg, plots, flatmate
    category_name: Mapped[str] = mapped_column(String(80), nullable=False)
    headline: Mapped[str] = mapped_column(String(200), nullable=False)
    subheadline: Mapped[str] = mapped_column(String(300), nullable=False)
    search_placeholder: Mapped[str] = mapped_column(String(200), nullable=False)
    accent_gradient: Mapped[str] = mapped_column(String(200), nullable=False)
    background_image: Mapped[str] = mapped_column(String(600), nullable=False)
    background_video: Mapped[Optional[str]] = mapped_column(String(600), nullable=True)
    poster_image: Mapped[str] = mapped_column(String(600), nullable=False)
    mobile_image: Mapped[Optional[str]] = mapped_column(String(600), nullable=True)
    fallback_image: Mapped[str] = mapped_column(String(600), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
