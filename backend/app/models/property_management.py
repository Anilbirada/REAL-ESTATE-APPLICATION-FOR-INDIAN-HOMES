from datetime import datetime, date, timezone
from typing import Optional
from sqlalchemy import (
    String, Boolean, DateTime, Date, ForeignKey, Integer, Float, Text, Numeric, Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class PropertyServiceCategory(Base):
    """Configurable Property Management service categories & transparent fees."""
    __tablename__ = "property_service_categories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    base_fee_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    fee_model: Mapped[str] = mapped_column(String(60), default="per_service", nullable=False)  # per_service, monthly_pct, fixed_annual
    fee_disclosure: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PropertyManagementEnquiry(Base):
    """Public NRI & Property Management enquiries with international phone support."""
    __tablename__ = "property_management_enquiries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    enquiry_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    country_code: Mapped[str] = mapped_column(String(12), default="+91", nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    property_location: Mapped[str] = mapped_column(String(200), nullable=False)
    property_type: Mapped[str] = mapped_column(String(80), nullable=False)
    required_service: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    additional_requirements: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    status: Mapped[str] = mapped_column(String(40), default="new", nullable=False, index=True)
    # new, contacted, qualified, inspection_scheduled, proposal_sent, converted, in_progress, completed, rejected
    assigned_manager_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notification_status: Mapped[str] = mapped_column(String(40), default="recorded", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    assigned_manager = relationship("User", foreign_keys=[assigned_manager_user_id], lazy="selectin")


class ManagedPropertyCase(Base):
    """A Bengaluru property enrolled under Indian Homes NRI / Property Management."""
    __tablename__ = "property_management_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    property_id: Mapped[Optional[int]] = mapped_column(ForeignKey("properties.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_manager_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    property_title: Mapped[str] = mapped_column(String(255), nullable=False)
    property_type: Mapped[str] = mapped_column(String(80), default="apartment", nullable=False)
    locality: Mapped[str] = mapped_column(String(150), nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    pincode: Mapped[Optional[str]] = mapped_column(String(12), nullable=True)
    country_of_residence: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    overseas_address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    overseas_phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    preferred_comm_channel: Mapped[str] = mapped_column(String(30), default="whatsapp", nullable=False)
    auto_approve_budget_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=2500, nullable=False)
    approval_threshold_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=5000, nullable=False)
    emergency_maintenance_allowed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    status: Mapped[str] = mapped_column(String(30), default="available", nullable=False, index=True)
    # available, rented, under_maintenance, vacant, archived
    monthly_expected_rent_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    management_fee_inr: Mapped[float] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    ownership_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    owner = relationship("User", foreign_keys=[owner_user_id], lazy="selectin")
    assigned_manager = relationship("User", foreign_keys=[assigned_manager_user_id], lazy="selectin")


class ManagedTenant(Base):
    """Tenants managed under a Property Management Case."""
    __tablename__ = "managed_tenants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("property_management_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)  # pending, verified, rejected
    owner_approval_status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)  # pending, approved, rejected
    owner_approval_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verification_doc_media_id: Mapped[Optional[int]] = mapped_column(ForeignKey("stored_media.id", ondelete="SET NULL"), nullable=True)
    lease_start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    lease_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    monthly_rent_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    security_deposit_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    move_in_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    move_out_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    move_in_checklist_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    key_handover_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False, index=True)  # active, pending, moved_out
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class RentalPaymentRecord(Base):
    """Monthly rent accounting records (INR primary currency)."""
    __tablename__ = "rental_payment_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    receipt_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("property_management_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id: Mapped[Optional[int]] = mapped_column(ForeignKey("managed_tenants.id", ondelete="SET NULL"), nullable=True, index=True)
    billing_month: Mapped[str] = mapped_column(String(20), nullable=False)  # e.g. "2026-12"
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount_inr: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    paid_amount_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)  # pending, paid, overdue, partial
    payment_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PropertyInspection(Base):
    """Scheduled & completed property inspections with room condition reports & photos."""
    __tablename__ = "property_inspections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    inspection_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("property_management_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    inspector_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    inspector_name: Mapped[str] = mapped_column(String(150), nullable=False)
    inspection_type: Mapped[str] = mapped_column(String(40), default="periodic", nullable=False)  # periodic, move_in, move_out
    scheduled_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="scheduled", nullable=False, index=True)  # scheduled, in_progress, completed, cancelled
    room_conditions_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    remarks: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    photos_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    shared_with_owner: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PartnerApplication(Base):
    """Become a Partner applications (only approved partners eligible for assignment)."""
    __tablename__ = "partner_applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    partner_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    service_category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(100), default="Bengaluru", nullable=False)
    experience_years: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    business_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    document_media_id: Mapped[Optional[int]] = mapped_column(ForeignKey("stored_media.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)
    # pending, under_review, approved, rejected, suspended
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PropertyServiceRequest(Base):
    """NRI Property Maintenance & Service Requests with owner expense approval."""
    __tablename__ = "property_service_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("property_management_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_manager_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_partner_id: Mapped[Optional[int]] = mapped_column(ForeignKey("partner_applications.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_provider_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_cost_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    final_invoice_inr: Mapped[Optional[float]] = mapped_column(Numeric(12, 2), nullable=True)
    owner_expense_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    owner_completion_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="requested", nullable=False, index=True)
    # requested, under_review, quotation_pending, awaiting_owner_approval, approved, assigned, in_progress, completed, awaiting_owner_review, closed, cancelled
    before_photos_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    after_photos_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    completion_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class PropertyServiceDocument(Base):
    """Private owner/property documents (strictly RBAC protected, never public URLs)."""
    __tablename__ = "property_service_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("property_management_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(60), nullable=False)  # sale_deed, khata, tax_receipt, rental_agreement, inspection_report, invoice, payment_receipt, identity
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    media_id: Mapped[int] = mapped_column(ForeignKey("stored_media.id", ondelete="CASCADE"), nullable=False)
    uploaded_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# ==============================================================================
# RENTAL AGREEMENT & REMOTE DIGITAL SIGNATURE MODELS
# ==============================================================================
class RentalAgreementTemplate(Base):
    """Reusable HTML/structured templates for Karnataka/Bengaluru rental agreements."""
    __tablename__ = "rental_agreement_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    body_template: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ManagedRentalAgreement(Base):
    """Versioned NRI Rental Agreement with Owner Approval, Remote Signing, e-Stamp & Registration tracking."""
    __tablename__ = "managed_rental_agreements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agreement_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)  # IHP-RA-2026-0001
    case_id: Mapped[Optional[int]] = mapped_column(ForeignKey("property_management_cases.id", ondelete="SET NULL"), nullable=True, index=True)
    property_id: Mapped[Optional[int]] = mapped_column(ForeignKey("properties.id", ondelete="SET NULL"), nullable=True, index=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    owner_name: Mapped[str] = mapped_column(String(150), nullable=False)
    owner_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    owner_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    tenant_name: Mapped[str] = mapped_column(String(150), nullable=False)
    tenant_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    tenant_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    property_address: Mapped[str] = mapped_column(Text, nullable=False)

    agreement_type: Mapped[str] = mapped_column(String(60), default="residential_11_months", nullable=False)
    monthly_rent_inr: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    security_deposit_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    maintenance_charges_inr: Mapped[float] = mapped_column(Numeric(10, 2), default=0, nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    lock_in_months: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    notice_period_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    utility_terms: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    usage_conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    custom_clauses: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    document_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    signing_method: Mapped[str] = mapped_column(String(40), default="handwritten_electronic", nullable=False)
    # handwritten_electronic | cca_esign

    status: Mapped[str] = mapped_column(String(40), default="draft", nullable=False, index=True)
    # draft, pending_admin_review, awaiting_owner_approval, owner_changes_requested,
    # awaiting_owner_signature, owner_signed, awaiting_tenant_signature, tenant_signed,
    # awaiting_witness_signatures, awaiting_estamp, awaiting_registration,
    # pending_legal_verification, ready_for_finalisation, completed, rejected, cancelled, expired

    owner_approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    owner_approval_version: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    owner_change_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Karnataka e-Stamping & Registration Formalities (transparent assisted workflow)
    estamp_status: Mapped[str] = mapped_column(String(30), default="not_started", nullable=False)  # not_started, pending, completed
    estamp_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    stamp_duty_inr: Mapped[Optional[float]] = mapped_column(Numeric(10, 2), nullable=True)
    registration_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    registration_status: Mapped[str] = mapped_column(String(30), default="not_required", nullable=False)  # not_required, pending, completed
    registration_number: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    finalized_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finalized_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    signers: Mapped[list["AgreementSigner"]] = relationship(
        back_populates="agreement", cascade="all, delete-orphan", order_by="AgreementSigner.id", lazy="selectin"
    )


class AgreementSigner(Base):
    """Per-signer secure expiring invitation & captured signature record."""
    __tablename__ = "agreement_signers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agreement_id: Mapped[int] = mapped_column(ForeignKey("managed_rental_agreements.id", ondelete="CASCADE"), nullable=False, index=True)
    agreement_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False)  # owner, tenant, witness_1, witness_2, authorised_rep
    signer_name: Mapped[str] = mapped_column(String(150), nullable=False)
    signer_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    signer_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)

    signing_token: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    token_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    token_revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)  # pending, invited, signed, declined
    signature_method: Mapped[str] = mapped_column(String(40), default="handwritten_electronic", nullable=False)
    signature_image_b64: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    consent_accepted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    signed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    signed_document_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    signer_ip: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    signer_user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    agreement: Mapped["ManagedRentalAgreement"] = relationship(back_populates="signers")


class AgreementAuditLog(Base):
    """Immutable audit trail for every rental agreement action."""
    __tablename__ = "agreement_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    agreement_id: Mapped[int] = mapped_column(ForeignKey("managed_rental_agreements.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_label: Mapped[str] = mapped_column(String(150), nullable=False)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class PropertyActivityEvent(Base):
    """Immutable chronological activity timeline for every NRI managed property."""
    __tablename__ = "property_activity_timeline"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[Optional[int]] = mapped_column(ForeignKey("property_management_cases.id", ondelete="CASCADE"), nullable=True, index=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_name: Mapped[str] = mapped_column(String(150), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(50), default="system", nullable=False)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    entity_type: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    entity_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class ManagementServicePlan(Base):
    """Admin-configurable Zero-Brokerage Property Management Plans (no code changes needed)."""
    __tablename__ = "management_service_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(140), nullable=False)
    tagline: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    monthly_fee_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    percentage_fee_pct: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    onboarding_fee_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    inspection_fee_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    maintenance_coord_fee_pct: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    gst_pct: Mapped[float] = mapped_column(Numeric(5, 2), default=18.0, nullable=False)
    inclusions_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    exclusions_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    terms_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ManagementServiceSubscription(Base):
    """Owner's accepted Management Service Agreement with locked disclosed fees."""
    __tablename__ = "management_service_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    subscription_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("property_management_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("management_service_plans.id", ondelete="RESTRICT"), nullable=False)

    # Snapshot of agreed fees — immutable without fresh owner acceptance
    agreed_monthly_fee_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    agreed_percentage_fee_pct: Mapped[float] = mapped_column(Numeric(5, 2), default=0, nullable=False)
    agreed_onboarding_fee_inr: Mapped[float] = mapped_column(Numeric(12, 2), default=0, nullable=False)
    agreed_gst_pct: Mapped[float] = mapped_column(Numeric(5, 2), default=18.0, nullable=False)
    terms_accepted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    terms_accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="requested", nullable=False, index=True)
    # requested, active, termination_requested, terminated, rejected
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    plan = relationship("ManagementServicePlan", lazy="selectin")


class TenantRentalApplication(Base):
    """Tenant-submitted rental application for a managed Bengaluru property."""
    __tablename__ = "tenant_rental_applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    case_id: Mapped[int] = mapped_column(ForeignKey("property_management_cases.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)

    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    employer_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    monthly_income_inr: Mapped[Optional[float]] = mapped_column(Numeric(14, 2), nullable=True)
    move_in_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    occupants_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    kyc_status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False)  # pending, verified, rejected
    owner_decision: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)  # pending, approved, rejected, info_requested
    status: Mapped[str] = mapped_column(String(30), default="submitted", nullable=False, index=True)
    # submitted, under_review, awaiting_owner_approval, approved, rejected, withdrawn
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class NriSupportTicket(Base):
    """Owner & Tenant Support Tickets / Complaints / Renewal & Termination Requests."""
    __tablename__ = "nri_support_tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    case_id: Mapped[Optional[int]] = mapped_column(ForeignKey("property_management_cases.id", ondelete="SET NULL"), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(50), default="general_support", nullable=False)
    # general_support, complaint, dispute, renewal_request, move_out_notice, termination_request, sale_request
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="open", nullable=False, index=True)
    # open, in_progress, resolved, closed
    admin_response: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    user = relationship("User", lazy="selectin")
