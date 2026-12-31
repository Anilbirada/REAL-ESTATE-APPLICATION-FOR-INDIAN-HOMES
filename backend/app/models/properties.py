from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    String, Boolean, DateTime, ForeignKey, Integer, Float, Text, Numeric, LargeBinary, UniqueConstraint, Index
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Amenity(Base):
    __tablename__ = "amenities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(50), default="general", nullable=False)
    icon: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)


class Property(Base):
    __tablename__ = "properties"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    property_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)

    # Classification
    listing_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)  # buy, rent
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # apartment, villa, independent_house, plot, commercial, penthouse
    posted_by_type: Mapped[str] = mapped_column(String(20), default="agent", nullable=False)  # owner, agent, builder

    # Status
    status: Mapped[str] = mapped_column(String(30), default="published", nullable=False, index=True)
    # draft, pending_approval, published, verified, rejected, sold, rented, reserved, expired, archived
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_luxury: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_affordable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_new_project: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_recently_launched: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_zero_brokerage: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_free_listing: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_company_managed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    is_resale: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    property_subtype: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, index=True)
    post_category: Mapped[Optional[str]] = mapped_column(String(60), nullable=True, index=True)
    project_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    bachelors_allowed: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    meals_included: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    plot_length_ft: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    plot_breadth_ft: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    washrooms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    extra_specs: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    preferred_tenants: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    owner_contact_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    owner_contact_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    owner_contact_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    preferred_contact_method: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    reports_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    renewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    quality_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    quality_flags_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Location
    state_id: Mapped[Optional[int]] = mapped_column(ForeignKey("states.id"), nullable=True, index=True)
    city_id: Mapped[Optional[int]] = mapped_column(ForeignKey("cities.id"), nullable=True, index=True)
    region_id: Mapped[Optional[int]] = mapped_column(ForeignKey("regions.id"), nullable=True, index=True)
    location_id: Mapped[Optional[int]] = mapped_column(ForeignKey("locations.id"), nullable=True, index=True)
    state_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    city_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    region_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    locality: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pincode: Mapped[str] = mapped_column(String(12), nullable=False, index=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Pricing (INR)
    price_inr: Mapped[float] = mapped_column(Numeric(15, 2), nullable=False, index=True)
    price_display: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    price_per_sqft: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    maintenance_monthly_inr: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    security_deposit_inr: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)

    # Specifications
    bedrooms: Mapped[int] = mapped_column(Integer, default=0, nullable=False, index=True)
    room_configuration: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, index=True)
    bathrooms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    balconies: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    built_up_area_sqft: Mapped[float] = mapped_column(Float, nullable=False)
    carpet_area_sqft: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    plot_area_sqft: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    furnishing_status: Mapped[str] = mapped_column(String(30), default="semi_furnished", nullable=False)  # unfurnished, semi_furnished, fully_furnished
    parking_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    parking_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    facing: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    floor_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_floors: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    property_age_years: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    building_age: Mapped[Optional[str]] = mapped_column(String(40), nullable=True, index=True)
    possession_status: Mapped[str] = mapped_column(String(30), default="ready_to_move", nullable=False)  # ready_to_move, under_construction
    rera_registered: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rera_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Nearby landmarks (JSON-encoded strings or comma-separated)
    nearby_schools: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    nearby_hospitals: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    nearby_shopping: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    nearby_transport: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    video_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Ownership, Submission & Public Contact Assignment (4-role separation)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    owner_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    agent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True)
    listing_contact_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    listing_contact_type: Mapped[str] = mapped_column(String(20), default="owner", nullable=False, index=True)
    builder_id: Mapped[Optional[int]] = mapped_column(ForeignKey("builders.id", ondelete="SET NULL"), nullable=True, index=True)
    approved_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Metrics
    views_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    enquiries_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    images: Mapped[list["PropertyImage"]] = relationship(
        back_populates="property", cascade="all, delete-orphan", order_by="PropertyImage.sort_order, PropertyImage.id", lazy="selectin"
    )
    property_amenities: Mapped[list["PropertyAmenity"]] = relationship(
        back_populates="property", cascade="all, delete-orphan", lazy="selectin"
    )
    agent = relationship("Agent", lazy="selectin")
    builder = relationship("Builder", lazy="selectin")
    created_by_user = relationship("User", foreign_keys=[created_by_user_id], lazy="selectin")
    owner_user = relationship("User", foreign_keys=[owner_user_id], lazy="selectin")
    listing_contact_user = relationship("User", foreign_keys=[listing_contact_user_id], lazy="selectin")

    __table_args__ = (
        Index("ix_properties_search", "listing_type", "city_name", "category", "status"),
    )


class PropertyImage(Base):
    __tablename__ = "property_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    image_url: Mapped[str] = mapped_column(String(600), nullable=False)
    caption: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    mime_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    image_data: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True, deferred=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    property: Mapped["Property"] = relationship(back_populates="images")


class PropertyAmenity(Base):
    __tablename__ = "property_amenities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    amenity_id: Mapped[int] = mapped_column(ForeignKey("amenities.id", ondelete="CASCADE"), nullable=False, index=True)

    property: Mapped["Property"] = relationship(back_populates="property_amenities")
    amenity: Mapped["Amenity"] = relationship(lazy="selectin")

    __table_args__ = (UniqueConstraint("property_id", "amenity_id", name="uq_property_amenity"),)


class Wishlist(Base):
    __tablename__ = "wishlists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    property: Mapped["Property"] = relationship(lazy="selectin")

    __table_args__ = (UniqueConstraint("user_id", "property_id", name="uq_wishlist_user_property"),)


class PropertyComparison(Base):
    __tablename__ = "property_comparisons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    property: Mapped["Property"] = relationship(lazy="selectin")

    __table_args__ = (UniqueConstraint("user_id", "property_id", name="uq_compare_user_property"),)


class Review(Base):
    __tablename__ = "reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    property_id: Mapped[Optional[int]] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"), nullable=True, index=True)
    agent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("agents.id", ondelete="CASCADE"), nullable=True, index=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..5
    title: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    is_approved: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_featured_testimonial: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user = relationship("User", lazy="selectin")
