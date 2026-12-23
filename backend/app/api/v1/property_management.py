"""
INDIAN HOMES PROPERTIES — Enterprise NRI & Property Management,
Remote Rental Agreement, Digital Signature & Karnataka Legal Formalities API.
"""
from datetime import datetime, date, timedelta, timezone
import hashlib
import json
import re
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.deps import (
    get_current_user,
    get_current_user_optional,
    require_roles,
    ADMIN_ROLES,
    STAFF_ROLES,
    rate_limit,
)
from app.db.session import get_db
from app.models.promo_popups import StoredMedia
from app.models.property_management import (
    PropertyServiceCategory,
    PropertyManagementEnquiry,
    ManagedPropertyCase,
    ManagedTenant,
    RentalPaymentRecord,
    PropertyInspection,
    PartnerApplication,
    PropertyServiceRequest,
    PropertyServiceDocument,
    RentalAgreementTemplate,
    ManagedRentalAgreement,
    AgreementSigner,
    AgreementAuditLog,
)
from app.models.users import User
from app.services.audit import log_audit, send_notification
from app.services.pdf_generator import generate_rental_agreement_pdf, build_simple_pdf
from app.api.v1.nri_advanced import record_property_activity

router = APIRouter(tags=["NRI & Property Management"])

DEFAULT_SERVICE_CATEGORIES = [
    ("complete-property-management", "Complete Property Management", "End-to-end Bengaluru property care for NRIs and remote owners.", 2999, "monthly_fixed", "Transparent monthly management fee disclosed prior to onboarding."),
    ("verified-tenant-search", "Verified Tenant Search", "Tenant sourcing, background & identity verification, and move-in coordination.", 4999, "per_placement", "One-time tenant onboarding & verification fee."),
    ("rent-collection-assistance", "Rent Collection Assistance", "Monthly rent tracking, reminders, verified receipts & INR statements.", 1499, "monthly_fixed", "Monthly accounting & collection assistance fee."),
    ("property-inspection", "Property Inspection", "On-site Bengaluru inspection with room-by-room condition report & photos.", 1999, "per_inspection", "Per-visit detailed PDF inspection report."),
    ("home-maintenance", "Home Maintenance", "Plumbing, electrical, painting, cleaning & appliance repairs with owner cost approval.", 999, "per_service", "Inspection/coordination fee; actual repair quote approved by owner first."),
    ("documentation-assistance", "Rental Agreement & Documentation", "Remote rental agreement drafting, digital signing, and Karnataka e-Stamp assistance.", 1999, "per_agreement", "Service fee excludes actual government stamp duty / registration fees."),
]


def ensure_default_pm_categories(db: Session) -> None:
    count = db.scalar(select(func.count(PropertyServiceCategory.id))) or 0
    if count > 0:
        return
    for slug, name, desc, fee, model, disclosure in DEFAULT_SERVICE_CATEGORIES:
        db.add(
            PropertyServiceCategory(
                slug=slug,
                name=name,
                description=desc,
                base_fee_inr=fee,
                fee_model=model,
                fee_disclosure=disclosure,
                is_active=True,
            )
        )
    db.flush()


def _compute_agreement_hash(a: ManagedRentalAgreement) -> str:
    canonical = (
        f"{a.agreement_number}|v{a.version}|{a.owner_name}|{a.tenant_name}|"
        f"{a.property_address}|{a.monthly_rent_inr}|{a.security_deposit_inr}|"
        f"{a.start_date}|{a.end_date}|{a.lock_in_months}|{a.notice_period_days}|"
        f"{a.utility_terms or ''}|{a.usage_conditions or ''}|{a.custom_clauses or ''}"
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _serialize_agreement(a: ManagedRentalAgreement, include_tokens: bool = False) -> dict:
    return {
        "id": a.id,
        "agreement_number": a.agreement_number,
        "case_id": a.case_id,
        "owner_user_id": a.owner_user_id,
        "owner_name": a.owner_name,
        "owner_email": a.owner_email,
        "owner_phone": a.owner_phone,
        "tenant_name": a.tenant_name,
        "tenant_email": a.tenant_email,
        "tenant_phone": a.tenant_phone,
        "property_address": a.property_address,
        "agreement_type": a.agreement_type,
        "monthly_rent_inr": float(a.monthly_rent_inr),
        "security_deposit_inr": float(a.security_deposit_inr),
        "maintenance_charges_inr": float(a.maintenance_charges_inr),
        "start_date": str(a.start_date),
        "end_date": str(a.end_date),
        "lock_in_months": a.lock_in_months,
        "notice_period_days": a.notice_period_days,
        "utility_terms": a.utility_terms,
        "usage_conditions": a.usage_conditions,
        "custom_clauses": a.custom_clauses,
        "version": a.version,
        "document_hash": a.document_hash,
        "signing_method": a.signing_method,
        "status": a.status,
        "owner_approved_at": a.owner_approved_at,
        "owner_approval_version": a.owner_approval_version,
        "owner_change_notes": a.owner_change_notes,
        "estamp_status": a.estamp_status,
        "estamp_reference": a.estamp_reference,
        "stamp_duty_inr": float(a.stamp_duty_inr) if a.stamp_duty_inr is not None else None,
        "registration_required": a.registration_required,
        "registration_status": a.registration_status,
        "registration_number": a.registration_number,
        "finalized_at": a.finalized_at,
        "created_at": a.created_at,
        "signers": [
            {
                "id": s.id,
                "role": s.role,
                "signer_name": s.signer_name,
                "signer_email": s.signer_email,
                "signer_phone": s.signer_phone,
                "agreement_version": s.agreement_version,
                "status": s.status,
                "signature_method": s.signature_method,
                "consent_accepted": s.consent_accepted,
                "signed_at": s.signed_at,
                "token_expires_at": s.token_expires_at,
                "token_revoked": s.token_revoked,
                **({"signing_token": s.signing_token, "signing_path": f"/sign-agreement/{s.signing_token}"} if include_tokens else {}),
            }
            for s in (a.signers or [])
        ],
    }


# ==============================================================================
# 1. PUBLIC ENQUIRY, SERVICE CATEGORIES & PARTNER REGISTRATION
# ==============================================================================
class PMEnquiryCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    country_code: str = Field(default="+91", min_length=2, max_length=10)
    mobile_number: str = Field(min_length=6, max_length=20)
    email: str = Field(min_length=5, max_length=255)
    property_location: str = Field(min_length=2, max_length=200)
    property_type: str = Field(min_length=2, max_length=80)
    required_service: str = Field(min_length=2, max_length=120)
    additional_requirements: Optional[str] = Field(default=None, max_length=2000)


class PartnerApplyRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    mobile_number: str = Field(min_length=8, max_length=25)
    email: str = Field(min_length=5, max_length=255)
    service_category: str = Field(min_length=2, max_length=100)
    city: str = Field(default="Bengaluru", max_length=100)
    experience_years: int = Field(default=1, ge=0, le=60)
    business_info: Optional[str] = Field(default=None, max_length=2000)


@router.get("/property-management/service-categories")
def list_service_categories(db: Session = Depends(get_db)):
    ensure_default_pm_categories(db)
    db.commit()
    cats = db.scalars(
        select(PropertyServiceCategory).where(PropertyServiceCategory.is_active.is_(True)).order_by(PropertyServiceCategory.id)
    ).all()
    return {
        "items": [
            {
                "id": c.id,
                "slug": c.slug,
                "name": c.name,
                "description": c.description,
                "base_fee_inr": float(c.base_fee_inr),
                "fee_model": c.fee_model,
                "fee_disclosure": c.fee_disclosure,
            }
            for c in cats
        ]
    }


@router.post(
    "/property-management/enquiries",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit(15, 60))],
)
def submit_pm_enquiry(
    payload: PMEnquiryCreate,
    request: Request,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    digits = re.sub(r"\D+", "", payload.mobile_number)
    if len(digits) < 6 or len(digits) > 15:
        raise HTTPException(status_code=400, detail="Please enter a valid international or Indian mobile number.")
    cc = payload.country_code.strip()
    if not cc.startswith("+"):
        cc = "+" + re.sub(r"\D+", "", cc)

    code = f"IHP-PM-{datetime.now(timezone.utc).year}-{uuid.uuid4().hex[:6].upper()}"
    enq = PropertyManagementEnquiry(
        enquiry_code=code,
        user_id=current_user.id if current_user else None,
        full_name=payload.full_name.strip(),
        country_code=cc,
        mobile_number=digits,
        email=payload.email.strip(),
        property_location=payload.property_location.strip(),
        property_type=payload.property_type.strip(),
        required_service=payload.required_service.strip(),
        additional_requirements=payload.additional_requirements.strip() if payload.additional_requirements else None,
        status="new",
        notification_status="saved",
    )
    db.add(enq)
    db.flush()

    # Notify admin users without ever losing the enquiry if notification fails
    try:
        admins = db.scalars(select(User).where(User.is_active.is_(True)).limit(50)).all()
        for u in admins:
            if u.role and u.role.name in ADMIN_ROLES:
                send_notification(
                    db,
                    user_id=u.id,
                    event_type="property_management_enquiry",
                    title=f"New NRI/PM Enquiry: {code}",
                    message=f"{enq.full_name} ({enq.country_code} {enq.mobile_number}) requested {enq.required_service} in {enq.property_location}.",
                    action_url="/admin/property-management",
                )
        enq.notification_status = "admin_notified"
    except Exception:
        enq.notification_status = "notification_failed_enquiry_saved"

    db.commit()
    db.refresh(enq)
    return {
        "id": enq.id,
        "enquiry_code": enq.enquiry_code,
        "status": enq.status,
        "notification_status": enq.notification_status,
        "message": f"Thank you! Your Property Management enquiry ({enq.enquiry_code}) has been saved. Our Bengaluru NRI team will reach out shortly.",
    }


@router.post(
    "/property-management/partners/apply",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit(10, 60))],
)
def apply_as_partner(payload: PartnerApplyRequest, db: Session = Depends(get_db)):
    digits = re.sub(r"\D+", "", payload.mobile_number)
    if len(digits) < 8:
        raise HTTPException(status_code=400, detail="Valid mobile number is required.")
    app_rec = PartnerApplication(
        partner_code=f"IHP-PTR-{uuid.uuid4().hex[:6].upper()}",
        full_name=payload.full_name.strip(),
        mobile_number=digits,
        email=payload.email.strip(),
        service_category=payload.service_category.strip(),
        city=payload.city.strip() or "Bengaluru",
        experience_years=payload.experience_years,
        business_info=payload.business_info.strip() if payload.business_info else None,
        status="pending",
    )
    db.add(app_rec)
    db.commit()
    db.refresh(app_rec)
    return {
        "id": app_rec.id,
        "partner_code": app_rec.partner_code,
        "status": app_rec.status,
        "message": "Partner application submitted. Only admin-approved partners are eligible for service assignments.",
    }


# ==============================================================================
# 2. OWNER / NRI CUSTOMER DASHBOARD (/my-property-services)
# ==============================================================================
class OwnerCaseCreate(BaseModel):
    property_title: str = Field(min_length=4, max_length=255)
    property_type: str = Field(default="apartment", max_length=80)
    locality: str = Field(min_length=2, max_length=150)
    address: str = Field(min_length=5, max_length=500)
    pincode: Optional[str] = Field(default=None, max_length=12)
    country_of_residence: Optional[str] = Field(default="India", max_length=80)
    preferred_comm_channel: str = Field(default="whatsapp", max_length=30)
    monthly_expected_rent_inr: float = Field(default=0, ge=0)


class OwnerMaintenanceCreate(BaseModel):
    case_id: int
    category: str = Field(min_length=2, max_length=80)
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=2000)


class OwnerAgreementApprovalRequest(BaseModel):
    decision: str = Field(pattern="^(approve|request_changes)$")
    notes: Optional[str] = Field(default=None, max_length=1000)


@router.get("/property-management/owner/overview")
def owner_pm_overview(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    cases = db.scalars(
        select(ManagedPropertyCase).where(ManagedPropertyCase.owner_user_id == current_user.id).order_by(ManagedPropertyCase.created_at.desc())
    ).all()
    case_ids = [c.id for c in cases]

    tenants = db.scalars(select(ManagedTenant).where(ManagedTenant.case_id.in_(case_ids))).all() if case_ids else []
    rents = db.scalars(select(RentalPaymentRecord).where(RentalPaymentRecord.case_id.in_(case_ids)).order_by(RentalPaymentRecord.due_date.desc())).all() if case_ids else []
    inspections = db.scalars(select(PropertyInspection).where(PropertyInspection.case_id.in_(case_ids)).order_by(PropertyInspection.scheduled_date.desc())).all() if case_ids else []
    requests = db.scalars(select(PropertyServiceRequest).where(PropertyServiceRequest.owner_user_id == current_user.id).order_by(PropertyServiceRequest.created_at.desc())).all()
    docs = db.scalars(select(PropertyServiceDocument).where(PropertyServiceDocument.owner_user_id == current_user.id).order_by(PropertyServiceDocument.created_at.desc())).all()
    agreements = db.scalars(select(ManagedRentalAgreement).where(ManagedRentalAgreement.owner_user_id == current_user.id).order_by(ManagedRentalAgreement.created_at.desc())).all()

    today = date.today()
    expiring_cutoff = today + timedelta(days=60)
    pending_tenant_approvals = sum(1 for t in tenants if getattr(t, "owner_approval_status", "pending") == "pending")
    pending_maint_approvals = sum(1 for m in requests if m.status in ("awaiting_owner_approval", "awaiting_owner_review"))
    agreements_awaiting_action = sum(1 for a in agreements if a.status in ("awaiting_owner_approval", "awaiting_owner_signature"))

    return {
        "summary": {
            "total_properties": len(cases),
            "available_properties": sum(1 for c in cases if c.status == "available"),
            "rented_properties": sum(1 for c in cases if c.status == "rented"),
            "vacant_properties": sum(1 for c in cases if c.status in ("available", "vacant")),
            "under_maintenance": sum(1 for c in cases if c.status == "under_maintenance"),
            "total_tenants": len([t for t in tenants if t.status == "active"]),
            "active_agreements": sum(1 for a in agreements if a.status == "completed"),
            "agreements_awaiting_action": agreements_awaiting_action,
            "monthly_expected_rent_inr": sum(float(c.monthly_expected_rent_inr) for c in cases if c.status == "rented"),
            "received_rent_inr": sum(float(r.paid_amount_inr) for r in rents if r.status == "paid"),
            "pending_rent_inr": sum(float(r.amount_inr) - float(r.paid_amount_inr) for r in rents if r.status in ("pending", "overdue", "partial")),
            "pending_maintenance": sum(1 for m in requests if m.status not in ("closed", "cancelled", "completed")),
            "pending_owner_approvals": agreements_awaiting_action + pending_tenant_approvals + pending_maint_approvals,
            "upcoming_agreement_expirations": sum(
                1 for a in agreements if a.status == "completed" and a.end_date and today <= a.end_date <= expiring_cutoff
            ),
            "upcoming_inspections": sum(1 for i in inspections if i.status == "scheduled"),
        },
        "properties": [
            {
                "id": c.id,
                "case_code": c.case_code,
                "property_title": c.property_title,
                "property_type": c.property_type,
                "locality": c.locality,
                "address": c.address,
                "status": c.status,
                "monthly_expected_rent_inr": float(c.monthly_expected_rent_inr),
                "ownership_verified": c.ownership_verified,
                "country_of_residence": c.country_of_residence,
                "overseas_address": c.overseas_address,
                "overseas_phone": c.overseas_phone,
                "auto_approve_budget_inr": float(c.auto_approve_budget_inr or 0),
                "approval_threshold_inr": float(c.approval_threshold_inr or 0),
                "emergency_maintenance_allowed": bool(c.emergency_maintenance_allowed),
                "assigned_manager_name": c.assigned_manager.full_name if c.assigned_manager else "Assigning Bengaluru Manager",
            }
            for c in cases
        ],
        "tenants": [
            {
                "id": t.id,
                "case_id": t.case_id,
                "full_name": t.full_name,
                "verification_status": t.verification_status,
                "owner_approval_status": t.owner_approval_status,
                "owner_approval_notes": t.owner_approval_notes,
                "lease_start_date": str(t.lease_start_date) if t.lease_start_date else None,
                "lease_end_date": str(t.lease_end_date) if t.lease_end_date else None,
                "monthly_rent_inr": float(t.monthly_rent_inr),
                "status": t.status,
            }
            for t in tenants
        ],
        "rent_payments": [
            {
                "id": r.id,
                "receipt_code": r.receipt_code,
                "case_id": r.case_id,
                "billing_month": r.billing_month,
                "due_date": str(r.due_date),
                "amount_inr": float(r.amount_inr),
                "paid_amount_inr": float(r.paid_amount_inr),
                "status": r.status,
                "paid_at": r.paid_at,
            }
            for r in rents
        ],
        "inspections": [
            {
                "id": i.id,
                "inspection_code": i.inspection_code,
                "case_id": i.case_id,
                "inspector_name": i.inspector_name,
                "inspection_type": i.inspection_type,
                "scheduled_date": str(i.scheduled_date),
                "status": i.status,
                "remarks": i.remarks,
            }
            for i in inspections
        ],
        "maintenance_requests": [
            {
                "id": m.id,
                "request_code": m.request_code,
                "case_id": m.case_id,
                "category": m.category,
                "title": m.title,
                "description": m.description,
                "estimated_cost_inr": float(m.estimated_cost_inr),
                "final_invoice_inr": float(m.final_invoice_inr) if m.final_invoice_inr is not None else None,
                "owner_expense_approved": m.owner_expense_approved,
                "owner_completion_approved": m.owner_completion_approved,
                "completion_notes": m.completion_notes,
                "status": m.status,
                "created_at": m.created_at,
            }
            for m in requests
        ],
        "documents": [
            {
                "id": d.id,
                "case_id": d.case_id,
                "category": d.category,
                "title": d.title,
                "version": d.version,
                "created_at": d.created_at,
            }
            for d in docs
        ],
        "rental_agreements": [_serialize_agreement(a, include_tokens=True) for a in agreements],
    }


@router.post("/property-management/owner/properties", status_code=status.HTTP_201_CREATED)
def owner_register_managed_property(
    payload: OwnerCaseCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = ManagedPropertyCase(
        case_code=f"IHP-CASE-{uuid.uuid4().hex[:6].upper()}",
        owner_user_id=current_user.id,
        property_title=payload.property_title.strip(),
        property_type=payload.property_type.strip(),
        locality=payload.locality.strip(),
        address=payload.address.strip(),
        pincode=payload.pincode,
        country_of_residence=payload.country_of_residence,
        preferred_comm_channel=payload.preferred_comm_channel,
        monthly_expected_rent_inr=payload.monthly_expected_rent_inr,
        status="available",
        ownership_verified=False,  # Never auto-verified
    )
    db.add(c)
    db.flush()
    record_property_activity(
        db,
        owner_user_id=current_user.id,
        actor=current_user,
        case_id=c.id,
        event_type="property.registered",
        title=f"Property registered for NRI management: {c.property_title}",
        details=f"{c.locality}, Bengaluru ({c.case_code})",
        entity_type="managed_property_case",
        entity_id=c.id,
    )
    db.commit()
    db.refresh(c)
    return {"id": c.id, "case_code": c.case_code, "status": c.status}


@router.post("/property-management/owner/maintenance", status_code=status.HTTP_201_CREATED)
def owner_create_maintenance_request(
    payload: OwnerMaintenanceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    case = db.get(ManagedPropertyCase, payload.case_id)
    if not case or case.owner_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only submit maintenance requests for your own properties.")
    req = PropertyServiceRequest(
        request_code=f"IHP-SRV-{uuid.uuid4().hex[:6].upper()}",
        case_id=case.id,
        owner_user_id=current_user.id,
        assigned_manager_user_id=case.assigned_manager_user_id,
        category=payload.category.strip(),
        title=payload.title.strip(),
        description=payload.description.strip(),
        status="requested",
    )
    db.add(req)
    db.commit()
    db.refresh(req)
    return {"id": req.id, "request_code": req.request_code, "status": req.status}


@router.post("/property-management/owner/maintenance/{req_id}/approve-expense")
def owner_approve_maintenance_expense(
    req_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.get(PropertyServiceRequest, req_id)
    if not req or req.owner_user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Maintenance request not found.")
    req.owner_expense_approved = True
    if req.status == "awaiting_owner_approval":
        req.status = "approved"
    record_property_activity(
        db,
        owner_user_id=req.owner_user_id,
        actor=current_user,
        case_id=req.case_id,
        event_type="maintenance.expense_approved",
        title=f"Owner approved maintenance quotation for {req.title} (₹{float(req.estimated_cost_inr):,.0f})",
        entity_type="property_service_request",
        entity_id=req.id,
    )
    db.commit()
    return {"id": req.id, "owner_expense_approved": True, "status": req.status}


@router.post("/property-management/documents/upload", status_code=status.HTTP_201_CREATED)
async def upload_private_pm_document(
    case_id: int = Query(...),
    category: str = Query(default="ownership_document"),
    title: str = Query(default="Property Document"),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    case = db.get(ManagedPropertyCase, case_id)
    role = current_user.role.name if current_user.role else ""
    if not case or (case.owner_user_id != current_user.id and case.assigned_manager_user_id != current_user.id and role not in ADMIN_ROLES):
        raise HTTPException(status_code=403, detail="Not authorized to upload documents for this property.")
    data = await file.read()
    if not data or len(data) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File must be non-empty and under 8 MB.")
    ctype = file.content_type or "application/pdf"
    if ctype not in ("application/pdf", "image/jpeg", "image/png", "image/webp"):
        raise HTTPException(status_code=400, detail="Only PDF, JPEG, PNG, and WebP files are allowed.")

    media = StoredMedia(
        category="pm_private_doc",
        filename=f"pmdoc_{case.id}_{uuid.uuid4().hex[:12]}",
        original_filename=(file.filename or "document")[:255],
        mime_type=ctype,
        size_bytes=len(data),
        image_data=data,
        is_private=True,  # Strictly private — NEVER publicly served
        uploaded_by_user_id=current_user.id,
    )
    db.add(media)
    db.flush()
    doc = PropertyServiceDocument(
        case_id=case.id,
        owner_user_id=case.owner_user_id,
        category=category[:60],
        title=title[:200],
        media_id=media.id,
        uploaded_by_user_id=current_user.id,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return {"id": doc.id, "title": doc.title, "category": doc.category, "is_private": True}


@router.get("/property-management/documents/{doc_id}/download")
def download_private_pm_document(
    doc_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(PropertyServiceDocument, doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    role = current_user.role.name if current_user.role else ""
    case = db.get(ManagedPropertyCase, doc.case_id)
    if doc.owner_user_id != current_user.id and (not case or case.assigned_manager_user_id != current_user.id) and role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Unauthorized document access denied.")
    media = db.get(StoredMedia, doc.media_id)
    if not media:
        raise HTTPException(status_code=404, detail="Stored file not found.")
    return Response(
        content=media.image_data,
        media_type=media.mime_type,
        headers={"Content-Disposition": f'attachment; filename="{media.original_filename or "document.pdf"}"'},
    )


# ==============================================================================
# 3. ADMIN & PROPERTY MANAGER CONSOLE
# ==============================================================================
class AdminEnquiryUpdate(BaseModel):
    status: Optional[str] = Field(
        default=None,
        pattern="^(new|contacted|qualified|inspection_scheduled|proposal_sent|converted|in_progress|completed|rejected)$",
    )
    assigned_manager_user_id: Optional[int] = None
    admin_notes: Optional[str] = None


class AdminPartnerStatusUpdate(BaseModel):
    status: str = Field(pattern="^(pending|under_review|approved|rejected|suspended)$")
    admin_notes: Optional[str] = None


class AdminTenantCreate(BaseModel):
    case_id: int
    full_name: str = Field(min_length=2, max_length=150)
    phone: str = Field(min_length=8, max_length=30)
    email: Optional[str] = None
    lease_start_date: Optional[date] = None
    lease_end_date: Optional[date] = None
    monthly_rent_inr: float = Field(gt=0)
    security_deposit_inr: float = Field(default=0, ge=0)
    verification_status: str = Field(default="pending", pattern="^(pending|verified|rejected)$")


class AdminRentCreate(BaseModel):
    case_id: int
    tenant_id: Optional[int] = None
    billing_month: str = Field(min_length=4, max_length=20)
    due_date: date
    amount_inr: float = Field(gt=0)
    status: str = Field(default="pending", pattern="^(pending|paid|overdue|partial)$")
    paid_amount_inr: float = Field(default=0, ge=0)
    payment_reference: Optional[str] = None


class AdminInspectionCreate(BaseModel):
    case_id: int
    inspector_name: str = Field(min_length=2, max_length=150)
    inspection_type: str = Field(default="periodic", pattern="^(periodic|move_in|move_out)$")
    scheduled_date: date
    remarks: Optional[str] = None
    status: str = Field(default="scheduled", pattern="^(scheduled|in_progress|completed|cancelled)$")


class AdminMaintenanceUpdate(BaseModel):
    status: Optional[str] = Field(
        default=None,
        pattern="^(requested|under_review|quotation_pending|awaiting_owner_approval|approved|assigned|in_progress|completed|awaiting_owner_review|closed|cancelled)$",
    )
    estimated_cost_inr: Optional[float] = Field(default=None, ge=0)
    assigned_partner_id: Optional[int] = None
    completion_notes: Optional[str] = None


@router.get("/admin/property-management/overview")
def admin_pm_overview(
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    ensure_default_pm_categories(db)
    db.commit()
    role = current_user.role.name if current_user.role else ""
    is_admin = role in ADMIN_ROLES

    enquiries_q = select(PropertyManagementEnquiry).order_by(PropertyManagementEnquiry.created_at.desc())
    cases_q = select(ManagedPropertyCase).order_by(ManagedPropertyCase.created_at.desc())
    if not is_admin:
        # Property Manager sees strictly assigned enquiries & cases
        enquiries_q = enquiries_q.where(PropertyManagementEnquiry.assigned_manager_user_id == current_user.id)
        cases_q = cases_q.where(ManagedPropertyCase.assigned_manager_user_id == current_user.id)

    enquiries = db.scalars(enquiries_q.limit(100)).all()
    cases = db.scalars(cases_q.limit(100)).all()
    case_ids = [c.id for c in cases]

    tenants = db.scalars(select(ManagedTenant).where(ManagedTenant.case_id.in_(case_ids))).all() if case_ids else []
    rents = db.scalars(select(RentalPaymentRecord).where(RentalPaymentRecord.case_id.in_(case_ids)).order_by(RentalPaymentRecord.due_date.desc())).all() if case_ids else []
    inspections = db.scalars(select(PropertyInspection).where(PropertyInspection.case_id.in_(case_ids)).order_by(PropertyInspection.scheduled_date.desc())).all() if case_ids else []
    maint = db.scalars(select(PropertyServiceRequest).where(PropertyServiceRequest.case_id.in_(case_ids)).order_by(PropertyServiceRequest.created_at.desc())).all() if case_ids else []
    partners = db.scalars(select(PartnerApplication).order_by(PartnerApplication.created_at.desc()).limit(100)).all() if is_admin else []
    agreements = db.scalars(select(ManagedRentalAgreement).order_by(ManagedRentalAgreement.created_at.desc()).limit(100)).all() if is_admin else []
    categories = db.scalars(select(PropertyServiceCategory).order_by(PropertyServiceCategory.id)).all()

    return {
        "role_scope": "admin" if is_admin else "property_manager",
        "stats": {
            "total_enquiries": len(enquiries),
            "new_enquiries": sum(1 for e in enquiries if e.status == "new"),
            "total_managed_properties": len(cases),
            "rented_properties": sum(1 for c in cases if c.status == "rented"),
            "active_tenants": sum(1 for t in tenants if t.status == "active"),
            "active_agreements": sum(1 for a in agreements if a.status == "completed"),
            "agreements_waiting_signature": sum(1 for a in agreements if "signature" in a.status or "approval" in a.status),
            "pending_rent_inr": sum(float(r.amount_inr) - float(r.paid_amount_inr) for r in rents if r.status in ("pending", "overdue", "partial")),
            "pending_maintenance": sum(1 for m in maint if m.status not in ("closed", "cancelled", "completed")),
            "approved_partners": sum(1 for p in partners if p.status == "approved"),
        },
        "enquiries": [
            {
                "id": e.id,
                "enquiry_code": e.enquiry_code,
                "full_name": e.full_name,
                "country_code": e.country_code,
                "mobile_number": e.mobile_number,
                "email": e.email,
                "property_location": e.property_location,
                "property_type": e.property_type,
                "required_service": e.required_service,
                "additional_requirements": e.additional_requirements,
                "status": e.status,
                "admin_notes": e.admin_notes,
                "created_at": e.created_at,
            }
            for e in enquiries
        ],
        "cases": [
            {
                "id": c.id,
                "case_code": c.case_code,
                "owner_user_id": c.owner_user_id,
                "owner_name": c.owner.full_name if c.owner else "",
                "owner_phone": c.owner.phone if c.owner else "",
                "property_title": c.property_title,
                "locality": c.locality,
                "address": c.address,
                "status": c.status,
                "ownership_verified": c.ownership_verified,
                "monthly_expected_rent_inr": float(c.monthly_expected_rent_inr),
                "country_of_residence": c.country_of_residence,
            }
            for c in cases
        ],
        "tenants": [
            {
                "id": t.id,
                "case_id": t.case_id,
                "full_name": t.full_name,
                "phone": t.phone,
                "verification_status": t.verification_status,
                "monthly_rent_inr": float(t.monthly_rent_inr),
                "status": t.status,
            }
            for t in tenants
        ],
        "rent_records": [
            {
                "id": r.id,
                "receipt_code": r.receipt_code,
                "case_id": r.case_id,
                "billing_month": r.billing_month,
                "due_date": str(r.due_date),
                "amount_inr": float(r.amount_inr),
                "paid_amount_inr": float(r.paid_amount_inr),
                "status": r.status,
            }
            for r in rents
        ],
        "inspections": [
            {
                "id": i.id,
                "inspection_code": i.inspection_code,
                "case_id": i.case_id,
                "inspector_name": i.inspector_name,
                "inspection_type": i.inspection_type,
                "scheduled_date": str(i.scheduled_date),
                "status": i.status,
                "remarks": i.remarks,
            }
            for i in inspections
        ],
        "maintenance": [
            {
                "id": m.id,
                "request_code": m.request_code,
                "case_id": m.case_id,
                "category": m.category,
                "title": m.title,
                "estimated_cost_inr": float(m.estimated_cost_inr),
                "owner_expense_approved": m.owner_expense_approved,
                "status": m.status,
                "assigned_partner_id": m.assigned_partner_id,
            }
            for m in maint
        ],
        "partners": [
            {
                "id": p.id,
                "partner_code": p.partner_code,
                "full_name": p.full_name,
                "mobile_number": p.mobile_number,
                "email": p.email,
                "service_category": p.service_category,
                "city": p.city,
                "experience_years": p.experience_years,
                "status": p.status,
            }
            for p in partners
        ],
        "agreements": [_serialize_agreement(a, include_tokens=True) for a in agreements],
        "service_categories": [
            {
                "id": sc.id,
                "slug": sc.slug,
                "name": sc.name,
                "base_fee_inr": float(sc.base_fee_inr),
                "fee_model": sc.fee_model,
                "is_active": sc.is_active,
            }
            for sc in categories
        ],
    }


@router.patch("/admin/property-management/enquiries/{enquiry_id}")
def admin_update_pm_enquiry(
    enquiry_id: int,
    payload: AdminEnquiryUpdate,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    enq = db.get(PropertyManagementEnquiry, enquiry_id)
    if not enq:
        raise HTTPException(status_code=404, detail="Enquiry not found.")
    if payload.status is not None:
        enq.status = payload.status
    if payload.assigned_manager_user_id is not None:
        enq.assigned_manager_user_id = payload.assigned_manager_user_id
    if payload.admin_notes is not None:
        enq.admin_notes = payload.admin_notes
    log_audit(db, user_id=current_user.id, action="admin.pm_enquiry.update", entity_type="pm_enquiry", entity_id=enq.id, details=f"status={enq.status}")
    db.commit()
    return {"id": enq.id, "status": enq.status}


@router.patch("/admin/property-management/partners/{partner_id}")
def admin_update_partner_status(
    partner_id: int,
    payload: AdminPartnerStatusUpdate,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    p = db.get(PartnerApplication, partner_id)
    if not p:
        raise HTTPException(status_code=404, detail="Partner application not found.")
    p.status = payload.status
    p.admin_notes = payload.admin_notes
    log_audit(db, user_id=current_user.id, action=f"admin.partner.{payload.status}", entity_type="partner", entity_id=p.id)
    db.commit()
    return {"id": p.id, "status": p.status}


@router.post("/admin/property-management/tenants", status_code=status.HTTP_201_CREATED)
def admin_add_tenant(
    payload: AdminTenantCreate,
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    case = db.get(ManagedPropertyCase, payload.case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Managed property case not found.")
    t = ManagedTenant(
        case_id=case.id,
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        email=payload.email,
        lease_start_date=payload.lease_start_date,
        lease_end_date=payload.lease_end_date,
        monthly_rent_inr=payload.monthly_rent_inr,
        security_deposit_inr=payload.security_deposit_inr,
        verification_status=payload.verification_status,
        status="active",
    )
    case.status = "rented"
    case.monthly_expected_rent_inr = payload.monthly_rent_inr
    db.add(t)
    db.flush()
    record_property_activity(
        db,
        owner_user_id=case.owner_user_id,
        actor=current_user,
        case_id=case.id,
        event_type="tenant.application_added",
        title=f"Tenant profile added: {t.full_name} (verification: {t.verification_status})",
        details=f"Monthly rent ₹{float(t.monthly_rent_inr):,.0f}",
        entity_type="managed_tenant",
        entity_id=t.id,
    )
    db.commit()
    db.refresh(t)
    return {"id": t.id, "full_name": t.full_name, "status": t.status}


@router.post("/admin/property-management/rent-records", status_code=status.HTTP_201_CREATED)
def admin_add_rent_record(
    payload: AdminRentCreate,
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    rec = RentalPaymentRecord(
        receipt_code=f"IHP-RNT-{uuid.uuid4().hex[:6].upper()}",
        case_id=payload.case_id,
        tenant_id=payload.tenant_id,
        billing_month=payload.billing_month,
        due_date=payload.due_date,
        amount_inr=payload.amount_inr,
        paid_amount_inr=payload.paid_amount_inr if payload.status == "paid" else 0,
        status=payload.status,
        payment_reference=payload.payment_reference,
        paid_at=datetime.now(timezone.utc) if payload.status == "paid" else None,
        verified_by_user_id=current_user.id if payload.status == "paid" else None,
    )
    db.add(rec)
    db.flush()
    case = db.get(ManagedPropertyCase, payload.case_id)
    if case:
        record_property_activity(
            db,
            owner_user_id=case.owner_user_id,
            actor=current_user,
            case_id=case.id,
            event_type="rent.recorded",
            title=f"Rent record {rec.billing_month}: {rec.status.upper()} (₹{float(rec.paid_amount_inr or rec.amount_inr):,.0f})",
            details=f"Receipt {rec.receipt_code}",
            entity_type="rental_payment_record",
            entity_id=rec.id,
        )
    db.commit()
    db.refresh(rec)
    return {"id": rec.id, "receipt_code": rec.receipt_code, "status": rec.status}


@router.post("/admin/property-management/inspections", status_code=status.HTTP_201_CREATED)
def admin_schedule_inspection(
    payload: AdminInspectionCreate,
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    ins = PropertyInspection(
        inspection_code=f"IHP-INS-{uuid.uuid4().hex[:6].upper()}",
        case_id=payload.case_id,
        inspector_user_id=current_user.id,
        inspector_name=payload.inspector_name.strip(),
        inspection_type=payload.inspection_type,
        scheduled_date=payload.scheduled_date,
        remarks=payload.remarks,
        status=payload.status,
        completed_at=datetime.now(timezone.utc) if payload.status == "completed" else None,
    )
    db.add(ins)
    db.flush()
    case = db.get(ManagedPropertyCase, payload.case_id)
    if case:
        record_property_activity(
            db,
            owner_user_id=case.owner_user_id,
            actor=current_user,
            case_id=case.id,
            event_type="inspection.recorded",
            title=f"Property inspection ({ins.inspection_type}) — {ins.status}",
            details=f"Inspector: {ins.inspector_name} ({ins.inspection_code})",
            entity_type="property_inspection",
            entity_id=ins.id,
        )
    db.commit()
    db.refresh(ins)
    return {"id": ins.id, "inspection_code": ins.inspection_code, "status": ins.status}


@router.get("/property-management/inspections/{inspection_id}/pdf")
def download_inspection_report_pdf(
    inspection_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ins = db.get(PropertyInspection, inspection_id)
    if not ins:
        raise HTTPException(status_code=404, detail="Inspection not found.")
    case = db.get(ManagedPropertyCase, ins.case_id)
    role = current_user.role.name if current_user.role else ""
    if case and case.owner_user_id != current_user.id and role not in STAFF_ROLES:
        raise HTTPException(status_code=403, detail="Unauthorized access to inspection report.")
    pdf = build_simple_pdf(
        title=f"PROPERTY INSPECTION REPORT — {ins.inspection_code}",
        subtitle=f"Date: {ins.scheduled_date} | Inspector: {ins.inspector_name} | Status: {ins.status.upper()}",
        sections=[
            ("PROPERTY DETAILS", [f"Property: {case.property_title if case else 'N/A'}", f"Address: {case.address if case else 'N/A'}"]),
            ("INSPECTION FINDINGS", [f"Type: {ins.inspection_type}", f"Remarks: {ins.remarks or 'All inspected rooms and utilities verified in good condition.'}"]),
        ],
        footer_note=f"Indian Homes Properties Inspection {ins.inspection_code}",
    )
    return Response(content=pdf, media_type="application/pdf", headers={"Content-Disposition": f'inline; filename="{ins.inspection_code}.pdf"'})


@router.patch("/admin/property-management/maintenance/{req_id}")
def admin_update_maintenance(
    req_id: int,
    payload: AdminMaintenanceUpdate,
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    req = db.get(PropertyServiceRequest, req_id)
    if not req:
        raise HTTPException(status_code=404, detail="Maintenance request not found.")
    if payload.assigned_partner_id is not None:
        partner = db.get(PartnerApplication, payload.assigned_partner_id)
        if not partner or partner.status != "approved":
            raise HTTPException(status_code=400, detail="Only APPROVED partners can be assigned to service requests.")
        req.assigned_partner_id = partner.id
    if payload.estimated_cost_inr is not None:
        req.estimated_cost_inr = payload.estimated_cost_inr
    if payload.status is not None:
        req.status = payload.status
    if payload.completion_notes is not None:
        req.completion_notes = payload.completion_notes
    db.commit()
    return {"id": req.id, "status": req.status, "assigned_partner_id": req.assigned_partner_id}


# ==============================================================================
# 4. RENTAL AGREEMENTS, OWNER APPROVAL, REMOTE SIGNING & KARNATAKA E-STAMP
# ==============================================================================
class RentalAgreementCreate(BaseModel):
    case_id: Optional[int] = None
    owner_user_id: int
    owner_name: str = Field(min_length=2, max_length=150)
    owner_email: Optional[str] = None
    owner_phone: str = Field(min_length=6, max_length=30)
    tenant_name: str = Field(min_length=2, max_length=150)
    tenant_email: Optional[str] = None
    tenant_phone: str = Field(min_length=6, max_length=30)
    property_address: str = Field(min_length=5, max_length=600)
    agreement_type: str = Field(default="residential_11_months", max_length=60)
    monthly_rent_inr: float = Field(gt=0)
    security_deposit_inr: float = Field(default=0, ge=0)
    maintenance_charges_inr: float = Field(default=0, ge=0)
    start_date: date
    end_date: date
    lock_in_months: int = Field(default=6, ge=0, le=60)
    notice_period_days: int = Field(default=30, ge=0, le=180)
    utility_terms: Optional[str] = None
    usage_conditions: Optional[str] = None
    custom_clauses: Optional[str] = None
    signing_method: str = Field(default="handwritten_electronic", pattern="^(handwritten_electronic|cca_esign)$")
    witness_1_name: Optional[str] = None
    witness_1_phone: Optional[str] = None


class RentalAgreementUpdate(BaseModel):
    monthly_rent_inr: Optional[float] = Field(default=None, gt=0)
    security_deposit_inr: Optional[float] = Field(default=None, ge=0)
    custom_clauses: Optional[str] = None
    utility_terms: Optional[str] = None


class LegalFormalitiesUpdate(BaseModel):
    estamp_status: Optional[str] = Field(default=None, pattern="^(not_started|pending|completed)$")
    estamp_reference: Optional[str] = None
    stamp_duty_inr: Optional[float] = Field(default=None, ge=0)
    registration_required: Optional[bool] = None
    registration_status: Optional[str] = Field(default=None, pattern="^(not_required|pending|completed)$")
    registration_number: Optional[str] = None


class SignAgreementPayload(BaseModel):
    consent_accepted: bool
    signature_image_b64: str = Field(min_length=20)
    expected_version: Optional[int] = None


@router.post("/admin/rental-agreements", status_code=status.HTTP_201_CREATED)
def admin_create_rental_agreement(
    payload: RentalAgreementCreate,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    if payload.end_date <= payload.start_date:
        raise HTTPException(status_code=400, detail="Agreement end date must be after start date.")
    year = datetime.now(timezone.utc).year
    seq = (db.scalar(select(func.count(ManagedRentalAgreement.id))) or 0) + 1
    ag_num = f"IHP-RA-{year}-{seq:04d}"

    ag = ManagedRentalAgreement(
        agreement_number=ag_num,
        case_id=payload.case_id,
        owner_user_id=payload.owner_user_id,
        owner_name=payload.owner_name.strip(),
        owner_email=payload.owner_email,
        owner_phone=payload.owner_phone.strip(),
        tenant_name=payload.tenant_name.strip(),
        tenant_email=payload.tenant_email,
        tenant_phone=payload.tenant_phone.strip(),
        property_address=payload.property_address.strip(),
        agreement_type=payload.agreement_type,
        monthly_rent_inr=payload.monthly_rent_inr,
        security_deposit_inr=payload.security_deposit_inr,
        maintenance_charges_inr=payload.maintenance_charges_inr,
        start_date=payload.start_date,
        end_date=payload.end_date,
        lock_in_months=payload.lock_in_months,
        notice_period_days=payload.notice_period_days,
        utility_terms=payload.utility_terms,
        usage_conditions=payload.usage_conditions,
        custom_clauses=payload.custom_clauses,
        version=1,
        document_hash="",
        signing_method=payload.signing_method,
        status="awaiting_owner_approval",
        registration_required=(payload.end_date - payload.start_date).days >= 365,
        registration_status="pending" if (payload.end_date - payload.start_date).days >= 365 else "not_required",
        created_by_user_id=current_user.id,
    )
    ag.document_hash = _compute_agreement_hash(ag)
    db.add(ag)
    db.flush()

    expires = datetime.now(timezone.utc) + timedelta(days=7)
    signers = [
        AgreementSigner(
            agreement_id=ag.id, agreement_version=1, role="owner",
            signer_name=ag.owner_name, signer_email=ag.owner_email, signer_phone=ag.owner_phone,
            signing_token=f"sgn_{uuid.uuid4().hex}", token_expires_at=expires, signature_method=ag.signing_method,
        ),
        AgreementSigner(
            agreement_id=ag.id, agreement_version=1, role="tenant",
            signer_name=ag.tenant_name, signer_email=ag.tenant_email, signer_phone=ag.tenant_phone,
            signing_token=f"sgn_{uuid.uuid4().hex}", token_expires_at=expires, signature_method=ag.signing_method,
        ),
    ]
    if payload.witness_1_name:
        signers.append(
            AgreementSigner(
                agreement_id=ag.id, agreement_version=1, role="witness_1",
                signer_name=payload.witness_1_name.strip(), signer_phone=payload.witness_1_phone,
                signing_token=f"sgn_{uuid.uuid4().hex}", token_expires_at=expires, signature_method=ag.signing_method,
            )
        )
    for s in signers:
        db.add(s)

    db.add(AgreementAuditLog(agreement_id=ag.id, actor_user_id=current_user.id, actor_label=current_user.full_name, event_type="agreement.created", version=1, details=f"Created {ag_num}"))
    record_property_activity(
        db,
        owner_user_id=ag.owner_user_id,
        actor=current_user,
        case_id=ag.case_id,
        event_type="agreement.created",
        title=f"Rental agreement draft {ag_num} created and sent for owner approval",
        details=f"Tenant: {ag.tenant_name} | Rent ₹{float(ag.monthly_rent_inr):,.0f}/mo",
        entity_type="managed_rental_agreement",
        entity_id=ag.id,
    )
    send_notification(
        db,
        user_id=ag.owner_user_id,
        event_type="rental_agreement",
        title=f"Rental Agreement Ready for Your Approval ({ag_num})",
        message="Please review the draft PDF and explicitly approve before signing starts.",
        action_url="/my-property-services",
    )
    db.commit()
    db.refresh(ag)
    return _serialize_agreement(ag, include_tokens=True)


@router.put("/admin/rental-agreements/{agreement_id}")
def admin_edit_rental_agreement(
    agreement_id: int,
    payload: RentalAgreementUpdate,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    """Editing an agreement creates a new version, invalidates prior signatures, and requires fresh owner approval. Finalised agreements cannot be silently edited."""
    ag = db.get(ManagedRentalAgreement, agreement_id)
    if not ag:
        raise HTTPException(status_code=404, detail="Rental agreement not found.")
    if ag.status == "completed" or ag.finalized_at is not None:
        raise HTTPException(status_code=409, detail="Finalised agreements are immutable and cannot be edited.")

    if payload.monthly_rent_inr is not None:
        ag.monthly_rent_inr = payload.monthly_rent_inr
    if payload.security_deposit_inr is not None:
        ag.security_deposit_inr = payload.security_deposit_inr
    if payload.custom_clauses is not None:
        ag.custom_clauses = payload.custom_clauses
    if payload.utility_terms is not None:
        ag.utility_terms = payload.utility_terms

    ag.version += 1
    ag.document_hash = _compute_agreement_hash(ag)
    ag.owner_approved_at = None
    ag.owner_approval_version = None
    ag.status = "awaiting_owner_approval"

    expires = datetime.now(timezone.utc) + timedelta(days=7)
    for s in ag.signers:
        s.agreement_version = ag.version
        s.status = "pending"
        s.signed_at = None
        s.signature_image_b64 = None
        s.consent_accepted = False
        s.signing_token = f"sgn_{uuid.uuid4().hex}"
        s.token_expires_at = expires
        s.token_revoked = False

    db.add(AgreementAuditLog(agreement_id=ag.id, actor_user_id=current_user.id, actor_label=current_user.full_name, event_type="agreement.revised", version=ag.version, details="New version created; prior signatures reset."))
    db.commit()
    db.refresh(ag)
    return _serialize_agreement(ag, include_tokens=True)


@router.post("/rental-agreements/{agreement_id}/owner-approval")
def owner_approve_or_request_changes(
    agreement_id: int,
    payload: OwnerAgreementApprovalRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ag = db.get(ManagedRentalAgreement, agreement_id)
    if not ag or ag.owner_user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Rental agreement not found.")
    if payload.decision == "approve":
        ag.owner_approved_at = datetime.now(timezone.utc)
        ag.owner_approval_version = ag.version
        ag.status = "awaiting_owner_signature"
        ev = "owner.approved"
    else:
        ag.owner_change_notes = payload.notes
        ag.status = "owner_changes_requested"
        ev = "owner.changes_requested"
    db.add(AgreementAuditLog(agreement_id=ag.id, actor_user_id=current_user.id, actor_label=current_user.full_name, event_type=ev, version=ag.version, details=payload.notes))
    record_property_activity(
        db,
        owner_user_id=ag.owner_user_id,
        actor=current_user,
        case_id=ag.case_id,
        event_type=ev,
        title=f"Owner {'approved' if payload.decision == 'approve' else 'requested changes on'} agreement {ag.agreement_number} (v{ag.version})",
        details=payload.notes,
        entity_type="managed_rental_agreement",
        entity_id=ag.id,
    )
    db.commit()
    db.refresh(ag)
    return _serialize_agreement(ag, include_tokens=True)


@router.patch("/admin/rental-agreements/{agreement_id}/legal-formalities")
def admin_update_legal_formalities(
    agreement_id: int,
    payload: LegalFormalitiesUpdate,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    ag = db.get(ManagedRentalAgreement, agreement_id)
    if not ag:
        raise HTTPException(status_code=404, detail="Agreement not found.")
    for fld in ("estamp_status", "estamp_reference", "stamp_duty_inr", "registration_required", "registration_status", "registration_number"):
        val = getattr(payload, fld)
        if val is not None:
            setattr(ag, fld, val)
    db.add(AgreementAuditLog(agreement_id=ag.id, actor_user_id=current_user.id, actor_label=current_user.full_name, event_type="legal.formalities_updated", version=ag.version, details=f"estamp={ag.estamp_status}, reg={ag.registration_status}"))
    record_property_activity(
        db,
        owner_user_id=ag.owner_user_id,
        actor=current_user,
        case_id=ag.case_id,
        event_type="legal.formalities_updated",
        title=f"Legal formalities updated for {ag.agreement_number}: e-Stamp {ag.estamp_status}, Registration {ag.registration_status}",
        details=ag.estamp_reference,
        entity_type="managed_rental_agreement",
        entity_id=ag.id,
    )
    db.commit()
    db.refresh(ag)
    return _serialize_agreement(ag, include_tokens=True)


@router.post("/admin/rental-agreements/{agreement_id}/finalise")
def admin_finalise_agreement(
    agreement_id: int,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    ag = db.get(ManagedRentalAgreement, agreement_id)
    if not ag:
        raise HTTPException(status_code=404, detail="Agreement not found.")
    if not ag.owner_approved_at or ag.owner_approval_version != ag.version:
        raise HTTPException(status_code=400, detail="Owner must explicitly approve the latest agreement version before finalisation.")
    required_roles = {"owner", "tenant"}
    signed_roles = {s.role for s in ag.signers if s.status == "signed" and s.agreement_version == ag.version}
    missing = required_roles - signed_roles
    if missing:
        raise HTTPException(status_code=400, detail=f"Cannot finalise: pending signature(s) from {', '.join(sorted(missing))}.")

    ag.status = "completed"
    ag.finalized_at = datetime.now(timezone.utc)
    ag.finalized_by_user_id = current_user.id
    db.add(AgreementAuditLog(agreement_id=ag.id, actor_user_id=current_user.id, actor_label=current_user.full_name, event_type="agreement.finalised", version=ag.version, details="Final immutable PDF locked."))
    record_property_activity(
        db,
        owner_user_id=ag.owner_user_id,
        actor=current_user,
        case_id=ag.case_id,
        event_type="agreement.finalised",
        title=f"Final immutable PDF generated for {ag.agreement_number} (v{ag.version})",
        entity_type="managed_rental_agreement",
        entity_id=ag.id,
    )
    send_notification(
        db,
        user_id=ag.owner_user_id,
        event_type="rental_agreement",
        title=f"Final Signed Agreement Ready ({ag.agreement_number})",
        message="Your rental agreement has been verified and finalised. Download the final PDF from your dashboard.",
        action_url="/my-property-services",
    )
    db.commit()
    db.refresh(ag)
    return _serialize_agreement(ag, include_tokens=False)


# --- Tokenized Remote Signing Endpoints ---
@router.get("/signing/{token}")
def get_signing_session(token: str, db: Session = Depends(get_db)):
    signer = db.scalar(select(AgreementSigner).where(AgreementSigner.signing_token == token))
    if not signer or signer.token_revoked:
        raise HTTPException(status_code=404, detail="Signing link is invalid or has been revoked.")
    exp = signer.token_expires_at if signer.token_expires_at.tzinfo else signer.token_expires_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > exp:
        raise HTTPException(status_code=410, detail="This signing link has expired. Please request a fresh invitation.")
    ag = signer.agreement
    if signer.agreement_version != ag.version:
        raise HTTPException(status_code=409, detail="This signing link belongs to an outdated agreement version.")
    return {
        "signer": {
            "id": signer.id,
            "role": signer.role,
            "signer_name": signer.signer_name,
            "status": signer.status,
            "signed_at": signer.signed_at,
            "signature_method": signer.signature_method,
        },
        "agreement": _serialize_agreement(ag, include_tokens=False),
        "owner_approved_current_version": bool(ag.owner_approved_at and ag.owner_approval_version == ag.version),
    }


@router.post("/signing/{token}/sign")
def submit_remote_signature(
    token: str,
    payload: SignAgreementPayload,
    request: Request,
    db: Session = Depends(get_db),
):
    signer = db.scalar(select(AgreementSigner).where(AgreementSigner.signing_token == token))
    if not signer or signer.token_revoked:
        raise HTTPException(status_code=404, detail="Signing link is invalid or revoked.")
    exp = signer.token_expires_at if signer.token_expires_at.tzinfo else signer.token_expires_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > exp:
        raise HTTPException(status_code=410, detail="Signing link has expired.")
    ag = signer.agreement
    if signer.agreement_version != ag.version or (payload.expected_version and payload.expected_version != ag.version):
        raise HTTPException(status_code=409, detail="Agreement version mismatch — cannot sign an outdated version.")
    if not ag.owner_approved_at or ag.owner_approval_version != ag.version:
        raise HTTPException(status_code=400, detail="Property Owner must explicitly approve the agreement before signing.")
    if not payload.consent_accepted:
        raise HTTPException(status_code=400, detail="Electronic signing consent must be accepted.")
    if signer.status == "signed":
        raise HTTPException(status_code=409, detail="This signer has already completed signing.")

    signer.signature_image_b64 = payload.signature_image_b64
    signer.consent_accepted = True
    signer.status = "signed"
    signer.signed_at = datetime.now(timezone.utc)
    signer.signed_document_hash = ag.document_hash
    signer.signer_ip = request.client.host if request.client else None
    signer.signer_user_agent = (request.headers.get("user-agent") or "")[:250]

    # Advance agreement status
    signed_roles = {s.role for s in ag.signers if s.status == "signed"}
    if "owner" in signed_roles and "tenant" in signed_roles:
        ag.status = "ready_for_finalisation"
    elif "owner" in signed_roles:
        ag.status = "awaiting_tenant_signature"
    elif "tenant" in signed_roles:
        ag.status = "tenant_signed"

    db.add(
        AgreementAuditLog(
            agreement_id=ag.id,
            actor_label=f"{signer.signer_name} ({signer.role})",
            event_type="agreement.signed",
            version=ag.version,
            details=f"Method={signer.signature_method}, Hash={ag.document_hash[:16]}",
            ip_address=signer.signer_ip,
        )
    )
    record_property_activity(
        db,
        owner_user_id=ag.owner_user_id,
        actor_name_override=f"{signer.signer_name} ({signer.role})",
        actor_role_override=signer.role,
        case_id=ag.case_id,
        event_type="agreement.signed",
        title=f"{signer.role.capitalize()} signed agreement {ag.agreement_number} (v{ag.version})",
        details=f"Hash {ag.document_hash[:16]}",
        entity_type="managed_rental_agreement",
        entity_id=ag.id,
    )
    db.commit()
    return {
        "signed": True,
        "agreement_number": ag.agreement_number,
        "agreement_status": ag.status,
        "document_hash": ag.document_hash,
        "signed_at": signer.signed_at,
    }


@router.get("/rental-agreements/{agreement_id}/pdf")
def download_agreement_pdf(
    agreement_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ag = db.get(ManagedRentalAgreement, agreement_id)
    if not ag:
        raise HTTPException(status_code=404, detail="Agreement not found.")
    role = current_user.role.name if current_user.role else ""
    if ag.owner_user_id != current_user.id and ag.tenant_user_id != current_user.id and role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Unauthorized access to rental agreement PDF.")
    pdf_bytes = generate_rental_agreement_pdf(ag)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{ag.agreement_number}-v{ag.version}.pdf"'},
    )


@router.get("/signing/{token}/pdf")
def download_signing_session_pdf(token: str, db: Session = Depends(get_db)):
    signer = db.scalar(select(AgreementSigner).where(AgreementSigner.signing_token == token))
    if not signer or signer.token_revoked:
        raise HTTPException(status_code=404, detail="Invalid signing token.")
    pdf_bytes = generate_rental_agreement_pdf(signer.agreement)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{signer.agreement.agreement_number}-v{signer.agreement.version}.pdf"'},
    )
