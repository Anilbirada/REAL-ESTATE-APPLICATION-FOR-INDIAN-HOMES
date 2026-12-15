from datetime import datetime, timezone
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.config import settings
from app.core.security import sign_payment_payload, verify_payment_signature
from app.core.deps import get_current_user, require_roles, STAFF_ROLES, ADMIN_ROLES
from app.models.users import User
from app.models.actors import Agent
from app.models.properties import Property
from app.models.transactions import Booking, Payment, Transaction, Commission, Expense
from app.schemas.schemas import (
    BookingCreate,
    BookingStatusUpdate,
    PaymentOrderCreate,
    PaymentVerifyRequest,
    PaymentRefundRequest,
    ExpenseCreate,
)
from app.services.audit import log_audit, send_notification

router = APIRouter(tags=["Bookings & Finance"])


# --- Bookings ---
@router.post("/bookings", status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: BookingCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prop = db.scalar(select(Property).where(Property.id == payload.property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    if prop.status in {"sold", "rented", "archived", "rejected"}:
        raise HTTPException(status_code=400, detail=f"Property is not available for booking (status: {prop.status})")

    booking = Booking(
        booking_number=f"IHB-{uuid.uuid4().hex[:8].upper()}",
        property_id=prop.id,
        buyer_user_id=current_user.id,
        agent_id=prop.agent_id,
        customer_name=payload.customer_name.strip(),
        customer_email=payload.customer_email.lower(),
        customer_phone=payload.customer_phone.strip(),
        booking_amount_inr=payload.booking_amount_inr,
        total_property_price_inr=float(prop.price_inr),
        status="requested",  # Never auto-mark property as sold on booking request!
        payment_status="pending",
        notes=payload.notes,
    )
    db.add(booking)
    db.flush()

    send_notification(
        db,
        user_id=current_user.id,
        event_type="booking",
        title=f"Booking Application Submitted ({booking.booking_number})",
        message=f"Your booking request for {prop.title} has been submitted. Proceed to payment to reserve the property.",
        action_url="/dashboard/bookings",
    )
    if prop.agent and prop.agent.user_id:
        send_notification(
            db,
            user_id=prop.agent.user_id,
            event_type="booking",
            title=f"New Booking Request: {prop.title}",
            message=f"{booking.customer_name} submitted booking {booking.booking_number} for ₹{int(payload.booking_amount_inr):,}.",
            action_url="/dashboard/bookings",
        )
    log_audit(db, user_id=current_user.id, action="booking.create", entity_type="booking", entity_id=booking.id)
    db.commit()
    db.refresh(booking)
    return {
        "id": booking.id,
        "booking_number": booking.booking_number,
        "property_id": booking.property_id,
        "property_title": prop.title,
        "booking_amount_inr": float(booking.booking_amount_inr),
        "total_property_price_inr": float(booking.total_property_price_inr),
        "status": booking.status,
        "payment_status": booking.payment_status,
        "created_at": booking.created_at,
    }


@router.get("/bookings")
def list_bookings(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = current_user.role.name if current_user.role else ""
    stmt = select(Booking)
    if role in STAFF_ROLES:
        pass
    elif role == "agent":
        agent = db.scalar(select(Agent).where(Agent.user_id == current_user.id))
        if agent:
            stmt = stmt.where((Booking.agent_id == agent.id) | (Booking.buyer_user_id == current_user.id))
        else:
            stmt = stmt.where(Booking.buyer_user_id == current_user.id)
    else:
        stmt = stmt.where(Booking.buyer_user_id == current_user.id)

    rows = db.scalars(stmt.order_by(Booking.created_at.desc())).all()
    return [
        {
            "id": b.id,
            "booking_number": b.booking_number,
            "property_id": b.property_id,
            "property_title": b.property.title if b.property else "",
            "property_city": b.property.city_name if b.property else "",
            "customer_name": b.customer_name,
            "customer_email": b.customer_email,
            "customer_phone": b.customer_phone,
            "booking_amount_inr": float(b.booking_amount_inr),
            "total_property_price_inr": float(b.total_property_price_inr),
            "status": b.status,
            "payment_status": b.payment_status,
            "cancellation_reason": b.cancellation_reason,
            "refund_amount_inr": float(b.refund_amount_inr) if b.refund_amount_inr else None,
            "created_at": b.created_at,
        }
        for b in rows
    ]


@router.put("/bookings/{booking_id}/status")
def update_booking_status(
    booking_id: int,
    payload: BookingStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = db.get(Booking, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    role = current_user.role.name if current_user.role else ""
    is_buyer = booking.buyer_user_id == current_user.id
    if not (role in STAFF_ROLES or (is_buyer and payload.status == "cancelled")):
        raise HTTPException(status_code=403, detail="Not authorized to change this booking status")

    booking.status = payload.status
    if payload.cancellation_reason:
        booking.cancellation_reason = payload.cancellation_reason
    if payload.refund_amount_inr is not None:
        booking.refund_amount_inr = payload.refund_amount_inr

    prop = db.get(Property, booking.property_id)
    if prop:
        if payload.status in {"reserved", "confirmed"} and prop.status in {"published", "verified"}:
            prop.status = "reserved"
        elif payload.status == "completed":
            prop.status = "sold" if prop.listing_type == "buy" else "rented"
            if booking.agent_id:
                agent = db.get(Agent, booking.agent_id)
                if agent:
                    agent.deals_closed += 1
                    comm_amt = round(float(booking.total_property_price_inr) * (agent.commission_rate_pct / 100.0), 2)
                    db.add(
                        Commission(
                            agent_id=agent.id,
                            booking_id=booking.id,
                            property_id=prop.id,
                            deal_value_inr=booking.total_property_price_inr,
                            commission_rate_pct=agent.commission_rate_pct,
                            commission_amount_inr=comm_amt,
                            status="pending",
                        )
                    )
        elif payload.status in {"cancelled", "refunded"} and prop.status == "reserved":
            prop.status = "published"

    send_notification(
        db,
        user_id=booking.buyer_user_id,
        event_type="booking",
        title=f"Booking {booking.booking_number} Updated",
        message=f"Your booking status is now '{booking.status}'.",
        action_url="/dashboard/bookings",
    )
    log_audit(db, user_id=current_user.id, action=f"booking.{payload.status}", entity_type="booking", entity_id=booking.id)
    db.commit()
    return {"id": booking.id, "booking_number": booking.booking_number, "status": booking.status}


# --- Payments (Test Mode Gateway — Never stores raw card details) ---
@router.post("/payments/create-order", status_code=status.HTTP_201_CREATED)
def create_payment_order(
    payload: PaymentOrderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order_id = f"order_test_{uuid.uuid4().hex[:12]}"
    receipt_no = f"RCPT-{uuid.uuid4().hex[:8].upper()}"

    txn = Transaction(
        transaction_ref=f"TXN-{uuid.uuid4().hex[:10].upper()}",
        booking_id=payload.booking_id,
        user_id=current_user.id,
        transaction_type=f"{payload.payment_category}_payment",
        amount_inr=payload.amount_inr,
        status="pending",
        description=f"{payload.payment_category} payment initiated ({settings.PAYMENT_PROVIDER})",
    )
    db.add(txn)
    db.flush()

    payment = Payment(
        receipt_number=receipt_no,
        transaction_id=txn.id,
        booking_id=payload.booking_id,
        rental_agreement_id=payload.rental_agreement_id,
        payer_user_id=current_user.id,
        payment_category=payload.payment_category,
        provider=settings.PAYMENT_PROVIDER,
        provider_order_id=order_id,
        payment_method=payload.payment_method,
        amount_inr=payload.amount_inr,
        status="pending",
        is_test_mode=True,
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)

    # For test-mode checkout verification
    test_payment_id = f"pay_test_{uuid.uuid4().hex[:12]}"
    test_signature = sign_payment_payload(order_id, test_payment_id)

    return {
        "payment_id": payment.id,
        "receipt_number": payment.receipt_number,
        "provider": payment.provider,
        "key_id": settings.RAZORPAY_KEY_ID,
        "provider_order_id": order_id,
        "amount_inr": float(payment.amount_inr),
        "currency": "INR",
        "is_test_mode": True,
        "test_checkout_hint": {
            "provider_payment_id": test_payment_id,
            "signature": test_signature,
        },
    }


@router.post("/payments/verify")
def verify_payment(
    payload: PaymentVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    payment = db.get(Payment, payload.payment_id)
    if not payment:
        raise HTTPException(status_code=404, detail="Payment record not found")
    if payment.provider_order_id != payload.provider_order_id:
        raise HTTPException(status_code=400, detail="Order ID mismatch")

    if not verify_payment_signature(payload.provider_order_id, payload.provider_payment_id, payload.signature):
        payment.status = "failed"
        if payment.transaction_id:
            txn = db.get(Transaction, payment.transaction_id)
            if txn:
                txn.status = "failed"
        db.commit()
        raise HTTPException(status_code=400, detail="Invalid payment signature verification")

    payment.provider_payment_id = payload.provider_payment_id
    payment.status = "successful"
    payment.paid_at = datetime.now(timezone.utc)

    if payment.transaction_id:
        txn = db.get(Transaction, payment.transaction_id)
        if txn:
            txn.status = "successful"

    if payment.booking_id:
        booking = db.get(Booking, payment.booking_id)
        if booking:
            booking.payment_status = "successful"
            if booking.status == "requested":
                booking.status = "reserved"

    send_notification(
        db,
        user_id=current_user.id,
        event_type="payment",
        title=f"Payment Successful — {payment.receipt_number}",
        message=f"Test-mode payment of ₹{float(payment.amount_inr):,.2f} verified.",
        action_url="/dashboard/finance",
    )
    log_audit(db, user_id=current_user.id, action="payment.verify", entity_type="payment", entity_id=payment.id)
    db.commit()
    return {
        "payment_id": payment.id,
        "receipt_number": payment.receipt_number,
        "status": payment.status,
        "amount_inr": float(payment.amount_inr),
        "paid_at": payment.paid_at,
        "is_test_mode": payment.is_test_mode,
    }


@router.post("/payments/{payment_id}/refund")
def refund_payment(
    payment_id: int,
    payload: PaymentRefundRequest,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    payment = db.get(Payment, payment_id)
    if not payment or payment.status not in {"successful", "partially_refunded"}:
        raise HTTPException(status_code=400, detail="Payment is not eligible for refund")
    max_refundable = float(payment.amount_inr) - float(payment.refunded_amount_inr)
    if payload.refund_amount_inr > max_refundable:
        raise HTTPException(status_code=400, detail=f"Refund exceeds refundable amount (₹{max_refundable:,.2f})")

    payment.refunded_amount_inr = float(payment.refunded_amount_inr) + payload.refund_amount_inr
    payment.status = "refunded" if payment.refunded_amount_inr >= float(payment.amount_inr) else "partially_refunded"
    if payment.booking_id:
        booking = db.get(Booking, payment.booking_id)
        if booking:
            booking.payment_status = payment.status
            booking.refund_amount_inr = payment.refunded_amount_inr

    log_audit(db, user_id=current_user.id, action="payment.refund", entity_type="payment", entity_id=payment.id, details=payload.reason)
    db.commit()
    return {"payment_id": payment.id, "status": payment.status, "refunded_amount_inr": float(payment.refunded_amount_inr)}


@router.get("/payments")
def list_payments(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = current_user.role.name if current_user.role else ""
    stmt = select(Payment)
    if role not in STAFF_ROLES:
        stmt = stmt.where(Payment.payer_user_id == current_user.id)
    rows = db.scalars(stmt.order_by(Payment.created_at.desc()).limit(100)).all()
    return [
        {
            "id": p.id,
            "receipt_number": p.receipt_number,
            "booking_id": p.booking_id,
            "payment_category": p.payment_category,
            "provider": p.provider,
            "payment_method": p.payment_method,
            "amount_inr": float(p.amount_inr),
            "refunded_amount_inr": float(p.refunded_amount_inr),
            "status": p.status,
            "is_test_mode": p.is_test_mode,
            "paid_at": p.paid_at,
            "created_at": p.created_at,
        }
        for p in rows
    ]


@router.get("/finance/summary")
def finance_summary(current_user: User = Depends(require_roles(*STAFF_ROLES)), db: Session = Depends(get_db)):
    total_revenue = float(
        db.scalar(select(func.coalesce(func.sum(Payment.amount_inr), 0)).where(Payment.status == "successful")) or 0
    )
    pending_payments = float(
        db.scalar(select(func.coalesce(func.sum(Payment.amount_inr), 0)).where(Payment.status.in_(["pending", "processing"]))) or 0
    )
    total_refunds = float(db.scalar(select(func.coalesce(func.sum(Payment.refunded_amount_inr), 0))) or 0)
    total_commissions = float(db.scalar(select(func.coalesce(func.sum(Commission.commission_amount_inr), 0))) or 0)
    total_expenses = float(db.scalar(select(func.coalesce(func.sum(Expense.amount_inr), 0))) or 0)

    commissions = db.scalars(select(Commission).order_by(Commission.created_at.desc()).limit(25)).all()
    expenses = db.scalars(select(Expense).order_by(Expense.expense_date.desc()).limit(25)).all()

    return {
        "total_revenue_inr": total_revenue,
        "pending_payments_inr": pending_payments,
        "total_refunds_inr": total_refunds,
        "total_commissions_inr": total_commissions,
        "total_expenses_inr": total_expenses,
        "net_income_inr": round(total_revenue - total_refunds - total_commissions - total_expenses, 2),
        "commissions": [
            {
                "id": c.id,
                "agent_name": c.agent.user.full_name if (c.agent and c.agent.user) else f"Agent #{c.agent_id}",
                "deal_value_inr": float(c.deal_value_inr),
                "commission_rate_pct": float(c.commission_rate_pct),
                "commission_amount_inr": float(c.commission_amount_inr),
                "status": c.status,
                "created_at": c.created_at,
            }
            for c in commissions
        ],
        "expenses": [
            {
                "id": e.id,
                "category": e.category,
                "title": e.title,
                "amount_inr": float(e.amount_inr),
                "expense_date": e.expense_date,
            }
            for e in expenses
        ],
    }


@router.post("/finance/expenses", status_code=status.HTTP_201_CREATED)
def create_expense(
    payload: ExpenseCreate,
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    exp = Expense(
        recorded_by_id=current_user.id,
        property_id=payload.property_id,
        category=payload.category,
        title=payload.title,
        amount_inr=payload.amount_inr,
        expense_date=payload.expense_date,
        notes=payload.notes,
    )
    db.add(exp)
    db.commit()
    db.refresh(exp)
    return {"id": exp.id, "title": exp.title, "amount_inr": float(exp.amount_inr), "expense_date": exp.expense_date}
