from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import String, Boolean, DateTime, ForeignKey, Integer, Float, Text, Numeric
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Builder(Base):
    __tablename__ = "builders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    company_name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(220), unique=True, nullable=False, index=True)
    logo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    established_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rera_registration_no: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    headquarters_city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    total_projects: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    completed_projects: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    website: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    rating: Mapped[float] = mapped_column(Float, default=4.5, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Agent(Base):
    __tablename__ = "agents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    agent_code: Mapped[Optional[str]] = mapped_column(String(40), unique=True, nullable=True, index=True)
    agency_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    photo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    rera_license_no: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    experience_years: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    specializations: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    operating_cities: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    commission_rate_pct: Mapped[float] = mapped_column(Float, default=2.0, nullable=False)
    monthly_target_inr: Mapped[float] = mapped_column(Numeric(14, 2), default=5000000, nullable=False)
    deals_closed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rating: Mapped[float] = mapped_column(Float, default=4.5, nullable=False)
    review_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user = relationship("User", lazy="selectin")


class Owner(Base):
    __tablename__ = "owners"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    ownership_type: Mapped[str] = mapped_column(String(50), default="individual", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    total_properties_listed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user = relationship("User", lazy="selectin")


class Buyer(Base):
    __tablename__ = "buyers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    preferred_cities: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    preferred_property_types: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    min_budget_inr: Mapped[Optional[float]] = mapped_column(Numeric(14, 2), nullable=True)
    max_budget_inr: Mapped[Optional[float]] = mapped_column(Numeric(14, 2), nullable=True)
    preferred_bedrooms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    financing_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user = relationship("User", lazy="selectin")


class Tenant(Base):
    __tablename__ = "tenants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    occupation: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    employer_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    monthly_income_inr: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    preferred_cities: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    max_rent_inr: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    kyc_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user = relationship("User", lazy="selectin")
