from datetime import datetime, date, timezone
from typing import Optional
from sqlalchemy import String, Boolean, DateTime, Date, ForeignKey, Integer, Text, Numeric, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    booking_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False, index=True)
    buyer_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    agent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("agents.id", ondelete="SET NULL"), nullable=True, index=True)

    customer_name: Mapped[str] = mapped_column(String(150), nullable=False)
    customer_email: Mapped[str] = mapped_column(String(255), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(25), nullable=False)
    booking_amount_inr: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    total_property_price_inr: Mapped[float] = mapped_column(Numeric(15, 2), nullable=False)

    status: Mapped[str] = mapped_column(String(30), default="requested", nullable=False, index=True)
    # requested, reserved, confirmed, agreement_signed, completed, cancelled, refunded
    payment_status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)
    # pending, processing, successful, failed, refunded, partially_refunded
    agreement_document_id: Mapped[Optional[int]] = mapped_column(ForeignKey("property_documents.id", ondelete="SET NULL"), nullable=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    refund_amount_inr: Mapped[Optional[float]] = mapped_column(Numeric(14, 2), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    property = relationship("Property", lazy="selectin")
    buyer = relationship("User", foreign_keys=[buyer_user_id], lazy="selectin")


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    transaction_ref: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    property_id: Mapped[Optional[int]] = mapped_column(ForeignKey("properties.id", ondelete="SET NULL"), nullable=True, index=True)
    booking_id: Mapped[Optional[int]] = mapped_column(ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    transaction_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    # booking_payment, rent_payment, security_deposit, commission, builder_payout, refund, expense
    amount_inr: Mapped[float] = mapped_column(Numeric(15, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    receipt_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    transaction_id: Mapped[Optional[int]] = mapped_column(ForeignKey("transactions.id", ondelete="SET NULL"), nullable=True, index=True)
    booking_id: Mapped[Optional[int]] = mapped_column(ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True, index=True)
    rental_agreement_id: Mapped[Optional[int]] = mapped_column(ForeignKey("rental_agreements.id", ondelete="SET NULL"), nullable=True, index=True)
    payer_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    payment_category: Mapped[str] = mapped_column(String(40), default="booking", nullable=False)
    # booking, rent, security_deposit, builder_payment, commission
    provider: Mapped[str] = mapped_column(String(40), default="razorpay_test", nullable=False)
    provider_order_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    provider_payment_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    payment_method: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)  # upi, netbanking, card_tokenized, neft
    amount_inr: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    refunded_amount_inr: Mapped[float] = mapped_column(Numeric(14, 2), default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)
    # pending, processing, successful, failed, refunded, partially_refunded
    is_test_mode: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class RentalAgreement(Base):
    __tablename__ = "rental_agreements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agreement_number: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False, index=True)
    tenant_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    landlord_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)

    monthly_rent_inr: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    security_deposit_inr: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    rent_due_day: Mapped[int] = mapped_column(Integer, default=5, nullable=False)  # 1..28
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False, index=True)
    # draft, active, expiring_soon, renewed, terminated, expired
    document_id: Mapped[Optional[int]] = mapped_column(ForeignKey("property_documents.id", ondelete="SET NULL"), nullable=True)
    terms_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    property = relationship("Property", lazy="selectin")
    tenant = relationship("User", foreign_keys=[tenant_user_id], lazy="selectin")
    landlord = relationship("User", foreign_keys=[landlord_user_id], lazy="selectin")
    rent_payments: Mapped[list["RentPayment"]] = relationship(back_populates="agreement", cascade="all, delete-orphan", lazy="selectin")


class RentPayment(Base):
    __tablename__ = "rent_payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rental_agreement_id: Mapped[int] = mapped_column(ForeignKey("rental_agreements.id", ondelete="CASCADE"), nullable=False, index=True)
    billing_month: Mapped[str] = mapped_column(String(20), nullable=False)  # e.g., "2026-12"
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    amount_inr: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    late_fee_inr: Mapped[float] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)
    # pending, paid, overdue, partial
    payment_id: Mapped[Optional[int]] = mapped_column(ForeignKey("payments.id", ondelete="SET NULL"), nullable=True)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    agreement: Mapped["RentalAgreement"] = relationship(back_populates="rent_payments")


class MaintenanceRequest(Base):
    __tablename__ = "maintenance_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rental_agreement_id: Mapped[int] = mapped_column(ForeignKey("rental_agreements.id", ondelete="CASCADE"), nullable=False, index=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="open", nullable=False)  # open, in_progress, resolved, closed
    estimated_cost_inr: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Commission(Base):
    __tablename__ = "commissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    booking_id: Mapped[Optional[int]] = mapped_column(ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True)
    property_id: Mapped[Optional[int]] = mapped_column(ForeignKey("properties.id", ondelete="SET NULL"), nullable=True)
    deal_value_inr: Mapped[float] = mapped_column(Numeric(15, 2), nullable=False)
    commission_rate_pct: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    commission_amount_inr: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)  # pending, approved, paid
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    agent = relationship("Agent", lazy="selectin")


class Expense(Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recorded_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    property_id: Mapped[Optional[int]] = mapped_column(ForeignKey("properties.id", ondelete="SET NULL"), nullable=True)
    category: Mapped[str] = mapped_column(String(60), nullable=False)  # marketing, legal, maintenance, operations, office
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    amount_inr: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
