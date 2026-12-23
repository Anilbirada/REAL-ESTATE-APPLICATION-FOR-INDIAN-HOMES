from datetime import datetime, date, timezone
from typing import Optional
from sqlalchemy import String, Boolean, DateTime, Date, ForeignKey, Integer, Text, Numeric, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class CrmCustomer(Base):
    """Unified CRM Customer Profile — deduplicated by normalized phone/email, optionally linked to users.id."""
    __tablename__ = "crm_customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_agent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True)

    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[str] = mapped_column(String(25), nullable=False)
    normalized_phone: Mapped[str] = mapped_column(String(25), nullable=False, index=True)
    normalized_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)

    customer_type: Mapped[str] = mapped_column(String(30), default="buyer", nullable=False, index=True)
    # buyer, seller, tenant, landlord, investor, general
    property_interest: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)  # buy, rent, commercial
    preferred_location: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    budget_min_inr: Mapped[Optional[float]] = mapped_column(Numeric(14, 2), nullable=True)
    budget_max_inr: Mapped[Optional[float]] = mapped_column(Numeric(14, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False, index=True)  # active, inactive, converted, archived
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    assigned_agent = relationship("Agent", lazy="selectin")


class Enquiry(Base):
    __tablename__ = "enquiries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    property_id: Mapped[Optional[int]] = mapped_column(ForeignKey("properties.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    customer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_customers.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_agent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(25), nullable=False)
    enquiry_type: Mapped[str] = mapped_column(String(30), default="general", nullable=False)  # general, call, whatsapp, contact_owner, callback, visit_request
    preferred_contact_method: Mapped[str] = mapped_column(String(30), default="phone", nullable=False)
    source: Mapped[str] = mapped_column(String(50), default="website", nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="new", nullable=False, index=True)  # new, contacted, converted, closed
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    property = relationship("Property", lazy="selectin")
    customer = relationship("CrmCustomer", lazy="selectin")


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lead_code: Mapped[Optional[str]] = mapped_column(String(40), nullable=True, index=True)
    enquiry_id: Mapped[Optional[int]] = mapped_column(ForeignKey("enquiries.id", ondelete="SET NULL"), nullable=True)
    customer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_customers.id", ondelete="SET NULL"), nullable=True, index=True)
    property_id: Mapped[Optional[int]] = mapped_column(ForeignKey("properties.id", ondelete="SET NULL"), nullable=True, index=True)
    buyer_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_agent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True)

    customer_name: Mapped[str] = mapped_column(String(150), nullable=False)
    customer_email: Mapped[str] = mapped_column(String(255), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(25), nullable=False)
    customer_type: Mapped[str] = mapped_column(String(30), default="buyer", nullable=False)
    listing_purpose: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)  # buy, rent, commercial
    property_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # apartment, villa, plot, office, shop
    preferred_location: Mapped[Optional[str]] = mapped_column(String(120), nullable=True, index=True)
    source: Mapped[str] = mapped_column(String(50), default="website", nullable=False, index=True)
    # website, property_enquiry, phone, whatsapp, referral, social_media, walk_in, agent_referral, other
    status: Mapped[str] = mapped_column(String(40), default="new", nullable=False, index=True)
    # new, contacted, qualified, property_shortlisted, visit_scheduled, negotiation, converted, lost, not_interested, on_hold
    priority: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)  # low, medium, high, urgent
    budget_inr: Mapped[Optional[float]] = mapped_column(Numeric(14, 2), nullable=True)
    budget_max_inr: Mapped[Optional[float]] = mapped_column(Numeric(14, 2), nullable=True)
    preferred_city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    last_contacted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_followup_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    lost_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    activities: Mapped[list["LeadActivity"]] = relationship(
        back_populates="lead", cascade="all, delete-orphan", order_by="LeadActivity.created_at.desc()", lazy="selectin"
    )
    property = relationship("Property", lazy="selectin")
    assigned_agent = relationship("Agent", lazy="selectin")
    customer = relationship("CrmCustomer", lazy="selectin")


class LeadActivity(Base):
    __tablename__ = "lead_activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    activity_type: Mapped[str] = mapped_column(String(40), default="note", nullable=False)
    # note, call, email, whatsapp, status_change, followup, assignment, visit, enquiry_linked
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    lead: Mapped["Lead"] = relationship(back_populates="activities")


class CrmFollowUp(Base):
    """Structured CRM Follow-Up tasks with overdue tracking and reminders."""
    __tablename__ = "crm_followups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    followup_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_customers.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_agent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    contact_method: Mapped[str] = mapped_column(String(30), default="phone", nullable=False)  # phone, whatsapp, email, in_person
    notes: Mapped[str] = mapped_column(Text, nullable=False)
    outcome: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    next_followup_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)
    # pending, completed, overdue, rescheduled, cancelled
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    lead = relationship("Lead", lazy="selectin")
    customer = relationship("CrmCustomer", lazy="selectin")
    assigned_agent = relationship("Agent", lazy="selectin")


class SiteVisit(Base):
    __tablename__ = "site_visits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    customer_id: Mapped[Optional[int]] = mapped_column(ForeignKey("crm_customers.id", ondelete="SET NULL"), nullable=True, index=True)
    lead_id: Mapped[Optional[int]] = mapped_column(ForeignKey("leads.id", ondelete="SET NULL"), nullable=True, index=True)
    agent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True)

    visitor_name: Mapped[str] = mapped_column(String(150), nullable=False)
    visitor_email: Mapped[str] = mapped_column(String(255), nullable=False)
    visitor_phone: Mapped[str] = mapped_column(String(25), nullable=False)
    visit_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    time_slot: Mapped[str] = mapped_column(String(40), nullable=False)  # e.g., "10:00-11:00"
    status: Mapped[str] = mapped_column(String(30), default="requested", nullable=False, index=True)
    # requested, confirmed, rejected, rescheduled, completed, cancelled
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    feedback: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    property = relationship("Property", lazy="selectin")
    agent = relationship("Agent", lazy="selectin")
    customer = relationship("CrmCustomer", lazy="selectin")

    __table_args__ = (
        Index("ix_site_visits_conflict", "property_id", "visit_date", "time_slot"),
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    property_id: Mapped[Optional[int]] = mapped_column(ForeignKey("properties.id", ondelete="SET NULL"), nullable=True)
    subject: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
