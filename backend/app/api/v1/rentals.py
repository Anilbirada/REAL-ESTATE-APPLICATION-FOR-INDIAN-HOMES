from datetime import datetime, date, timezone
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, or_
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.deps import get_current_user, require_roles, STAFF_ROLES
from app.models.users import User
from app.models.properties import Property
from app.models.transactions import RentalAgreement, RentPayment, MaintenanceRequest
from app.schemas.schemas import RentalAgreementCreate, MaintenanceCreate
from app.services.audit import log_audit, send_notification

router = APIRouter(prefix="/rentals", tags=["Rental Management"])


@router.post("/agreements", status_code=status.HTTP_201_CREATED)
def create_rental_agreement(
    payload: RentalAgreementCreate,
    current_user: User = Depends(require_roles("super_admin", "admin", "property_manager", "owner", "agent")),
    db: Session = Depends(get_db),
):
    prop = db.scalar(select(Property).where(Property.id == payload.property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    if payload.end_date <= payload.start_date:
        raise HTTPException(status_code=400, detail="Agreement end date must be after start date")

    agreement = RentalAgreement(
        agreement_number=f"IHR-{uuid.uuid4().hex[:8].upper()}",
        property_id=prop.id,
        tenant_user_id=payload.tenant_user_id,
        landlord_user_id=prop.owner_user_id or current_user.id,
        monthly_rent_inr=payload.monthly_rent_inr,
        security_deposit_inr=payload.security_deposit_inr,
        rent_due_day=payload.rent_due_day,
        start_date=payload.start_date,
        end_date=payload.end_date,
        status="active",
        terms_notes=payload.terms_notes,
    )
    db.add(agreement)
    db.flush()

    # Create first month's rent invoice
    first_due = date(payload.start_date.year, payload.start_date.month, min(payload.rent_due_day, 28))
    db.add(
        RentPayment(
            rental_agreement_id=agreement.id,
            billing_month=payload.start_date.strftime("%Y-%m"),
            due_date=first_due,
            amount_inr=payload.monthly_rent_inr,
            status="pending",
        )
    )

    send_notification(
        db,
        user_id=payload.tenant_user_id,
        event_type="rent_due",
        title=f"Rental Agreement Active ({agreement.agreement_number})",
        message=f"Monthly rent ₹{int(payload.monthly_rent_inr):,} is due on day {payload.rent_due_day} of each month.",
        action_url="/dashboard/rentals",
    )
    log_audit(db, user_id=current_user.id, action="rental.create", entity_type="rental_agreement", entity_id=agreement.id)
    db.commit()
    db.refresh(agreement)
    return {"id": agreement.id, "agreement_number": agreement.agreement_number, "status": agreement.status}


@router.get("/agreements")
def list_rental_agreements(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = current_user.role.name if current_user.role else ""
    stmt = select(RentalAgreement)
    if role not in STAFF_ROLES:
        stmt = stmt.where(
            or_(
                RentalAgreement.tenant_user_id == current_user.id,
                RentalAgreement.landlord_user_id == current_user.id,
            )
        )
    rows = db.scalars(stmt.order_by(RentalAgreement.created_at.desc())).all()
    return [
        {
            "id": a.id,
            "agreement_number": a.agreement_number,
            "property_id": a.property_id,
            "property_title": a.property.title if a.property else "",
            "property_city": a.property.city_name if a.property else "",
            "tenant_name": a.tenant.full_name if a.tenant else "",
            "landlord_name": a.landlord.full_name if a.landlord else "",
            "monthly_rent_inr": float(a.monthly_rent_inr),
            "security_deposit_inr": float(a.security_deposit_inr),
            "rent_due_day": a.rent_due_day,
            "start_date": a.start_date,
            "end_date": a.end_date,
            "status": a.status,
            "rent_payments": [
                {
                    "id": rp.id,
                    "billing_month": rp.billing_month,
                    "due_date": rp.due_date,
                    "amount_inr": float(rp.amount_inr),
                    "late_fee_inr": float(rp.late_fee_inr),
                    "status": rp.status,
                    "paid_at": rp.paid_at,
                }
                for rp in a.rent_payments
            ],
        }
        for a in rows
    ]


@router.post("/rent-payments/{rent_payment_id}/mark-paid")
def mark_rent_paid(
    rent_payment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rp = db.get(RentPayment, rent_payment_id)
    if not rp:
        raise HTTPException(status_code=404, detail="Rent payment not found")
    rp.status = "paid"
    rp.paid_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": rp.id, "status": rp.status, "paid_at": rp.paid_at}


@router.post("/maintenance", status_code=status.HTTP_201_CREATED)
def create_maintenance_request(
    payload: MaintenanceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    agreement = db.get(RentalAgreement, payload.rental_agreement_id)
    if not agreement:
        raise HTTPException(status_code=404, detail="Rental agreement not found")
    req = MaintenanceRequest(
        rental_agreement_id=agreement.id,
        property_id=agreement.property_id,
        tenant_user_id=current_user.id,
        title=payload.title,
        description=payload.description,
        priority=payload.priority,
        status="open",
    )
    db.add(req)
    send_notification(
        db,
        user_id=agreement.landlord_user_id,
        event_type="maintenance",
        title=f"Maintenance Request: {payload.title}",
        message=f"Priority: {payload.priority}. {payload.description[:120]}",
        action_url="/dashboard/rentals",
    )
    db.commit()
    db.refresh(req)
    return {"id": req.id, "title": req.title, "status": req.status, "priority": req.priority}


@router.get("/maintenance")
def list_maintenance_requests(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = current_user.role.name if current_user.role else ""
    stmt = select(MaintenanceRequest)
    if role not in STAFF_ROLES:
        stmt = stmt.where(MaintenanceRequest.tenant_user_id == current_user.id)
    rows = db.scalars(stmt.order_by(MaintenanceRequest.created_at.desc())).all()
    return [
        {
            "id": m.id,
            "rental_agreement_id": m.rental_agreement_id,
            "property_id": m.property_id,
            "title": m.title,
            "description": m.description,
            "priority": m.priority,
            "status": m.status,
            "created_at": m.created_at,
        }
        for m in rows
    ]
