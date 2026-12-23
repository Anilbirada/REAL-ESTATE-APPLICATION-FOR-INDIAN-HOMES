"""
INDIAN HOMES PROPERTIES — Advanced NRI Property Management APIs
Extends property_management.py with:
- Immutable My Property Activity Timeline
- Owner Expense Budget & Overseas Controls
- Owner Tenant Application Approval/Rejection
- Owner Maintenance Completion Review
- WhatsApp Business Cloud API Agreement Signing Invitations
- Financial Transparency Statement (INR official + indicative FX estimates) & PDF Export
- Dedicated RBAC-Isolated Service Provider Portal (/provider/jobs)
- Admin Ownership Verification
"""
from datetime import datetime, timezone
import json
import re
import urllib.parse
import urllib.request
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user, require_roles, ADMIN_ROLES, STAFF_ROLES
from app.db.session import get_db
from app.models.property_management import (
    ManagedPropertyCase,
    ManagedTenant,
    RentalPaymentRecord,
    PropertyServiceRequest,
    PropertyInspection,
    ManagedRentalAgreement,
    AgreementSigner,
    AgreementAuditLog,
    PropertyActivityEvent,
)
from app.models.users import User
from app.services.audit import log_audit, send_notification
from app.services.pdf_generator import build_simple_pdf
from app.services.nri_demo_seed import (
    NRI_TEST_DATASETS,
    seed_five_nri_test_datasets,
    clear_five_nri_test_datasets,
)

router = APIRouter(tags=["NRI Advanced Operations"])

# Indicative display-only FX rates (1 foreign unit -> INR); official accounting is ALWAYS INR
INDICATIVE_INR_PER_UNIT = {
    "GBP": 107.0,
    "USD": 84.5,
    "AED": 23.0,
    "SGD": 63.0,
}


def record_property_activity(
    db: Session,
    *,
    owner_user_id: int,
    actor: Optional[User] = None,
    actor_name_override: Optional[str] = None,
    actor_role_override: Optional[str] = None,
    event_type: str,
    title: str,
    details: Optional[str] = None,
    case_id: Optional[int] = None,
    entity_type: Optional[str] = None,
    entity_id: Optional[int] = None,
) -> PropertyActivityEvent:
    ev = PropertyActivityEvent(
        case_id=case_id,
        owner_user_id=owner_user_id,
        actor_user_id=actor.id if actor else None,
        actor_name=actor_name_override or (actor.full_name if actor else "Indian Homes System"),
        actor_role=actor_role_override or (actor.role.name if actor and actor.role else "system"),
        event_type=event_type,
        title=title,
        details=details,
        entity_type=entity_type,
        entity_id=entity_id,
    )
    db.add(ev)
    return ev


# ==============================================================================
# Schemas
# ==============================================================================
class OwnerControlsUpdate(BaseModel):
    auto_approve_budget_inr: Optional[float] = Field(default=None, ge=0, le=500000)
    approval_threshold_inr: Optional[float] = Field(default=None, ge=0, le=1000000)
    emergency_maintenance_allowed: Optional[bool] = None
    country_of_residence: Optional[str] = Field(default=None, max_length=80)
    overseas_address: Optional[str] = Field(default=None, max_length=500)
    overseas_phone: Optional[str] = Field(default=None, max_length=40)
    preferred_comm_channel: Optional[str] = Field(default=None, pattern="^(whatsapp|email|phone|sms)$")


class OwnerTenantDecision(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    notes: Optional[str] = Field(default=None, max_length=500)


class OwnerCompletionReview(BaseModel):
    decision: str = Field(pattern="^(approve_close|request_rework)$")
    notes: Optional[str] = Field(default=None, max_length=500)


class WhatsAppInviteRequest(BaseModel):
    signer_role: str = Field(default="owner", pattern="^(owner|tenant|witness)$")
    base_url: str = Field(default="https://indian-homes.vercel.app", max_length=255)


class ProviderJobUpdateRequest(BaseModel):
    action: str = Field(pattern="^(accept|start_work|submit_completion)$")
    completion_notes: Optional[str] = Field(default=None, max_length=1500)
    final_invoice_inr: Optional[float] = Field(default=None, ge=0)
    after_photos: Optional[list[str]] = None


class AdminAssignProviderRequest(BaseModel):
    provider_user_id: int
    estimated_cost_inr: Optional[float] = Field(default=None, ge=0)


# ==============================================================================
# 1. IMMUTABLE PROPERTY ACTIVITY TIMELINE
# ==============================================================================
@router.get("/property-management/timeline")
def get_property_activity_timeline(
    case_id: Optional[int] = Query(default=None),
    limit: int = Query(default=60, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role = current_user.role.name if current_user.role else ""
    stmt = select(PropertyActivityEvent)
    if case_id is not None:
        case = db.get(ManagedPropertyCase, case_id)
        if case and case.owner_user_id != current_user.id and role not in STAFF_ROLES:
            raise HTTPException(status_code=403, detail="Not authorized to view activity for this property.")
        stmt = stmt.where(PropertyActivityEvent.case_id == case_id)
    if role not in STAFF_ROLES:
        stmt = stmt.where(PropertyActivityEvent.owner_user_id == current_user.id)
    rows = db.scalars(stmt.order_by(PropertyActivityEvent.created_at.desc(), PropertyActivityEvent.id.desc()).limit(limit)).all()
    return [
        {
            "id": r.id,
            "case_id": r.case_id,
            "owner_user_id": r.owner_user_id,
            "actor_name": r.actor_name,
            "actor_role": r.actor_role,
            "event_type": r.event_type,
            "title": r.title,
            "details": r.details,
            "entity_type": r.entity_type,
            "entity_id": r.entity_id,
            "created_at": r.created_at,
        }
        for r in rows
    ]


# ==============================================================================
# 2. OWNER EXPENSE BUDGET & OVERSEAS CONTROLS
# ==============================================================================
@router.put("/property-management/owner/properties/{case_id}/controls")
def update_owner_property_controls(
    case_id: int,
    payload: OwnerControlsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    case = db.get(ManagedPropertyCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Managed property not found.")
    role = current_user.role.name if current_user.role else ""
    if case.owner_user_id != current_user.id and role not in STAFF_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized to update controls for this property.")

    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(case, k, v)

    record_property_activity(
        db,
        owner_user_id=case.owner_user_id,
        actor=current_user,
        case_id=case.id,
        event_type="owner.controls_updated",
        title="Owner updated maintenance budget & communication controls",
        details=f"auto_approve=₹{float(case.auto_approve_budget_inr):,.0f}, threshold=₹{float(case.approval_threshold_inr):,.0f}",
        entity_type="managed_property_case",
        entity_id=case.id,
    )
    log_audit(db, user_id=current_user.id, action="nri.controls_update", entity_type="managed_property_case", entity_id=case.id)
    db.commit()
    db.refresh(case)
    return {
        "id": case.id,
        "case_code": case.case_code,
        "auto_approve_budget_inr": float(case.auto_approve_budget_inr),
        "approval_threshold_inr": float(case.approval_threshold_inr),
        "emergency_maintenance_allowed": case.emergency_maintenance_allowed,
        "country_of_residence": case.country_of_residence,
        "overseas_address": case.overseas_address,
        "overseas_phone": case.overseas_phone,
        "preferred_comm_channel": case.preferred_comm_channel,
    }


# ==============================================================================
# 3. ADMIN VERIFY OWNER & PROPERTY OWNERSHIP
# ==============================================================================
@router.post("/admin/property-management/cases/{case_id}/verify")
def admin_verify_managed_property(
    case_id: int,
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    case = db.get(ManagedPropertyCase, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Managed property not found.")
    case.ownership_verified = True
    record_property_activity(
        db,
        owner_user_id=case.owner_user_id,
        actor=current_user,
        case_id=case.id,
        event_type="property.ownership_verified",
        title=f"Property ownership verified for {case.property_title}",
        details=f"Verified by {current_user.full_name} ({case.case_code})",
        entity_type="managed_property_case",
        entity_id=case.id,
    )
    send_notification(
        db,
        user_id=case.owner_user_id,
        event_type="ownership_verified",
        title=f"Property Verified: {case.property_title}",
        message=f"Our Bengaluru team has verified ownership for {case.case_code}.",
        action_url="/my-property-services",
    )
    log_audit(db, user_id=current_user.id, action="nri.property_verify", entity_type="managed_property_case", entity_id=case.id)
    db.commit()
    return {"id": case.id, "case_code": case.case_code, "ownership_verified": True}


# ==============================================================================
# 4. OWNER TENANT APPLICATION APPROVAL / REJECTION
# ==============================================================================
@router.post("/property-management/owner/tenants/{tenant_id}/decision")
def owner_decide_tenant(
    tenant_id: int,
    payload: OwnerTenantDecision,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tenant = db.get(ManagedTenant, tenant_id)
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant record not found.")
    case = db.get(ManagedPropertyCase, tenant.case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Managed property not found.")
    role = current_user.role.name if current_user.role else ""
    if case.owner_user_id != current_user.id and role not in STAFF_ROLES:
        raise HTTPException(status_code=403, detail="Only the authorized property owner can approve or reject tenants.")

    if payload.decision == "approve":
        tenant.owner_approval_status = "approved"
        tenant.status = "active"
        case.status = "rented"
        ev_title = f"Owner approved tenant {tenant.full_name}"
    else:
        tenant.owner_approval_status = "rejected"
        tenant.status = "rejected"
        ev_title = f"Owner rejected tenant application ({tenant.full_name})"

    tenant.owner_approval_notes = payload.notes
    record_property_activity(
        db,
        owner_user_id=case.owner_user_id,
        actor=current_user,
        case_id=case.id,
        event_type=f"tenant.owner_{payload.decision}d",
        title=ev_title,
        details=payload.notes,
        entity_type="managed_tenant",
        entity_id=tenant.id,
    )
    log_audit(db, user_id=current_user.id, action=f"nri.tenant_{payload.decision}", entity_type="managed_tenant", entity_id=tenant.id)
    db.commit()
    return {
        "id": tenant.id,
        "full_name": tenant.full_name,
        "owner_approval_status": tenant.owner_approval_status,
        "status": tenant.status,
    }


# ==============================================================================
# 5. OWNER MAINTENANCE COMPLETION REVIEW & PROVIDER PORTAL
# ==============================================================================
@router.post("/property-management/owner/maintenance/{req_id}/review-completion")
def owner_review_maintenance_completion(
    req_id: int,
    payload: OwnerCompletionReview,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.get(PropertyServiceRequest, req_id)
    if not req:
        raise HTTPException(status_code=404, detail="Maintenance request not found.")
    role = current_user.role.name if current_user.role else ""
    if req.owner_user_id != current_user.id and role not in STAFF_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized to review this maintenance request.")

    if payload.decision == "approve_close":
        req.owner_completion_approved = True
        req.status = "closed"
        ev_title = f"Owner approved completed work & closed {req.request_code}"
    else:
        req.owner_completion_approved = False
        req.status = "in_progress"
        ev_title = f"Owner requested rework on {req.request_code}"

    if payload.notes:
        req.completion_notes = f"{req.completion_notes or ''}\n[Owner Review]: {payload.notes}".strip()

    record_property_activity(
        db,
        owner_user_id=req.owner_user_id,
        actor=current_user,
        case_id=req.case_id,
        event_type=f"maintenance.{payload.decision}",
        title=ev_title,
        details=payload.notes,
        entity_type="property_service_request",
        entity_id=req.id,
    )
    log_audit(db, user_id=current_user.id, action=f"nri.maintenance_{payload.decision}", entity_type="property_service_request", entity_id=req.id)
    db.commit()
    return {"id": req.id, "request_code": req.request_code, "status": req.status, "owner_completion_approved": req.owner_completion_approved}


@router.post("/admin/property-management/maintenance/{req_id}/assign-provider")
def admin_assign_service_provider(
    req_id: int,
    payload: AdminAssignProviderRequest,
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    req = db.get(PropertyServiceRequest, req_id)
    if not req:
        raise HTTPException(status_code=404, detail="Maintenance request not found.")
    case = db.get(ManagedPropertyCase, req.case_id)
    provider = db.get(User, payload.provider_user_id)
    if not provider:
        raise HTTPException(status_code=404, detail="Service provider user not found.")

    if payload.estimated_cost_inr is not None:
        req.estimated_cost_inr = payload.estimated_cost_inr

    # Enforce owner expense authority threshold!
    threshold = float(case.approval_threshold_inr) if case else 5000.0
    if float(req.estimated_cost_inr) > threshold and not req.owner_expense_approved:
        req.status = "awaiting_owner_approval"
        req.assigned_provider_user_id = provider.id
        record_property_activity(
            db,
            owner_user_id=req.owner_user_id,
            actor=current_user,
            case_id=req.case_id,
            event_type="maintenance.quotation_uploaded",
            title=f"Quotation ₹{float(req.estimated_cost_inr):,.0f} uploaded for {req.title} (awaiting owner approval)",
            details=f"Exceeds owner auto-approval threshold of ₹{threshold:,.0f}",
            entity_type="property_service_request",
            entity_id=req.id,
        )
        db.commit()
        return {
            "id": req.id,
            "status": req.status,
            "owner_approval_required": True,
            "message": f"Estimated cost ₹{float(req.estimated_cost_inr):,.0f} exceeds owner threshold ₹{threshold:,.0f}. Awaiting owner approval.",
        }

    req.assigned_provider_user_id = provider.id
    req.status = "assigned"
    record_property_activity(
        db,
        owner_user_id=req.owner_user_id,
        actor=current_user,
        case_id=req.case_id,
        event_type="maintenance.provider_assigned",
        title=f"Service provider {provider.full_name} assigned to {req.request_code}",
        entity_type="property_service_request",
        entity_id=req.id,
    )
    log_audit(db, user_id=current_user.id, action="nri.assign_provider", entity_type="property_service_request", entity_id=req.id)
    db.commit()
    return {"id": req.id, "status": req.status, "assigned_provider_user_id": provider.id, "owner_approval_required": False}


@router.get("/property-management/provider/jobs")
def provider_list_assigned_jobs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Dedicated Service Provider portal: strictly returns ONLY jobs assigned to the authenticated provider."""
    rows = db.scalars(
        select(PropertyServiceRequest)
        .where(PropertyServiceRequest.assigned_provider_user_id == current_user.id)
        .order_by(PropertyServiceRequest.created_at.desc())
    ).all()
    return [
        {
            "id": r.id,
            "request_code": r.request_code,
            "case_id": r.case_id,
            "category": r.category,
            "title": r.title,
            "description": r.description,
            "estimated_cost_inr": float(r.estimated_cost_inr),
            "final_invoice_inr": float(r.final_invoice_inr) if r.final_invoice_inr is not None else None,
            "owner_expense_approved": r.owner_expense_approved,
            "status": r.status,
            "completion_notes": r.completion_notes,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/property-management/provider/jobs/{req_id}/update")
def provider_update_assigned_job(
    req_id: int,
    payload: ProviderJobUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.get(PropertyServiceRequest, req_id)
    if not req:
        raise HTTPException(status_code=404, detail="Job not found.")
    if req.assigned_provider_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only update maintenance jobs assigned to you.")

    if payload.action == "accept":
        req.status = "assigned"
        ev_title = f"Service provider {current_user.full_name} accepted job {req.request_code}"
    elif payload.action == "start_work":
        req.status = "in_progress"
        ev_title = f"Work started on {req.request_code} ({req.title})"
    else:
        req.status = "awaiting_owner_review"
        if payload.final_invoice_inr is not None:
            req.final_invoice_inr = payload.final_invoice_inr
        if payload.completion_notes:
            req.completion_notes = payload.completion_notes
        if payload.after_photos:
            req.after_photos_json = json.dumps(payload.after_photos)
        ev_title = f"Service completed for {req.request_code} — awaiting owner review"
        send_notification(
            db,
            user_id=req.owner_user_id,
            event_type="maintenance_completed",
            title=f"Maintenance Completed: {req.title}",
            message=f"Final invoice ₹{float(req.final_invoice_inr or req.estimated_cost_inr):,.0f}. Please review and approve.",
            action_url="/my-property-services",
        )

    record_property_activity(
        db,
        owner_user_id=req.owner_user_id,
        actor=current_user,
        case_id=req.case_id,
        event_type=f"provider.{payload.action}",
        title=ev_title,
        details=payload.completion_notes,
        entity_type="property_service_request",
        entity_id=req.id,
    )
    log_audit(db, user_id=current_user.id, action=f"provider.job_{payload.action}", entity_type="property_service_request", entity_id=req.id)
    db.commit()
    return {
        "id": req.id,
        "request_code": req.request_code,
        "status": req.status,
        "final_invoice_inr": float(req.final_invoice_inr) if req.final_invoice_inr is not None else None,
    }


# ==============================================================================
# 6. WHATSAPP BUSINESS CLOUD API AGREEMENT INVITATION
# ==============================================================================
@router.post("/admin/rental-agreements/{agreement_id}/send-whatsapp")
def send_agreement_whatsapp_invite(
    agreement_id: int,
    payload: WhatsAppInviteRequest,
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    ag = db.get(ManagedRentalAgreement, agreement_id)
    if not ag:
        raise HTTPException(status_code=404, detail="Rental agreement not found.")

    signer = next((s for s in ag.signers if s.role == payload.signer_role and not s.token_revoked), None)
    if not signer:
        raise HTTPException(status_code=404, detail=f"No active {payload.signer_role} signer found on this agreement.")

    signing_url = f"{payload.base_url.rstrip('/')}/sign-agreement/{signer.signing_token}"
    digits = re.sub(r"\D+", "", signer.signer_phone or "")
    msg_text = (
        f"Hello {signer.signer_name}, your Indian Homes Properties Rental Agreement "
        f"({ag.agreement_number}, v{ag.version}) is ready for review & remote signing: {signing_url}"
    )
    wa_deep_link = f"https://wa.me/{digits}?text={urllib.parse.quote(msg_text)}" if digits else None

    sent_via_api = False
    is_demo_agreement = (ag.agreement_number or "").startswith("IHP-RA-DEMO-")
    provider_configured = bool(settings.WHATSAPP_ACCESS_TOKEN and settings.WHATSAPP_PHONE_NUMBER_ID)
    api_error = None

    # Safety: NEVER send real WhatsApp messages for demo/test agreements
    if is_demo_agreement:
        api_error = "DEMO NOTIFICATION – NOT SENT"
    elif provider_configured and digits:
        endpoint = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
        req_body = json.dumps(
            {
                "messaging_product": "whatsapp",
                "to": digits,
                "type": "text",
                "text": {"preview_url": True, "body": msg_text},
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            endpoint,
            data=req_body,
            headers={
                "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                sent_via_api = 200 <= resp.status < 300
        except Exception as exc:
            api_error = str(exc)

    signer.status = "invited" if signer.status == "pending" else signer.status
    db.add(
        AgreementAuditLog(
            agreement_id=ag.id,
            actor_user_id=current_user.id,
            actor_label=current_user.full_name,
            event_type="agreement.whatsapp_invite",
            version=ag.version,
            details=f"role={payload.signer_role}, sent_via_api={sent_via_api}, provider_configured={provider_configured}",
        )
    )
    record_property_activity(
        db,
        owner_user_id=ag.owner_user_id,
        actor=current_user,
        case_id=ag.case_id,
        event_type="agreement.whatsapp_invite",
        title=f"Agreement signing link prepared via WhatsApp for {payload.signer_role} ({signer.signer_name})",
        details=f"{ag.agreement_number} v{ag.version}",
        entity_type="managed_rental_agreement",
        entity_id=ag.id,
    )
    db.commit()

    return {
        "agreement_number": ag.agreement_number,
        "signer_role": payload.signer_role,
        "signer_name": signer.signer_name,
        "signing_url": signing_url,
        "whatsapp_deep_link": wa_deep_link,
        "provider_configured": provider_configured,
        "sent_via_api": sent_via_api,
        "error": api_error,
        "message": (
            "WhatsApp invitation delivered via Meta Cloud API."
            if sent_via_api
            else "WhatsApp Business Cloud API credentials are not configured. Use the secure WhatsApp share link or configure WHATSAPP_ACCESS_TOKEN & WHATSAPP_PHONE_NUMBER_ID."
        ),
    }


# ==============================================================================
# 7. FINANCIAL TRANSPARENCY STATEMENT (INR + INDICATIVE FX) & PDF EXPORT
# ==============================================================================
def _build_financial_summary(db: Session, owner_user_id: int) -> dict:
    cases = db.scalars(select(ManagedPropertyCase).where(ManagedPropertyCase.owner_user_id == owner_user_id)).all()
    case_ids = [c.id for c in cases]
    payments = (
        db.scalars(select(RentalPaymentRecord).where(RentalPaymentRecord.case_id.in_(case_ids)).order_by(RentalPaymentRecord.due_date.desc())).all()
        if case_ids
        else []
    )
    tenants = (
        db.scalars(select(ManagedTenant).where(ManagedTenant.case_id.in_(case_ids))).all()
        if case_ids
        else []
    )
    maint = (
        db.scalars(select(PropertyServiceRequest).where(PropertyServiceRequest.owner_user_id == owner_user_id)).all()
    )

    expected_rent = sum(float(c.monthly_expected_rent_inr or 0) for c in cases)
    rent_received = sum(float(p.amount_inr or 0) for p in payments if p.status == "paid")
    pending_rent = sum(float(p.amount_inr or 0) for p in payments if p.status in {"pending", "overdue"})
    security_deposits = sum(float(t.security_deposit_inr or 0) for t in tenants if t.status == "active")
    maintenance_expenses = sum(
        float(m.final_invoice_inr if m.final_invoice_inr is not None else (m.estimated_cost_inr or 0))
        for m in maint
        if m.owner_expense_approved or m.status in {"completed", "awaiting_owner_review", "closed"}
    )
    management_fees = sum(float(c.management_fee_inr or 0) for c in cases)
    net_income = round(rent_received - maintenance_expenses - management_fees, 2)

    fx_estimates = {
        cur: {
            "net_rental_income": round(net_income / rate, 2),
            "rent_received": round(rent_received / rate, 2),
            "indicative_rate_inr": rate,
        }
        for cur, rate in INDICATIVE_INR_PER_UNIT.items()
    }

    return {
        "accounting_currency": "INR",
        "fx_disclaimer": "Official accounting records are maintained strictly in INR. Foreign currency figures are indicative display estimates only.",
        "summary_inr": {
            "total_properties": len(cases),
            "expected_monthly_rent_inr": round(expected_rent, 2),
            "rent_received_inr": round(rent_received, 2),
            "pending_overdue_rent_inr": round(pending_rent, 2),
            "security_deposit_held_inr": round(security_deposits, 2),
            "maintenance_expenses_inr": round(maintenance_expenses, 2),
            "management_fees_inr": round(management_fees, 2),
            "net_rental_income_inr": net_income,
        },
        "indicative_fx_estimates": fx_estimates,
        "payments": [
            {
                "id": p.id,
                "receipt_code": p.receipt_code,
                "billing_month": p.billing_month,
                "amount_inr": float(p.amount_inr),
                "status": p.status,
                "paid_at": p.paid_at,
                "payment_reference": p.payment_reference,
            }
            for p in payments[:24]
        ],
    }


@router.get("/property-management/owner/financial-statement")
def owner_financial_statement(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _build_financial_summary(db, current_user.id)


@router.get("/property-management/owner/financial-statement/pdf")
def owner_financial_statement_pdf(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fin = _build_financial_summary(db, current_user.id)
    s = fin["summary_inr"]
    lines = [
        f"Owner: {current_user.full_name}",
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        "Official Accounting Currency: INR (Indian Rupees)",
        "------------------------------------------------------------",
        f"Total Managed Properties:      {s['total_properties']}",
        f"Expected Monthly Rent (INR):   Rs. {s['expected_monthly_rent_inr']:,.2f}",
        f"Verified Rent Received (INR):  Rs. {s['rent_received_inr']:,.2f}",
        f"Pending / Overdue Rent (INR):  Rs. {s['pending_overdue_rent_inr']:,.2f}",
        f"Security Deposits Held (INR):  Rs. {s['security_deposit_held_inr']:,.2f}",
        f"Approved Maintenance (INR):    Rs. {s['maintenance_expenses_inr']:,.2f}",
        f"Management Fees (INR):         Rs. {s['management_fees_inr']:,.2f}",
        f"NET RENTAL INCOME (INR):       Rs. {s['net_rental_income_inr']:,.2f}",
        "------------------------------------------------------------",
        "Note: Foreign currency conversions are indicative estimates only.",
    ]
    pdf_bytes = build_simple_pdf(
        title="INDIAN HOMES PROPERTIES — NRI Financial Statement",
        subtitle=f"Owner: {current_user.full_name} | Official Currency: INR",
        sections=[("FINANCIAL SUMMARY (INR)", lines)],
        footer_note="Indian Homes Properties — Bengaluru NRI Property Management",
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="indian-homes-financial-statement.pdf"'},
    )


# ==============================================================================
# 8. NRI DEMO MODE & 5 REALISTIC TEST DATASETS (ISOLATED SANDBOX)
# ==============================================================================
class NriDemoSimulateRequest(BaseModel):
    case_code: str = Field(pattern="^IHP-TEST-NRI-00[1-5]$")
    action: str = Field(pattern="^(simulate_signature|simulate_payment|simulate_whatsapp|approve_demo_tenant|approve_demo_maintenance)$")


@router.post("/nri-demo/seed")
def seed_nri_demo_datasets(
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    res = seed_five_nri_test_datasets(db)
    log_audit(db, user_id=current_user.id, action="nri_demo.seed", entity_type="nri_demo", details=f"count={res['count']}")
    db.commit()
    return res


@router.delete("/nri-demo/clear")
def clear_nri_demo_datasets(
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    res = clear_five_nri_test_datasets(db)
    log_audit(db, user_id=current_user.id, action="nri_demo.clear", entity_type="nri_demo", details=str(res["deleted"]))
    db.commit()
    return res


@router.get("/nri-demo/overview")
def get_nri_demo_overview(
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    demo_codes = [d["case_code"] for d in NRI_TEST_DATASETS]
    cases = db.scalars(select(ManagedPropertyCase).where(ManagedPropertyCase.case_code.in_(demo_codes)).order_by(ManagedPropertyCase.case_code)).all()
    items = []
    for c in cases:
        tenants = db.scalars(select(ManagedTenant).where(ManagedTenant.case_id == c.id)).all()
        ags = db.scalars(select(ManagedRentalAgreement).where(ManagedRentalAgreement.case_id == c.id)).all()
        maints = db.scalars(select(PropertyServiceRequest).where(PropertyServiceRequest.case_id == c.id)).all()
        insps = db.scalars(select(PropertyInspection).where(PropertyInspection.case_id == c.id)).all()
        rents = db.scalars(select(RentalPaymentRecord).where(RentalPaymentRecord.case_id == c.id)).all()
        tl = db.scalars(select(PropertyActivityEvent).where(PropertyActivityEvent.case_id == c.id).order_by(PropertyActivityEvent.created_at.desc()).limit(10)).all()
        ag = ags[0] if ags else None
        owner_signer = next((s for s in (ag.signers if ag else []) if s.role == "owner"), None)
        items.append({
            "label": "TEST DATA",
            "case_id": c.id,
            "case_code": c.case_code,
            "owner_user_id": c.owner_user_id,
            "owner_name": c.owner.full_name if c.owner else "",
            "country": c.country_of_residence,
            "overseas_address": c.overseas_address,
            "property_title": c.property_title,
            "locality": c.locality,
            "address": c.address,
            "expected_rent_inr": float(c.monthly_expected_rent_inr or 0),
            "status": c.status,
            "tenant": {
                "id": tenants[0].id,
                "full_name": tenants[0].full_name,
                "security_deposit_inr": float(tenants[0].security_deposit_inr or 0),
                "owner_approval_status": tenants[0].owner_approval_status,
                "verification_status": tenants[0].verification_status,
            } if tenants else None,
            "agreement": {
                "id": ag.id,
                "agreement_number": ag.agreement_number,
                "status": ag.status,
                "owner_signing_path": f"/sign-agreement/{owner_signer.signing_token}" if owner_signer else None,
            } if ag else None,
            "maintenance": [{"id": m.id, "request_code": m.request_code, "title": m.title, "estimated_cost_inr": float(m.estimated_cost_inr or 0), "status": m.status, "owner_expense_approved": m.owner_expense_approved} for m in maints],
            "inspections": [{"id": i.id, "inspection_code": i.inspection_code, "scheduled_date": str(i.scheduled_date), "status": i.status} for i in insps],
            "rent_records": [{"id": r.id, "receipt_code": r.receipt_code, "amount_inr": float(r.amount_inr or 0), "status": r.status, "payment_reference": r.payment_reference} for r in rents],
            "timeline": [{"id": e.id, "title": e.title, "event_type": e.event_type, "created_at": e.created_at} for e in tl],
        })
    return {
        "mode": "NRI_DEMO_MODE",
        "seeded_count": len(items),
        "safety_banners": {
            "signature": "DEMO SIGNATURE – NOT LEGALLY VALID",
            "payment": "DEMO TRANSACTION – NOT A REAL PAYMENT",
            "notification": "DEMO NOTIFICATION – NOT SENT",
        },
        "datasets": items,
    }


@router.post("/nri-demo/simulate")
def simulate_nri_demo_action(
    payload: NriDemoSimulateRequest,
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    """Execute strictly isolated demo actions with mandatory non-legal / non-payment / non-sent watermarks."""
    case = db.scalar(select(ManagedPropertyCase).where(ManagedPropertyCase.case_code == payload.case_code))
    if not case:
        raise HTTPException(status_code=404, detail="Demo dataset not seeded yet. Seed the 5 NRI test datasets first.")

    if payload.action == "simulate_signature":
        banner = "DEMO SIGNATURE – NOT LEGALLY VALID"
        record_property_activity(db, owner_user_id=case.owner_user_id, actor=current_user, case_id=case.id, event_type="demo.signature_simulated", title=f"[TEST DATA] Simulated signature ({banner})")
    elif payload.action == "simulate_payment":
        banner = "DEMO TRANSACTION – NOT A REAL PAYMENT"
        record_property_activity(db, owner_user_id=case.owner_user_id, actor=current_user, case_id=case.id, event_type="demo.payment_simulated", title=f"[TEST DATA] Simulated rent payment ({banner})")
    elif payload.action == "simulate_whatsapp":
        banner = "DEMO NOTIFICATION – NOT SENT"
        record_property_activity(db, owner_user_id=case.owner_user_id, actor=current_user, case_id=case.id, event_type="demo.whatsapp_simulated", title=f"[TEST DATA] Simulated WhatsApp invite ({banner})")
    elif payload.action == "approve_demo_tenant":
        banner = "DEMO APPROVAL – TEST DATA ONLY"
        t = db.scalar(select(ManagedTenant).where(ManagedTenant.case_id == case.id))
        if t:
            t.owner_approval_status = "approved"
        record_property_activity(db, owner_user_id=case.owner_user_id, actor=current_user, case_id=case.id, event_type="demo.tenant_approved", title=f"[TEST DATA] Demo tenant approved ({banner})")
    else:
        banner = "DEMO TRANSACTION – NOT A REAL PAYMENT"
        m = db.scalar(select(PropertyServiceRequest).where(PropertyServiceRequest.case_id == case.id))
        if m:
            m.owner_expense_approved = True
            m.status = "approved"
        record_property_activity(db, owner_user_id=case.owner_user_id, actor=current_user, case_id=case.id, event_type="demo.maintenance_approved", title=f"[TEST DATA] Demo painting quotation approved ({banner})")

    db.commit()
    return {"simulated": True, "case_code": case.case_code, "action": payload.action, "watermark": banner}
