"""
INDIAN HOMES PROPERTIES — Zero-Brokerage Service Plans, Dedicated Tenant Portal,
NRI Owner Help Centre (Dynamic 12-Step Guidance), Support Tickets & Renewal/Exit API.
"""
from datetime import datetime, date, timezone
import json
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select, or_
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, require_roles, ADMIN_ROLES, STAFF_ROLES
from app.db.session import get_db
from app.models.users import User
from app.models.property_management import (
    ManagedPropertyCase,
    ManagedTenant,
    RentalPaymentRecord,
    PropertyServiceRequest,
    PropertyServiceDocument,
    ManagedRentalAgreement,
    ManagementServicePlan,
    ManagementServiceSubscription,
    TenantRentalApplication,
    NriSupportTicket,
)
from app.api.v1.nri_advanced import record_property_activity
from app.services.audit import log_audit, send_notification
from app.services.ttl_cache import cached_call, invalidate_prefix

router = APIRouter(tags=["NRI Plans, Tenant Portal & Help Centre"])


DEFAULT_PLANS = [
    {
        "slug": "basic-property-management",
        "name": "Basic Property Management",
        "tagline": "0% Brokerage • Essential Bengaluru rent tracking & agreement coordination",
        "monthly_fee_inr": 1499,
        "percentage_fee_pct": 0,
        "onboarding_fee_inr": 0,
        "inspection_fee_inr": 999,
        "maintenance_coord_fee_pct": 0,
        "gst_pct": 18,
        "inclusions": [
            "0% Property Brokerage — Free listing & zero hidden commission",
            "Verified tenant screening & direct owner approval",
            "Monthly INR rent tracking & digital receipts",
            "Remote rental agreement drafting & versioned owner review",
            "Live Property Activity Timeline & Private Document Vault",
        ],
        "exclusions": [
            "On-site inspections billed per visit (₹999)",
            "Third-party maintenance vendor material/labour costs (quoted & approved by owner)",
            "Government Karnataka e-Stamp duty & sub-registrar fees (at actuals)",
        ],
        "terms_summary": "0% brokerage. Fixed ₹1,499/month + 18% GST. Cancel anytime with 30 days notice. No unauthorized deductions.",
        "display_order": 1,
    },
    {
        "slug": "premium-property-management",
        "name": "Premium Property Management",
        "tagline": "0% Brokerage • Full tenant lifecycle, bi-annual inspections & maintenance coordination",
        "monthly_fee_inr": 2999,
        "percentage_fee_pct": 0,
        "onboarding_fee_inr": 1999,
        "inspection_fee_inr": 0,
        "maintenance_coord_fee_pct": 0,
        "gst_pct": 18,
        "inclusions": [
            "Everything in Basic Property Management (0% Brokerage)",
            "2 Scheduled Bengaluru Property Inspections/year with photo PDF reports included",
            "Owner-approved maintenance quotation & vendor supervision",
            "Dedicated Bengaluru Relationship Manager",
            "INR + Overseas FX (GBP/USD/AED/SGD) Financial Statements & PDFs",
        ],
        "exclusions": [
            "Actual vendor repair bills (strictly require owner approval above configured limit)",
            "Government e-Stamp duty & registration charges (at actuals)",
        ],
        "terms_summary": "0% brokerage. Fixed ₹2,999/month + ₹1,999 one-time onboarding + 18% GST. Fees locked upon owner acceptance.",
        "display_order": 2,
    },
    {
        "slug": "complete-nri-property-management",
        "name": "Complete NRI Property Management",
        "tagline": "0% Brokerage • White-glove overseas owner control for London, Dubai, USA, Singapore & Australia",
        "monthly_fee_inr": 4499,
        "percentage_fee_pct": 0,
        "onboarding_fee_inr": 2499,
        "inspection_fee_inr": 0,
        "maintenance_coord_fee_pct": 0,
        "gst_pct": 18,
        "inclusions": [
            "Everything in Premium Property Management (0% Brokerage)",
            "Quarterly Bengaluru Inspections (4/year) + Move-in & Move-out condition reports",
            "Priority WhatsApp, Email & International Phone support across time zones",
            "End-to-end Renewal, Rent Revision & Security Deposit settlement coordination",
            "Property Tax & Society Maintenance bill coordination (paid at actuals with receipts)",
        ],
        "exclusions": [
            "Actual repair vendor bills & statutory property taxes (reimbursed/approved with receipts)",
            "Court litigation or third-party legal representation outside standard rental agreements",
        ],
        "terms_summary": "0% brokerage. Fixed ₹4,499/month + ₹2,499 onboarding + 18% GST. Complete remote control with zero hidden charges.",
        "display_order": 3,
    },
]


def _ensure_default_plans(db: Session) -> list[ManagementServicePlan]:
    plans = db.scalars(select(ManagementServicePlan).order_by(ManagementServicePlan.display_order, ManagementServicePlan.id)).all()
    if not plans:
        for p in DEFAULT_PLANS:
            row = ManagementServicePlan(
                slug=p["slug"],
                name=p["name"],
                tagline=p["tagline"],
                monthly_fee_inr=p["monthly_fee_inr"],
                percentage_fee_pct=p["percentage_fee_pct"],
                onboarding_fee_inr=p["onboarding_fee_inr"],
                inspection_fee_inr=p["inspection_fee_inr"],
                maintenance_coord_fee_pct=p["maintenance_coord_fee_pct"],
                gst_pct=p["gst_pct"],
                inclusions_json=json.dumps(p["inclusions"]),
                exclusions_json=json.dumps(p["exclusions"]),
                terms_summary=p["terms_summary"],
                display_order=p["display_order"],
                is_active=True,
            )
            db.add(row)
        db.commit()
        plans = db.scalars(select(ManagementServicePlan).order_by(ManagementServicePlan.display_order, ManagementServicePlan.id)).all()
    return plans


def _serialize_plan(p: ManagementServicePlan) -> dict:
    try:
        inc = json.loads(p.inclusions_json or "[]")
    except Exception:
        inc = []
    try:
        exc = json.loads(p.exclusions_json or "[]")
    except Exception:
        exc = []
    monthly = float(p.monthly_fee_inr or 0)
    gst_pct = float(p.gst_pct or 18)
    return {
        "id": p.id,
        "slug": p.slug,
        "name": p.name,
        "tagline": p.tagline,
        "monthly_fee_inr": monthly,
        "monthly_total_with_gst_inr": round(monthly * (1 + gst_pct / 100.0), 2),
        "percentage_fee_pct": float(p.percentage_fee_pct or 0),
        "onboarding_fee_inr": float(p.onboarding_fee_inr or 0),
        "inspection_fee_inr": float(p.inspection_fee_inr or 0),
        "maintenance_coord_fee_pct": float(p.maintenance_coord_fee_pct or 0),
        "gst_pct": gst_pct,
        "inclusions": inc,
        "exclusions": exc,
        "terms_summary": p.terms_summary,
        "is_active": p.is_active,
        "display_order": p.display_order,
    }


# ==============================================================================
# 1. ZERO-BROKERAGE PRICING & MANAGEMENT SERVICE PLANS
# ==============================================================================
@router.get("/property-management/plans")
def list_management_plans(include_inactive: bool = False, db: Session = Depends(get_db)):
    def _fetch():
        plans = _ensure_default_plans(db)
        if not include_inactive:
            plans = [p for p in plans if p.is_active]
        return {
            "zero_brokerage_pledge": "0% Property Brokerage – Transparent Property Management. All service fees are disclosed upfront before activation.",
            "plans": [_serialize_plan(p) for p in plans],
        }
    return cached_call(f"public:pm_plans:{include_inactive}", 120.0, _fetch)


class PlanUpsertPayload(BaseModel):
    name: str = Field(min_length=3, max_length=140)
    tagline: Optional[str] = Field(default=None, max_length=255)
    monthly_fee_inr: float = Field(ge=0)
    percentage_fee_pct: float = Field(default=0, ge=0, le=50)
    onboarding_fee_inr: float = Field(default=0, ge=0)
    inspection_fee_inr: float = Field(default=0, ge=0)
    maintenance_coord_fee_pct: float = Field(default=0, ge=0, le=30)
    gst_pct: float = Field(default=18.0, ge=0, le=28)
    inclusions: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    terms_summary: Optional[str] = None
    is_active: bool = True


@router.put("/admin/property-management/plans/{plan_id}")
def admin_update_management_plan(
    plan_id: int,
    payload: PlanUpsertPayload,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    """Admin configures plan pricing without modifying code. Existing owner subscriptions keep their agreed fee snapshot."""
    plan = db.get(ManagementServicePlan, plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Management plan not found.")
    plan.name = payload.name.strip()
    plan.tagline = payload.tagline
    plan.monthly_fee_inr = payload.monthly_fee_inr
    plan.percentage_fee_pct = payload.percentage_fee_pct
    plan.onboarding_fee_inr = payload.onboarding_fee_inr
    plan.inspection_fee_inr = payload.inspection_fee_inr
    plan.maintenance_coord_fee_pct = payload.maintenance_coord_fee_pct
    plan.gst_pct = payload.gst_pct
    plan.inclusions_json = json.dumps(payload.inclusions)
    plan.exclusions_json = json.dumps(payload.exclusions)
    plan.terms_summary = payload.terms_summary
    plan.is_active = payload.is_active
    log_audit(db, user_id=current_user.id, action="admin.plan.update", entity_type="management_service_plan", entity_id=plan.id, details=f"monthly_inr={plan.monthly_fee_inr}")
    db.commit()
    db.refresh(plan)
    invalidate_prefix("public:pm_plans:")
    return _serialize_plan(plan)


class OwnerSubscribePlanPayload(BaseModel):
    case_id: int
    plan_id: int
    terms_accepted: bool


@router.post("/property-management/owner/plans/subscribe", status_code=status.HTTP_201_CREATED)
def owner_subscribe_management_plan(
    payload: OwnerSubscribePlanPayload,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not payload.terms_accepted:
        raise HTTPException(status_code=400, detail="You must explicitly review and accept the disclosed management fees and terms.")
    case = db.get(ManagedPropertyCase, payload.case_id)
    if not case or case.owner_user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can only request management for your own registered property.")
    plan = db.get(ManagementServicePlan, payload.plan_id)
    if not plan or not plan.is_active:
        raise HTTPException(status_code=404, detail="Selected management plan is unavailable.")

    sub = ManagementServiceSubscription(
        subscription_code=f"IHP-PLAN-{uuid.uuid4().hex[:6].upper()}",
        case_id=case.id,
        owner_user_id=current_user.id,
        plan_id=plan.id,
        agreed_monthly_fee_inr=plan.monthly_fee_inr,
        agreed_percentage_fee_pct=plan.percentage_fee_pct,
        agreed_onboarding_fee_inr=plan.onboarding_fee_inr,
        agreed_gst_pct=plan.gst_pct,
        terms_accepted=True,
        terms_accepted_at=datetime.now(timezone.utc),
        status="requested",
    )
    case.management_fee_inr = plan.monthly_fee_inr
    db.add(sub)
    db.flush()
    record_property_activity(
        db,
        owner_user_id=current_user.id,
        actor=current_user,
        case_id=case.id,
        event_type="management.plan_requested",
        title=f"Owner selected {plan.name} (₹{float(plan.monthly_fee_inr):,.0f}/mo + {float(plan.gst_pct):.0f}% GST)",
        details=f"Subscription {sub.subscription_code} — terms accepted remotely.",
        entity_type="management_service_subscription",
        entity_id=sub.id,
    )
    log_audit(db, user_id=current_user.id, action="owner.plan.subscribe", entity_type="management_service_subscription", entity_id=sub.id)
    db.commit()
    db.refresh(sub)
    return {
        "id": sub.id,
        "subscription_code": sub.subscription_code,
        "plan_name": plan.name,
        "agreed_monthly_fee_inr": float(sub.agreed_monthly_fee_inr),
        "agreed_gst_pct": float(sub.agreed_gst_pct),
        "terms_accepted_at": sub.terms_accepted_at,
        "status": sub.status,
    }


@router.get("/property-management/owner/subscriptions")
def list_owner_subscriptions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(ManagementServiceSubscription)
        .where(ManagementServiceSubscription.owner_user_id == current_user.id)
        .order_by(ManagementServiceSubscription.created_at.desc())
    ).all()
    return [
        {
            "id": r.id,
            "subscription_code": r.subscription_code,
            "case_id": r.case_id,
            "plan_name": r.plan.name if r.plan else "",
            "agreed_monthly_fee_inr": float(r.agreed_monthly_fee_inr),
            "agreed_onboarding_fee_inr": float(r.agreed_onboarding_fee_inr),
            "agreed_gst_pct": float(r.agreed_gst_pct),
            "status": r.status,
            "terms_accepted_at": r.terms_accepted_at,
        }
        for r in rows
    ]


# ==============================================================================
# 2. STEP-BY-STEP NRI OWNER HELP CENTRE & DYNAMIC "NEXT STEP" GUIDANCE
# ==============================================================================
@router.get("/property-management/owner/guidance")
def get_owner_dynamic_guidance(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Evaluates live DB records to produce the 12-step NRI progress tracker and dynamic Next Step card."""
    cases = db.scalars(select(ManagedPropertyCase).where(ManagedPropertyCase.owner_user_id == current_user.id)).all()
    case_ids = [c.id for c in cases]
    docs = db.scalars(select(PropertyServiceDocument).where(PropertyServiceDocument.owner_user_id == current_user.id)).all()
    subs = db.scalars(select(ManagementServiceSubscription).where(ManagementServiceSubscription.owner_user_id == current_user.id)).all()
    tenants = db.scalars(select(ManagedTenant).where(ManagedTenant.case_id.in_(case_ids))).all() if case_ids else []
    apps = db.scalars(select(TenantRentalApplication).where(TenantRentalApplication.case_id.in_(case_ids))).all() if case_ids else []
    ags = db.scalars(select(ManagedRentalAgreement).where(ManagedRentalAgreement.owner_user_id == current_user.id)).all()
    rents = db.scalars(select(RentalPaymentRecord).where(RentalPaymentRecord.case_id.in_(case_ids))).all() if case_ids else []
    maints = db.scalars(select(PropertyServiceRequest).where(PropertyServiceRequest.owner_user_id == current_user.id)).all()

    has_profile = bool(current_user.full_name and (current_user.phone or current_user.email))
    has_property = len(cases) > 0
    has_docs = len(docs) > 0
    is_verified = any(c.ownership_verified for c in cases)
    has_plan = len(subs) > 0
    has_tenant_app = len(tenants) > 0 or len(apps) > 0
    tenant_approved = any(t.owner_approval_status == "approved" for t in tenants) or any(a.owner_decision == "approved" for a in apps)
    has_agreement = len(ags) > 0
    ag_signed = any(a.status in ("completed", "ready_for_finalisation", "awaiting_tenant_signature") for a in ags)
    has_rent = len(rents) > 0
    maint_handled = len(maints) == 0 or all(m.owner_expense_approved or m.status in ("closed", "completed") for m in maints)

    steps = [
        {"step": 1, "title": "Complete Your NRI Profile", "done": has_profile, "tab": "properties"},
        {"step": 2, "title": "Add Your Bengaluru Property", "done": has_property, "tab": "properties"},
        {"step": 3, "title": "Upload Ownership Documents (Private Vault)", "done": has_docs, "tab": "properties"},
        {"step": 4, "title": "Admin Property Ownership Verification", "done": is_verified, "tab": "properties"},
        {"step": 5, "title": "Select Transparent Zero-Brokerage Management Plan", "done": has_plan, "tab": "plans"},
        {"step": 6, "title": "Review Prospective Tenant Applications", "done": has_tenant_app, "tab": "tenants"},
        {"step": 7, "title": "Approve Your Preferred Tenant", "done": tenant_approved, "tab": "tenants"},
        {"step": 8, "title": "Review Rental Agreement Draft", "done": has_agreement, "tab": "agreements"},
        {"step": 9, "title": "Approve & Sign Agreement Remotely", "done": ag_signed, "tab": "agreements"},
        {"step": 10, "title": "Track Monthly INR & Overseas Rent", "done": has_rent, "tab": "rent"},
        {"step": 11, "title": "Approve Maintenance Quotations", "done": maint_handled and has_property, "tab": "maintenance"},
        {"step": 12, "title": "Download Financial & Inspection Reports", "done": has_rent or ag_signed, "tab": "rent"},
    ]

    # Determine actionable Next Step card
    if not has_property:
        next_step = {"title": "Enroll Your Bengaluru Property", "message": "Add your Bengaluru property details under My Properties so our local team can start onboarding.", "action_label": "Add Property Now", "tab": "properties", "owner_action_required": True}
    elif not has_docs:
        next_step = {"title": "Upload Ownership Proof to Private Vault", "message": "Upload your Sale Deed or Khata/Tax receipt securely so Indian Homes can verify ownership.", "action_label": "Upload Document", "tab": "properties", "owner_action_required": True}
    elif not is_verified:
        next_step = {"title": "Property Verification in Progress", "message": "Our Bengaluru admin team is reviewing your ownership documents. You can preview management plans meanwhile.", "action_label": "Compare Plans", "tab": "plans", "owner_action_required": False}
    elif not has_plan:
        next_step = {"title": "Your Property Is Verified — Select a Management Plan", "message": "Compare our 0% brokerage management plans, review disclosed fees, and activate management.", "action_label": "Select Plan", "tab": "plans", "owner_action_required": True}
    elif any(a.status in ("awaiting_owner_approval", "awaiting_owner_signature") for a in ags):
        next_step = {"title": "Rental Agreement Awaiting Your Action", "message": "Review your rental agreement PDF and approve or complete remote signing.", "action_label": "Review Agreement", "tab": "agreements", "owner_action_required": True}
    elif any(t.owner_approval_status == "pending" for t in tenants):
        next_step = {"title": "Tenant Profile Ready for Your Approval", "message": "Our Bengaluru team has verified a tenant candidate. Review and approve or reject remotely.", "action_label": "Review Tenant", "tab": "tenants", "owner_action_required": True}
    elif any(m.status in ("awaiting_owner_approval", "awaiting_owner_review") for m in maints):
        next_step = {"title": "Maintenance Quotation / Completion Needs Review", "message": "Approve a maintenance quotation or verify completed service work remotely.", "action_label": "Review Maintenance", "tab": "maintenance", "owner_action_required": True}
    else:
        next_step = {"title": "All Caught Up — Everything Is On Track", "message": "Your Bengaluru property is actively managed. Monitor rent statements, inspections, and your live timeline anytime.", "action_label": "View Financials", "tab": "rent", "owner_action_required": False}

    done_count = sum(1 for st in steps if st["done"])
    return {
        "completion_pct": round((done_count / len(steps)) * 100),
        "completed_steps": done_count,
        "total_steps": len(steps),
        "next_step": next_step,
        "steps": steps,
        "faqs": [
            {"q": "Is there any brokerage charged to NRI owners or tenants?", "a": "No. Indian Homes Properties operates on a 0% property brokerage model. Only explicitly disclosed and owner-accepted management plan fees apply."},
            {"q": "Can the admin sign rental agreements or approve expenses without me?", "a": "Never. Rental agreements require your explicit approval and signature, and maintenance expenses above your configured threshold are held until you approve."},
            {"q": "How do I monitor my Bengaluru property from London, Dubai, USA, Singapore, or Australia?", "a": "Every inspection, tenant check, agreement update, rent receipt, and repair is logged live in your immutable Activity Timeline and INR + overseas currency financial statement."},
        ],
    }


# ==============================================================================
# 3. DEDICATED TENANT PORTAL (STRICT TENANT ISOLATION)
# ==============================================================================
@router.get("/tenant-portal/overview")
def get_tenant_portal_overview(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Strict tenant RBAC: returns ONLY this tenant's own applications, agreements, rent records, maintenance & tickets."""
    apps = db.scalars(
        select(TenantRentalApplication)
        .where(TenantRentalApplication.tenant_user_id == current_user.id)
        .order_by(TenantRentalApplication.created_at.desc())
    ).all()

    phone = current_user.phone or ""
    email = (current_user.email or "").lower()
    tenant_records = db.scalars(
        select(ManagedTenant).where(
            or_(
                ManagedTenant.phone == phone if phone else False,
                ManagedTenant.email == email if email else False,
            )
        )
    ).all()
    case_ids = [t.case_id for t in tenant_records]

    ags = db.scalars(
        select(ManagedRentalAgreement).where(
            or_(
                ManagedRentalAgreement.tenant_user_id == current_user.id,
                ManagedRentalAgreement.tenant_phone == phone if phone else False,
                ManagedRentalAgreement.tenant_email == email if email else False,
            )
        ).order_by(ManagedRentalAgreement.created_at.desc())
    ).all()

    rents = db.scalars(
        select(RentalPaymentRecord)
        .where(RentalPaymentRecord.case_id.in_(case_ids))
        .order_by(RentalPaymentRecord.due_date.desc())
    ).all() if case_ids else []

    maints = db.scalars(
        select(PropertyServiceRequest)
        .where(PropertyServiceRequest.case_id.in_(case_ids))
        .order_by(PropertyServiceRequest.created_at.desc())
    ).all() if case_ids else []

    tickets = db.scalars(
        select(NriSupportTicket)
        .where(NriSupportTicket.user_id == current_user.id)
        .order_by(NriSupportTicket.created_at.desc())
    ).all()

    available_cases = db.scalars(
        select(ManagedPropertyCase)
        .where(ManagedPropertyCase.ownership_verified.is_(True), ManagedPropertyCase.status == "available")
        .order_by(ManagedPropertyCase.created_at.desc())
        .limit(20)
    ).all()

    return {
        "available_properties": [
            {
                "case_id": c.id,
                "case_code": c.case_code,
                "property_title": c.property_title,
                "property_type": c.property_type,
                "locality": c.locality,
                "monthly_expected_rent_inr": float(c.monthly_expected_rent_inr or 0),
            }
            for c in available_cases
        ],
        "applications": [
            {
                "id": a.id,
                "application_code": a.application_code,
                "case_id": a.case_id,
                "employer_name": a.employer_name,
                "move_in_date": str(a.move_in_date) if a.move_in_date else None,
                "kyc_status": a.kyc_status,
                "owner_decision": a.owner_decision,
                "status": a.status,
                "created_at": a.created_at,
            }
            for a in apps
        ],
        "agreements": [
            {
                "id": ag.id,
                "agreement_number": ag.agreement_number,
                "property_address": ag.property_address,
                "monthly_rent_inr": float(ag.monthly_rent_inr or 0),
                "security_deposit_inr": float(ag.security_deposit_inr or 0),
                "start_date": str(ag.start_date),
                "end_date": str(ag.end_date),
                "status": ag.status,
                "tenant_signing_path": next((f"/sign-agreement/{s.signing_token}" for s in ag.signers if s.role == "tenant" and not s.token_revoked), None),
            }
            for ag in ags
        ],
        "rent_records": [
            {
                "id": r.id,
                "receipt_code": r.receipt_code,
                "billing_month": r.billing_month,
                "due_date": str(r.due_date),
                "amount_inr": float(r.amount_inr or 0),
                "paid_amount_inr": float(r.paid_amount_inr or 0),
                "payment_reference": r.payment_reference,
                "status": r.status,
            }
            for r in rents
        ],
        "maintenance": [
            {
                "id": m.id,
                "request_code": m.request_code,
                "category": m.category,
                "title": m.title,
                "status": m.status,
                "created_at": m.created_at,
            }
            for m in maints
        ],
        "tickets": [
            {
                "id": t.id,
                "ticket_code": t.ticket_code,
                "category": t.category,
                "subject": t.subject,
                "status": t.status,
                "admin_response": t.admin_response,
                "created_at": t.created_at,
            }
            for t in tickets
        ],
    }


class TenantApplicationCreate(BaseModel):
    case_id: int
    employer_name: Optional[str] = Field(default=None, max_length=200)
    monthly_income_inr: Optional[float] = Field(default=None, ge=0)
    move_in_date: Optional[date] = None
    occupants_count: int = Field(default=1, ge=1, le=12)
    notes: Optional[str] = None


@router.post("/tenant-portal/applications", status_code=status.HTTP_201_CREATED)
def tenant_submit_application(
    payload: TenantApplicationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    case = db.get(ManagedPropertyCase, payload.case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Managed property not found.")
    app_row = TenantRentalApplication(
        application_code=f"IHP-APP-{uuid.uuid4().hex[:6].upper()}",
        case_id=case.id,
        tenant_user_id=current_user.id,
        full_name=current_user.full_name,
        phone=current_user.phone or "",
        email=current_user.email,
        employer_name=payload.employer_name,
        monthly_income_inr=payload.monthly_income_inr,
        move_in_date=payload.move_in_date,
        occupants_count=payload.occupants_count,
        notes=payload.notes,
        status="submitted",
    )
    db.add(app_row)
    db.flush()
    record_property_activity(
        db,
        owner_user_id=case.owner_user_id,
        actor=current_user,
        case_id=case.id,
        event_type="tenant.application_submitted",
        title=f"New tenant rental application {app_row.application_code} from {current_user.full_name}",
        entity_type="tenant_rental_application",
        entity_id=app_row.id,
    )
    send_notification(
        db,
        user_id=case.owner_user_id,
        event_type="tenant_application",
        title=f"New Tenant Application ({app_row.application_code})",
        message=f"{current_user.full_name} applied to rent {case.property_title}.",
        action_url="/my-property-services",
    )
    db.commit()
    db.refresh(app_row)
    return {"id": app_row.id, "application_code": app_row.application_code, "status": app_row.status}


class TenantRentRefPayload(BaseModel):
    payment_reference: str = Field(min_length=4, max_length=120)


@router.post("/tenant-portal/rent/{rent_id}/submit-reference")
def tenant_submit_rent_reference(
    rent_id: int,
    payload: TenantRentRefPayload,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Tenant submits payment UTR/reference. NEVER auto-marks payment as paid until admin verifies."""
    rec = db.get(RentalPaymentRecord, rent_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Rent record not found.")
    phone = current_user.phone or ""
    email = (current_user.email or "").lower()
    matched = db.scalar(
        select(ManagedTenant).where(
            ManagedTenant.case_id == rec.case_id,
            or_(ManagedTenant.phone == phone if phone else False, ManagedTenant.email == email if email else False),
        )
    )
    if not matched:
        raise HTTPException(status_code=403, detail="You can only submit payment references for your own lease.")

    rec.payment_reference = payload.payment_reference.strip()
    if rec.status != "paid":
        rec.status = "pending"  # Requires explicit admin reconciliation before marking 'paid'
    db.commit()
    return {
        "id": rec.id,
        "receipt_code": rec.receipt_code,
        "payment_reference": rec.payment_reference,
        "status": rec.status,
        "message": "Payment reference submitted for admin reconciliation. Receipt will be marked PAID once verified.",
    }


# ==============================================================================
# 4. SUPPORT TICKETS, COMPLAINTS & AGREEMENT RENEWAL / EXIT REQUESTS
# ==============================================================================
class SupportTicketCreate(BaseModel):
    case_id: Optional[int] = None
    category: str = Field(
        default="general_support",
        pattern="^(general_support|complaint|dispute|renewal_request|move_out_notice|termination_request|sale_request)$",
    )
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=2000)
    priority: str = Field(default="medium", pattern="^(low|medium|high|urgent)$")


class AdminTicketUpdate(BaseModel):
    status: str = Field(pattern="^(open|in_progress|resolved|closed)$")
    admin_response: Optional[str] = None


@router.get("/property-management/support-tickets")
def list_my_support_tickets(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(NriSupportTicket)
        .where(NriSupportTicket.user_id == current_user.id)
        .order_by(NriSupportTicket.created_at.desc())
    ).all()
    return [
        {
            "id": t.id,
            "ticket_code": t.ticket_code,
            "case_id": t.case_id,
            "category": t.category,
            "subject": t.subject,
            "description": t.description,
            "priority": t.priority,
            "status": t.status,
            "admin_response": t.admin_response,
            "created_at": t.created_at,
        }
        for t in rows
    ]


@router.post("/property-management/support-tickets", status_code=status.HTTP_201_CREATED)
def create_support_ticket(
    payload: SupportTicketCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    t = NriSupportTicket(
        ticket_code=f"IHP-TKT-{uuid.uuid4().hex[:6].upper()}",
        user_id=current_user.id,
        case_id=payload.case_id,
        category=payload.category,
        subject=payload.subject.strip(),
        description=payload.description.strip(),
        priority=payload.priority,
        status="open",
    )
    db.add(t)
    db.flush()
    if payload.case_id:
        case = db.get(ManagedPropertyCase, payload.case_id)
        if case:
            record_property_activity(
                db,
                owner_user_id=case.owner_user_id,
                actor=current_user,
                case_id=case.id,
                event_type=f"ticket.{payload.category}",
                title=f"Support ticket {t.ticket_code} ({payload.category.replace('_', ' ')}): {t.subject}",
                entity_type="nri_support_ticket",
                entity_id=t.id,
            )
    db.commit()
    db.refresh(t)
    return {"id": t.id, "ticket_code": t.ticket_code, "status": t.status}


@router.get("/admin/property-management/support-tickets")
def admin_list_support_tickets(
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(NriSupportTicket).order_by(NriSupportTicket.created_at.desc()).limit(100)).all()
    return [
        {
            "id": t.id,
            "ticket_code": t.ticket_code,
            "user_name": t.user.full_name if t.user else "",
            "user_phone": t.user.phone if t.user else "",
            "case_id": t.case_id,
            "category": t.category,
            "subject": t.subject,
            "description": t.description,
            "priority": t.priority,
            "status": t.status,
            "admin_response": t.admin_response,
            "created_at": t.created_at,
        }
        for t in rows
    ]


@router.patch("/admin/property-management/support-tickets/{ticket_id}")
def admin_update_support_ticket(
    ticket_id: int,
    payload: AdminTicketUpdate,
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    t = db.get(NriSupportTicket, ticket_id)
    if not t:
        raise HTTPException(status_code=404, detail="Support ticket not found.")
    t.status = payload.status
    if payload.admin_response is not None:
        t.admin_response = payload.admin_response
    send_notification(
        db,
        user_id=t.user_id,
        event_type="support_ticket",
        title=f"Ticket {t.ticket_code} Updated ({t.status})",
        message=payload.admin_response or f"Your support ticket '{t.subject}' is now {t.status}.",
        action_url="/my-property-services",
    )
    log_audit(db, user_id=current_user.id, action="admin.ticket.update", entity_type="nri_support_ticket", entity_id=t.id, details=f"status={t.status}")
    db.commit()
    return {"id": t.id, "ticket_code": t.ticket_code, "status": t.status, "admin_response": t.admin_response}
