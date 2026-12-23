"""
Repeatable, Isolated Seeder for the 5 Requested NRI Property Management Test Datasets.

Datasets (Section 11):
1. TEST DATA 1 – Rahul Kumar (London, UK) – 2BHK Whitefield – ₹25,000/mo – Tenant Amit Sharma – Agreement awaiting owner signature
2. TEST DATA 2 – Priya Sharma (Dubai, UAE) – 3BHK Sarjapur Road – ₹35,000/mo – Tenant Karan Mehta – Rented, active, agreement completed
3. TEST DATA 3 – Arjun Rao (United States) – 1BHK Electronic City – ₹18,000/mo – Tenant Sneha Reddy – Painting maintenance quotation awaiting owner approval
4. TEST DATA 4 – Neha Patil (Singapore) – 2BHK Marathahalli – ₹28,000/mo – Tenant Vikram Desai – Tenant application pending owner approval
5. TEST DATA 5 – Sanjay Kulkarni (Australia) – 3BHK Yelahanka – ₹32,000/mo – Tenant Rohit Nair – Property inspection pending

Safety Guarantees:
- Every record uses unique `IHP-TEST-NRI-` / `IHP-RA-DEMO-` / `@nri-demo.indianhomes.local` identifiers.
- Never sends real WhatsApp, SMS, email, or payment requests.
- Running seed multiple times never duplicates records.
- Safe clear deletes ONLY these 5 test datasets.
"""
from datetime import datetime, date, timedelta, timezone
import hashlib
import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.users import User, Role
from app.models.property_management import (
    ManagedPropertyCase,
    ManagedTenant,
    RentalPaymentRecord,
    PropertyInspection,
    PropertyServiceRequest,
    ManagedRentalAgreement,
    AgreementSigner,
    AgreementAuditLog,
    PropertyActivityEvent,
)
from app.services.audit import send_notification


NRI_TEST_DATASETS = [
    {
        "key": "TEST_DATA_1_LONDON",
        "case_code": "IHP-TEST-NRI-001",
        "owner_name": "Rahul Kumar",
        "owner_email": "rahul.london@nri-demo.indianhomes.local",
        "owner_phone": "+447700901001",
        "country": "United Kingdom",
        "overseas_address": "22 Bishopsgate, London EC2N 4BQ, UK",
        "property_title": "[TEST DATA] 2BHK Apartment — Whitefield",
        "property_type": "apartment",
        "locality": "Whitefield",
        "address": "Tower A, Flat 604, Prestige Shantiniketan, Whitefield, Bengaluru 560066",
        "pincode": "560066",
        "rent": 25000,
        "deposit": 100000,
        "case_status": "rented",
        "tenant_name": "Amit Sharma",
        "tenant_phone": "+919000091001",
        "tenant_email": "amit.sharma@nri-demo.indianhomes.local",
        "tenant_owner_approval": "approved",
        "scenario": "Agreement awaiting owner signature",
        "agreement_number": "IHP-RA-DEMO-0001",
        "agreement_status": "awaiting_owner_signature",
    },
    {
        "key": "TEST_DATA_2_DUBAI",
        "case_code": "IHP-TEST-NRI-002",
        "owner_name": "Priya Sharma",
        "owner_email": "priya.dubai@nri-demo.indianhomes.local",
        "owner_phone": "+971500001002",
        "country": "United Arab Emirates",
        "overseas_address": "Marina Gate Tower 2, Dubai Marina, UAE",
        "property_title": "[TEST DATA] 3BHK Apartment — Sarjapur Road",
        "property_type": "apartment",
        "locality": "Sarjapur Road",
        "address": "Block C, Flat 1102, Sobha Royal Pavilion, Sarjapur Road, Bengaluru 560035",
        "pincode": "560035",
        "rent": 35000,
        "deposit": 150000,
        "case_status": "rented",
        "tenant_name": "Karan Mehta",
        "tenant_phone": "+919000091002",
        "tenant_email": "karan.mehta@nri-demo.indianhomes.local",
        "tenant_owner_approval": "approved",
        "scenario": "Property rented, tenant active, agreement completed",
        "agreement_number": "IHP-RA-DEMO-0002",
        "agreement_status": "completed",
    },
    {
        "key": "TEST_DATA_3_USA",
        "case_code": "IHP-TEST-NRI-003",
        "owner_name": "Arjun Rao",
        "owner_email": "arjun.usa@nri-demo.indianhomes.local",
        "owner_phone": "+14155551003",
        "country": "United States",
        "overseas_address": "1450 Market St, San Francisco, CA 94102, USA",
        "property_title": "[TEST DATA] 1BHK Apartment — Electronic City",
        "property_type": "apartment",
        "locality": "Electronic City",
        "address": "Phase 1, Flat 305, Ajmera Infinity, Electronic City, Bengaluru 560100",
        "pincode": "560100",
        "rent": 18000,
        "deposit": 75000,
        "case_status": "under_maintenance",
        "tenant_name": "Sneha Reddy",
        "tenant_phone": "+919000091003",
        "tenant_email": "sneha.reddy@nri-demo.indianhomes.local",
        "tenant_owner_approval": "approved",
        "scenario": "Property maintenance requested (painting quotation awaiting approval)",
        "agreement_number": None,
        "agreement_status": None,
    },
    {
        "key": "TEST_DATA_4_SINGAPORE",
        "case_code": "IHP-TEST-NRI-004",
        "owner_name": "Neha Patil",
        "owner_email": "neha.singapore@nri-demo.indianhomes.local",
        "owner_phone": "+6580001004",
        "country": "Singapore",
        "overseas_address": "10 Marina Blvd, Marina Bay, Singapore 018983",
        "property_title": "[TEST DATA] 2BHK Apartment — Marathahalli",
        "property_type": "apartment",
        "locality": "Marathahalli",
        "address": "Wing B, Flat 808, Purva Riviera, Marathahalli, Bengaluru 560037",
        "pincode": "560037",
        "rent": 28000,
        "deposit": 100000,
        "case_status": "available",
        "tenant_name": "Vikram Desai",
        "tenant_phone": "+919000091004",
        "tenant_email": "vikram.desai@nri-demo.indianhomes.local",
        "tenant_owner_approval": "pending",
        "scenario": "Tenant application pending owner approval",
        "agreement_number": None,
        "agreement_status": None,
    },
    {
        "key": "TEST_DATA_5_AUSTRALIA",
        "case_code": "IHP-TEST-NRI-005",
        "owner_name": "Sanjay Kulkarni",
        "owner_email": "sanjay.australia@nri-demo.indianhomes.local",
        "owner_phone": "+61400001005",
        "country": "Australia",
        "overseas_address": "200 George St, Sydney NSW 2000, Australia",
        "property_title": "[TEST DATA] 3BHK Apartment — Yelahanka",
        "property_type": "apartment",
        "locality": "Yelahanka",
        "address": "Tower D, Flat 1401, Godrej Avenues, Yelahanka, Bengaluru 560064",
        "pincode": "560064",
        "rent": 32000,
        "deposit": 125000,
        "case_status": "rented",
        "tenant_name": "Rohit Nair",
        "tenant_phone": "+919000091005",
        "tenant_email": "rohit.nair@nri-demo.indianhomes.local",
        "tenant_owner_approval": "approved",
        "scenario": "Property inspection pending",
        "agreement_number": None,
        "agreement_status": None,
    },
]


def seed_five_nri_test_datasets(db: Session) -> dict:
    """Idempotently seed all 5 realistic NRI test datasets with connected records."""
    now = datetime.now(timezone.utc)
    today = date.today()

    owner_role = db.scalar(select(Role).where(Role.name == "owner"))
    if not owner_role:
        owner_role = Role(name="owner", description="Property Owner")
        db.add(owner_role)
        db.flush()

    results = []
    for ds in NRI_TEST_DATASETS:
        # 1. Owner User
        owner = db.scalar(select(User).where(User.email == ds["owner_email"]))
        if not owner:
            owner = User(
                full_name=ds["owner_name"],
                email=ds["owner_email"],
                phone=ds["owner_phone"],
                password_hash="demo_nri_owner_no_prod_login",
                role_id=owner_role.id,
                is_active=True,
                is_verified=True,
            )
            db.add(owner)
            db.flush()

        # 2. Managed Property Case
        case = db.scalar(select(ManagedPropertyCase).where(ManagedPropertyCase.case_code == ds["case_code"]))
        if not case:
            case = ManagedPropertyCase(
                case_code=ds["case_code"],
                owner_user_id=owner.id,
                property_title=ds["property_title"],
                property_type=ds["property_type"],
                locality=ds["locality"],
                address=ds["address"],
                pincode=ds["pincode"],
                country_of_residence=ds["country"],
                overseas_address=ds["overseas_address"],
                overseas_phone=ds["owner_phone"],
                preferred_comm_channel="whatsapp",
                monthly_expected_rent_inr=ds["rent"],
                auto_approve_budget_inr=2500,
                approval_threshold_inr=5000,
                emergency_maintenance_allowed=True,
                ownership_verified=True,
                status=ds["case_status"],
            )
            db.add(case)
            db.flush()
            db.add(
                PropertyActivityEvent(
                    case_id=case.id,
                    owner_user_id=owner.id,
                    actor_name="Indian Homes NRI Demo Seeder",
                    actor_role="system",
                    event_type="property.registered",
                    title=f"[TEST DATA] {ds['property_title']} enrolled ({ds['country']})",
                    details=ds["scenario"],
                    entity_type="managed_property_case",
                    entity_id=case.id,
                )
            )

        # 3. Tenant Profile
        tenant = db.scalar(
            select(ManagedTenant).where(
                ManagedTenant.case_id == case.id,
                ManagedTenant.phone == ds["tenant_phone"],
            )
        )
        if not tenant:
            tenant = ManagedTenant(
                case_id=case.id,
                full_name=ds["tenant_name"],
                phone=ds["tenant_phone"],
                email=ds["tenant_email"],
                lease_start_date=today,
                lease_end_date=today + timedelta(days=330),
                monthly_rent_inr=ds["rent"],
                security_deposit_inr=ds["deposit"],
                verification_status="verified",
                owner_approval_status=ds["tenant_owner_approval"],
                owner_approval_notes="[TEST DATA] Demo tenant profile",
                status="active",
            )
            db.add(tenant)
            db.flush()
            db.add(
                PropertyActivityEvent(
                    case_id=case.id,
                    owner_user_id=owner.id,
                    actor_name="Bengaluru Operations",
                    actor_role="admin",
                    event_type="tenant.application_added",
                    title=f"[TEST DATA] Tenant {ds['tenant_name']} verified (Owner approval: {ds['tenant_owner_approval']})",
                    entity_type="managed_tenant",
                    entity_id=tenant.id,
                )
            )

        # 4. Rental Agreement (Datasets 1 & 2)
        ag_id = None
        owner_signing_path = None
        if ds["agreement_number"]:
            ag = db.scalar(select(ManagedRentalAgreement).where(ManagedRentalAgreement.agreement_number == ds["agreement_number"]))
            if not ag:
                doc_hash = hashlib.sha256(f"{ds['agreement_number']}|{ds['address']}|{ds['rent']}".encode()).hexdigest()
                is_done = ds["agreement_status"] == "completed"
                ag = ManagedRentalAgreement(
                    agreement_number=ds["agreement_number"],
                    case_id=case.id,
                    owner_user_id=owner.id,
                    owner_name=ds["owner_name"],
                    owner_email=ds["owner_email"],
                    owner_phone=ds["owner_phone"],
                    tenant_name=ds["tenant_name"],
                    tenant_email=ds["tenant_email"],
                    tenant_phone=ds["tenant_phone"],
                    property_address=ds["address"],
                    agreement_type="residential_11_months",
                    monthly_rent_inr=ds["rent"],
                    security_deposit_inr=ds["deposit"],
                    start_date=today,
                    end_date=today + timedelta(days=330),
                    lock_in_months=6,
                    notice_period_days=30,
                    version=1,
                    document_hash=doc_hash,
                    signing_method="handwritten_electronic",
                    owner_approved_at=now - timedelta(days=1),
                    owner_approval_version=1,
                    estamp_status="completed" if is_done else "not_started",
                    estamp_reference="TEST-ESTAMP-KA-DEMO02" if is_done else None,
                    stamp_duty_inr=500 if is_done else 0,
                    registration_required=False,
                    registration_status="not_required",
                    status=ds["agreement_status"],
                    finalized_at=now - timedelta(hours=12) if is_done else None,
                )
                db.add(ag)
                db.flush()
                exp = now + timedelta(days=14)
                s_owner = AgreementSigner(
                    agreement_id=ag.id,
                    agreement_version=1,
                    role="owner",
                    signer_name=ds["owner_name"],
                    signer_email=ds["owner_email"],
                    signer_phone=ds["owner_phone"],
                    signing_token=f"demo_sgn_{ds['case_code'].lower()}_owner",
                    token_expires_at=exp,
                    signature_method="handwritten_electronic",
                    status="signed" if is_done else "pending",
                    signed_at=now - timedelta(days=1) if is_done else None,
                    consent_accepted=is_done,
                )
                s_tenant = AgreementSigner(
                    agreement_id=ag.id,
                    agreement_version=1,
                    role="tenant",
                    signer_name=ds["tenant_name"],
                    signer_email=ds["tenant_email"],
                    signer_phone=ds["tenant_phone"],
                    signing_token=f"demo_sgn_{ds['case_code'].lower()}_tenant",
                    token_expires_at=exp,
                    signature_method="handwritten_electronic",
                    status="signed" if is_done else "pending",
                    signed_at=now - timedelta(hours=18) if is_done else None,
                    consent_accepted=is_done,
                )
                db.add_all([s_owner, s_tenant])
                db.add(
                    AgreementAuditLog(
                        agreement_id=ag.id,
                        actor_label="NRI Demo Seeder",
                        event_type="agreement.demo_seeded",
                        version=1,
                        details=f"[TEST DATA] {ds['scenario']} — DEMO SIGNATURE – NOT LEGALLY VALID",
                    )
                )
                db.add(
                    PropertyActivityEvent(
                        case_id=case.id,
                        owner_user_id=owner.id,
                        actor_name="Legal Agreement Manager",
                        actor_role="admin",
                        event_type="agreement.created",
                        title=f"[TEST DATA] Agreement {ds['agreement_number']} ({ds['agreement_status'].replace('_', ' ')})",
                        entity_type="managed_rental_agreement",
                        entity_id=ag.id,
                    )
                )
            ag_id = ag.id
            ow_s = next((s for s in ag.signers if s.role == "owner"), None)
            if ow_s:
                owner_signing_path = f"/sign-agreement/{ow_s.signing_token}"

        # 5. Rent Payment Record (Dataset 2 – Dubai)
        rent_id = None
        if ds["key"] == "TEST_DATA_2_DUBAI":
            rec = db.scalar(select(RentalPaymentRecord).where(RentalPaymentRecord.receipt_code == "IHP-RNT-DEMO02"))
            if not rec:
                rec = RentalPaymentRecord(
                    receipt_code="IHP-RNT-DEMO02",
                    case_id=case.id,
                    tenant_id=tenant.id,
                    billing_month=today.strftime("%Y-%m"),
                    due_date=today,
                    amount_inr=ds["rent"],
                    paid_amount_inr=ds["rent"],
                    status="paid",
                    payment_reference="DEMO TRANSACTION – NOT A REAL PAYMENT",
                    paid_at=now - timedelta(days=2),
                )
                db.add(rec)
                db.flush()
            rent_id = rec.id

        # 6. Maintenance Request (Dataset 3 – USA)
        maint_id = None
        if ds["key"] == "TEST_DATA_3_USA":
            m = db.scalar(select(PropertyServiceRequest).where(PropertyServiceRequest.request_code == "IHP-SRV-DEMO03"))
            if not m:
                m = PropertyServiceRequest(
                    request_code="IHP-SRV-DEMO03",
                    case_id=case.id,
                    owner_user_id=owner.id,
                    category="Painting",
                    title="[TEST DATA] Full 1BHK Interior Painting Quotation",
                    description="Asian Paints Royale 2-coat living room & bedroom repainting before tenant move-in.",
                    estimated_cost_inr=14500,
                    owner_expense_approved=False,
                    status="awaiting_owner_approval",
                )
                db.add(m)
                db.flush()
                db.add(
                    PropertyActivityEvent(
                        case_id=case.id,
                        owner_user_id=owner.id,
                        actor_name="Bengaluru Maintenance Team",
                        actor_role="property_manager",
                        event_type="maintenance.quotation_uploaded",
                        title="[TEST DATA] Painting quotation ₹14,500 uploaded — awaiting US owner approval",
                        entity_type="property_service_request",
                        entity_id=m.id,
                    )
                )
            maint_id = m.id

        # 7. Property Inspection (Dataset 5 – Australia)
        insp_id = None
        if ds["key"] == "TEST_DATA_5_AUSTRALIA":
            ins = db.scalar(select(PropertyInspection).where(PropertyInspection.inspection_code == "IHP-INS-DEMO05"))
            if not ins:
                ins = PropertyInspection(
                    inspection_code="IHP-INS-DEMO05",
                    case_id=case.id,
                    inspector_name="Ramesh Nair (Bengaluru Inspector)",
                    inspection_type="periodic",
                    scheduled_date=today + timedelta(days=2),
                    remarks="[TEST DATA] Pending scheduled inspection: rooms, walls, plumbing, electrical & water supply check.",
                    status="scheduled",
                )
                db.add(ins)
                db.flush()
                db.add(
                    PropertyActivityEvent(
                        case_id=case.id,
                        owner_user_id=owner.id,
                        actor_name="Ramesh Nair",
                        actor_role="property_manager",
                        event_type="inspection.scheduled",
                        title="[TEST DATA] Periodic property inspection scheduled (Yelahanka 3BHK)",
                        entity_type="property_inspection",
                        entity_id=ins.id,
                    )
                )
            insp_id = ins.id

        # 8. Demo Notification (sandbox only — never externally dispatched)
        send_notification(
            db,
            user_id=owner.id,
            event_type="nri_demo",
            title=f"[TEST DATA] {ds['scenario']}",
            message=f"DEMO NOTIFICATION – NOT SENT. Case {ds['case_code']} ({ds['locality']}, Bengaluru).",
            action_url="/nri-demo",
        )

        results.append({
            "key": ds["key"],
            "label": "TEST DATA",
            "case_id": case.id,
            "case_code": case.case_code,
            "owner_user_id": owner.id,
            "owner_name": ds["owner_name"],
            "owner_email": ds["owner_email"],
            "country": ds["country"],
            "property_title": ds["property_title"],
            "locality": ds["locality"],
            "expected_rent_inr": ds["rent"],
            "security_deposit_inr": ds["deposit"],
            "tenant_id": tenant.id,
            "tenant_name": ds["tenant_name"],
            "tenant_owner_approval": tenant.owner_approval_status,
            "agreement_id": ag_id,
            "agreement_number": ds["agreement_number"],
            "owner_signing_path": owner_signing_path,
            "rent_record_id": rent_id,
            "maintenance_id": maint_id,
            "inspection_id": insp_id,
            "scenario": ds["scenario"],
        })

    db.commit()
    return {
        "seeded": True,
        "count": len(results),
        "safety_notices": {
            "signature": "DEMO SIGNATURE – NOT LEGALLY VALID",
            "payment": "DEMO TRANSACTION – NOT A REAL PAYMENT",
            "notification": "DEMO NOTIFICATION – NOT SENT",
        },
        "datasets": results,
    }


def clear_five_nri_test_datasets(db: Session) -> dict:
    """Safely remove ONLY the 5 seeded NRI test datasets without touching real owners or properties."""
    demo_codes = [d["case_code"] for d in NRI_TEST_DATASETS]
    cases = db.scalars(select(ManagedPropertyCase).where(ManagedPropertyCase.case_code.in_(demo_codes))).all()
    case_ids = [c.id for c in cases]
    deleted = {"cases": 0, "agreements": 0, "tenants": 0, "maintenance": 0, "inspections": 0, "rent_records": 0, "timeline": 0}

    if case_ids:
        deleted["timeline"] = db.query(PropertyActivityEvent).filter(PropertyActivityEvent.case_id.in_(case_ids)).delete(synchronize_session=False)
        deleted["rent_records"] = db.query(RentalPaymentRecord).filter(RentalPaymentRecord.case_id.in_(case_ids)).delete(synchronize_session=False)
        deleted["maintenance"] = db.query(PropertyServiceRequest).filter(PropertyServiceRequest.case_id.in_(case_ids)).delete(synchronize_session=False)
        deleted["inspections"] = db.query(PropertyInspection).filter(PropertyInspection.case_id.in_(case_ids)).delete(synchronize_session=False)
        deleted["tenants"] = db.query(ManagedTenant).filter(ManagedTenant.case_id.in_(case_ids)).delete(synchronize_session=False)
        ags = db.scalars(select(ManagedRentalAgreement).where(ManagedRentalAgreement.case_id.in_(case_ids))).all()
        for ag in ags:
            db.delete(ag)
            deleted["agreements"] += 1
        for c in cases:
            db.delete(c)
            deleted["cases"] += 1
    db.commit()
    return {"cleared": True, "deleted": deleted}
