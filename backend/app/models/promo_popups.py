from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    String, Boolean, DateTime, ForeignKey, Integer, Text, LargeBinary, Index,
)
from sqlalchemy.orm import Mapped, mapped_column
from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class StoredMedia(Base):
    """Persistent DB-backed media storage (survives serverless /tmp resets)."""
    __tablename__ = "stored_media"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # promo, stay, verification
    filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    original_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    mime_type: Mapped[str] = mapped_column(String(80), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    image_data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False, deferred=True)
    is_private: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    uploaded_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class PromoCampaign(Base):
    """Admin-managed Promotional Popup Campaigns (e.g., Short-Term Stay Promo)."""
    __tablename__ = "promo_campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    label: Mapped[str] = mapped_column(String(80), default="SHORT-TERM STAY", nullable=False)
    headline: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    highlights_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cta_text: Mapped[str] = mapped_column(String(120), default="CHECK ROOMS & AVAILABILITY", nullable=False)
    cta_url: Mapped[str] = mapped_column(String(500), default="/short-term-stays", nullable=False)

    primary_image_url: Mapped[Optional[str]] = mapped_column(String(600), nullable=True)
    gallery_images_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_representative_imagery: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    start_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    end_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    target_pages_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # e.g. ["/", "/properties"]
    excluded_pages_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # e.g. ["/login", "/register"]
    priority: Mapped[int] = mapped_column(Integer, default=10, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), default="draft", nullable=False, index=True)  # draft, active, paused, archived
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)

    created_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PromoCampaignEvent(Base):
    """Deduplicated funnel events for promotional popups."""
    __tablename__ = "promo_campaign_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        ForeignKey("promo_campaigns.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    # impression, click, close, landing_visit
    visitor_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    page_path: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    dedup_key: Mapped[Optional[str]] = mapped_column(String(160), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    __table_args__ = (
        Index("ix_promo_events_campaign_type", "campaign_id", "event_type"),
    )
