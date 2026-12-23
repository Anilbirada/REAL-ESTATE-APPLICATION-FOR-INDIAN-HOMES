from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.deps import get_current_user, get_current_user_optional, require_roles, CRM_ROLES, STAFF_ROLES
from app.models.users import User
from app.models.actors import Agent
from app.models.properties import Property
from app.models.crm import CrmCustomer, Enquiry, Lead, LeadActivity, SiteVisit
from app.core.security import normalize_phone
import uuid
from app.schemas.schemas import (
    EnquiryCreate,
    LeadCreate,
    LeadUpdate,
    LeadActivityCreate,
    SiteVisitCreate,
    SiteVisitUpdate,
)
from app.services.audit import log_audit, send_notification

router = APIRouter(tags=["CRM & Site Visits"])

VALID_LEAD_STATUSES = {
    "new",
    "contacted",
    "qualified",
    "property_shortlisted",
    "visit_scheduled",
    "interested",
    "site_visit_scheduled",
    "negotiation",
    "converted",
    "lost",
    "not_interested",
    "on_hold",
}


# --- Enquiries ---
@router.post("/enquiries", status_code=status.HTTP_201_CREATED)
def create_enquiry(
    payload: EnquiryCreate,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    prop = None
    assigned_agent_id = None
    if payload.property_id:
        prop = db.scalar(select(Property).where(Property.id == payload.property_id, Property.deleted_at.is_(None)))
        if not prop:
            raise HTTPException(status_code=404, detail="Property not found")
        prop.enquiries_count = (prop.enquiries_count or 0) + 1
        assigned_agent_id = prop.agent_id

    # Deduplicate / reuse unified CrmCustomer by normalized phone or email
    norm_phone = normalize_phone(payload.phone, "+91") or payload.phone.strip()
    norm_email = payload.email.strip().lower() if payload.email else None
    customer = db.scalar(
        select(CrmCustomer).where(
            or_(
                CrmCustomer.normalized_phone == norm_phone,
                CrmCustomer.normalized_email == norm_email if norm_email else False,
            )
        )
    )
    customer_reused = customer is not None
    if not customer:
        customer = CrmCustomer(
            customer_code=f"IHP-CUST-{uuid.uuid4().hex[:6].upper()}",
            user_id=current_user.id if current_user else None,
            assigned_agent_id=assigned_agent_id,
            full_name=payload.name.strip(),
            email=norm_email,
            phone=payload.phone.strip(),
            normalized_phone=norm_phone,
            normalized_email=norm_email,
            customer_type="tenant" if (prop and prop.listing_type == "rent") else "buyer",
            property_interest=prop.listing_type if prop else "buy",
            preferred_location=prop.locality if prop else "Bengaluru",
            budget_max_inr=float(prop.price_inr) if prop else None,
            is_demo=False,
        )
        db.add(customer)
        db.flush()

    enquiry = Enquiry(
        property_id=payload.property_id,
        user_id=current_user.id if current_user else None,
        customer_id=customer.id,
        assigned_agent_id=assigned_agent_id,
        name=payload.name.strip(),
        email=payload.email.lower(),
        phone=payload.phone.strip(),
        enquiry_type=payload.enquiry_type,
        preferred_contact_method="whatsapp" if payload.enquiry_type == "whatsapp" else "phone",
        source="property_enquiry" if payload.property_id else "website",
        message=payload.message.strip(),
        status="new",
        is_demo=False,
    )
    db.add(enquiry)
    db.flush()

    # Automatically create a linked CRM Lead + Activity
    lead = Lead(
        lead_code=f"IHP-LD-{uuid.uuid4().hex[:6].upper()}",
        enquiry_id=enquiry.id,
        customer_id=customer.id,
        property_id=payload.property_id,
        buyer_user_id=current_user.id if current_user else None,
        assigned_agent_id=assigned_agent_id,
        customer_name=enquiry.name,
        customer_email=enquiry.email,
        customer_phone=enquiry.phone,
        customer_type=customer.customer_type,
        listing_purpose=prop.listing_type if prop else "buy",
        property_type=prop.category if prop else None,
        preferred_location=prop.locality if prop else "Bengaluru",
        source=payload.enquiry_type if payload.enquiry_type in {"whatsapp", "call"} else ("property_enquiry" if payload.property_id else "website"),
        status="new",
        priority="high" if payload.property_id else "medium",
        preferred_city=prop.city_name if prop else "Bengaluru",
        budget_inr=float(prop.price_inr) if prop else None,
        notes=enquiry.message,
        is_demo=False,
    )
    db.add(lead)
    db.flush()
    db.add(
        LeadActivity(
            lead_id=lead.id,
            actor_user_id=current_user.id if current_user else None,
            activity_type="enquiry_linked",
            content=f"Auto-created from {enquiry.enquiry_type} enquiry" + (f" for {prop.title}" if prop else "") + (" (existing customer reused)" if customer_reused else ""),
        )
    )

    # Notify agent or owner
    if prop and prop.agent and prop.agent.user_id:
        send_notification(
            db,
            user_id=prop.agent.user_id,
            event_type="enquiry",
            title=f"New Enquiry: {prop.title}",
            message=f"{enquiry.name} ({enquiry.phone}) enquired about {prop.title}.",
            action_url="/dashboard/crm",
        )
    elif prop and prop.owner_user_id:
        send_notification(
            db,
            user_id=prop.owner_user_id,
            event_type="enquiry",
            title=f"New Enquiry: {prop.title}",
            message=f"{enquiry.name} ({enquiry.phone}) sent an enquiry.",
            action_url="/dashboard",
        )

    db.commit()
    db.refresh(enquiry)
    return {
        "id": enquiry.id,
        "lead_id": lead.id,
        "customer_id": customer.id,
        "customer_reused": customer_reused,
        "status": enquiry.status,
        "message": "Your enquiry has been received. Our team will contact you shortly.",
    }


@router.get("/enquiries")
def list_enquiries(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = current_user.role.name if current_user.role else ""
    stmt = select(Enquiry)
    if role in STAFF_ROLES:
        pass
    elif role == "agent":
        agent = db.scalar(select(Agent).where(Agent.user_id == current_user.id))
        if agent:
            stmt = stmt.where(or_(Enquiry.assigned_agent_id == agent.id, Enquiry.user_id == current_user.id))
        else:
            stmt = stmt.where(Enquiry.user_id == current_user.id)
    else:
        stmt = stmt.where(Enquiry.user_id == current_user.id)

    rows = db.scalars(stmt.order_by(Enquiry.created_at.desc()).limit(100)).all()
    return [
        {
            "id": e.id,
            "property_id": e.property_id,
            "property_title": e.property.title if e.property else "General Enquiry",
            "name": e.name,
            "email": e.email,
            "phone": e.phone,
            "enquiry_type": e.enquiry_type,
            "message": e.message,
            "status": e.status,
            "created_at": e.created_at,
        }
        for e in rows
    ]


# --- CRM Leads ---
def serialize_lead(lead: Lead) -> dict:
    return {
        "id": lead.id,
        "property_id": lead.property_id,
        "property_title": lead.property.title if lead.property else None,
        "assigned_agent_id": lead.assigned_agent_id,
        "assigned_agent_name": lead.assigned_agent.user.full_name if (lead.assigned_agent and lead.assigned_agent.user) else None,
        "customer_name": lead.customer_name,
        "customer_email": lead.customer_email,
        "customer_phone": lead.customer_phone,
        "source": lead.source,
        "status": lead.status,
        "priority": lead.priority,
        "budget_inr": float(lead.budget_inr) if lead.budget_inr else None,
        "preferred_city": lead.preferred_city,
        "next_followup_at": lead.next_followup_at,
        "lost_reason": lead.lost_reason,
        "notes": lead.notes,
        "activities": [
            {
                "id": a.id,
                "activity_type": a.activity_type,
                "content": a.content,
                "created_at": a.created_at,
            }
            for a in lead.activities[:10]
        ],
        "created_at": lead.created_at,
        "updated_at": lead.updated_at,
    }


@router.get("/crm/leads")
def list_leads(
    status_filter: Optional[str] = None,
    priority: Optional[str] = None,
    current_user: User = Depends(require_roles(*CRM_ROLES)),
    db: Session = Depends(get_db),
):
    stmt = select(Lead)
    if current_user.role.name == "agent":
        agent = db.scalar(select(Agent).where(Agent.user_id == current_user.id))
        if agent:
            stmt = stmt.where(Lead.assigned_agent_id == agent.id)
    if status_filter:
        stmt = stmt.where(Lead.status == status_filter)
    if priority:
        stmt = stmt.where(Lead.priority == priority)
    leads = db.scalars(stmt.order_by(Lead.created_at.desc())).all()
    return [serialize_lead(l) for l in leads]


@router.get("/crm/stats")
def crm_stats(current_user: User = Depends(require_roles(*CRM_ROLES)), db: Session = Depends(get_db)):
    base = select(Lead)
    if current_user.role.name == "agent":
        agent = db.scalar(select(Agent).where(Agent.user_id == current_user.id))
        if agent:
            base = base.where(Lead.assigned_agent_id == agent.id)

    leads = db.scalars(base).all()
    by_status = {s: 0 for s in ["new", "contacted", "interested", "site_visit_scheduled", "negotiation", "converted", "lost"]}
    by_source: dict[str, int] = {}
    for l in leads:
        by_status[l.status] = by_status.get(l.status, 0) + 1
        by_source[l.source] = by_source.get(l.source, 0) + 1

    total = len(leads)
    converted = by_status.get("converted", 0)
    return {
        "total_leads": total,
        "converted_leads": converted,
        "conversion_rate_pct": round((converted / total) * 100, 1) if total else 0.0,
        "pipeline_by_status": [{"status": k, "count": v} for k, v in by_status.items()],
        "leads_by_source": [{"source": k, "count": v} for k, v in by_source.items()],
    }


@router.post("/crm/leads", status_code=status.HTTP_201_CREATED)
def create_lead(
    payload: LeadCreate,
    current_user: User = Depends(require_roles(*CRM_ROLES)),
    db: Session = Depends(get_db),
):
    if payload.status not in VALID_LEAD_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid lead status")

    assigned_agent_id = payload.assigned_agent_id
    if not assigned_agent_id and current_user.role.name == "agent":
        agent = db.scalar(select(Agent).where(Agent.user_id == current_user.id))
        if agent:
            assigned_agent_id = agent.id

    lead = Lead(
        property_id=payload.property_id,
        assigned_agent_id=assigned_agent_id,
        customer_name=payload.customer_name,
        customer_email=payload.customer_email.lower(),
        customer_phone=payload.customer_phone,
        source=payload.source,
        status=payload.status,
        priority=payload.priority,
        budget_inr=payload.budget_inr,
        preferred_city=payload.preferred_city,
        next_followup_at=payload.next_followup_at,
        notes=payload.notes,
    )
    db.add(lead)
    db.flush()
    db.add(LeadActivity(lead_id=lead.id, actor_user_id=current_user.id, activity_type="note", content="Lead created"))
    log_audit(db, user_id=current_user.id, action="lead.create", entity_type="lead", entity_id=lead.id)
    db.commit()
    db.refresh(lead)
    return serialize_lead(lead)


@router.put("/crm/leads/{lead_id}")
def update_lead(
    lead_id: int,
    payload: LeadUpdate,
    current_user: User = Depends(require_roles(*CRM_ROLES)),
    db: Session = Depends(get_db),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")

    if payload.status:
        if payload.status not in VALID_LEAD_STATUSES:
            raise HTTPException(status_code=400, detail="Invalid lead status")
        if payload.status != lead.status:
            db.add(
                LeadActivity(
                    lead_id=lead.id,
                    actor_user_id=current_user.id,
                    activity_type="status_change",
                    content=f"Status changed from {lead.status} to {payload.status}",
                )
            )
            lead.status = payload.status

    for field in ("priority", "assigned_agent_id", "next_followup_at", "lost_reason", "notes"):
        val = getattr(payload, field)
        if val is not None:
            setattr(lead, field, val)

    db.commit()
    db.refresh(lead)
    return serialize_lead(lead)


@router.post("/crm/leads/{lead_id}/activities", status_code=status.HTTP_201_CREATED)
def add_lead_activity(
    lead_id: int,
    payload: LeadActivityCreate,
    current_user: User = Depends(require_roles(*CRM_ROLES)),
    db: Session = Depends(get_db),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    act = LeadActivity(
        lead_id=lead.id,
        actor_user_id=current_user.id,
        activity_type=payload.activity_type,
        content=payload.content,
    )
    db.add(act)
    db.commit()
    db.refresh(act)
    return {"id": act.id, "activity_type": act.activity_type, "content": act.content, "created_at": act.created_at}


# --- Site Visits ---
@router.post("/site-visits", status_code=status.HTTP_201_CREATED)
def request_site_visit(
    payload: SiteVisitCreate,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    prop = db.scalar(select(Property).where(Property.id == payload.property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    # Prevent conflicting bookings for the same property, date, and slot
    conflict = db.scalar(
        select(SiteVisit).where(
            SiteVisit.property_id == payload.property_id,
            SiteVisit.visit_date == payload.visit_date,
            SiteVisit.time_slot == payload.time_slot,
            SiteVisit.status.in_(["requested", "confirmed", "rescheduled"]),
        )
    )
    if conflict:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Time slot {payload.time_slot} on {payload.visit_date} is already booked for this property. Please choose another slot.",
        )

    visit = SiteVisit(
        property_id=prop.id,
        user_id=current_user.id if current_user else None,
        agent_id=prop.agent_id,
        visitor_name=payload.visitor_name.strip(),
        visitor_email=payload.visitor_email.lower(),
        visitor_phone=payload.visitor_phone.strip(),
        visit_date=payload.visit_date,
        time_slot=payload.time_slot,
        status="requested",
        notes=payload.notes,
    )
    db.add(visit)

    if prop.agent and prop.agent.user_id:
        send_notification(
            db,
            user_id=prop.agent.user_id,
            event_type="site_visit",
            title=f"Site Visit Request: {prop.title}",
            message=f"{visit.visitor_name} requested a visit on {visit.visit_date} ({visit.time_slot}).",
            action_url="/dashboard/site-visits",
        )
    if current_user:
        send_notification(
            db,
            user_id=current_user.id,
            event_type="site_visit",
            title="Site Visit Requested",
            message=f"Your visit for {prop.title} on {visit.visit_date} ({visit.time_slot}) is pending confirmation.",
            action_url="/dashboard/site-visits",
        )
    db.commit()
    db.refresh(visit)
    return {
        "id": visit.id,
        "property_id": visit.property_id,
        "property_title": prop.title,
        "visit_date": visit.visit_date,
        "time_slot": visit.time_slot,
        "status": visit.status,
    }


@router.get("/site-visits")
def list_site_visits(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = current_user.role.name if current_user.role else ""
    stmt = select(SiteVisit)
    if role in STAFF_ROLES:
        pass
    elif role == "agent":
        agent = db.scalar(select(Agent).where(Agent.user_id == current_user.id))
        if agent:
            stmt = stmt.where(or_(SiteVisit.agent_id == agent.id, SiteVisit.user_id == current_user.id))
        else:
            stmt = stmt.where(SiteVisit.user_id == current_user.id)
    else:
        stmt = stmt.where(SiteVisit.user_id == current_user.id)

    visits = db.scalars(stmt.order_by(SiteVisit.visit_date.desc(), SiteVisit.created_at.desc())).all()
    return [
        {
            "id": v.id,
            "property_id": v.property_id,
            "property_title": v.property.title if v.property else "",
            "property_city": v.property.city_name if v.property else "",
            "visitor_name": v.visitor_name,
            "visitor_email": v.visitor_email,
            "visitor_phone": v.visitor_phone,
            "visit_date": v.visit_date,
            "time_slot": v.time_slot,
            "status": v.status,
            "notes": v.notes,
            "feedback": v.feedback,
            "rating": v.rating,
            "agent_name": v.agent.user.full_name if (v.agent and v.agent.user) else None,
            "created_at": v.created_at,
        }
        for v in visits
    ]


@router.put("/site-visits/{visit_id}")
def update_site_visit(
    visit_id: int,
    payload: SiteVisitUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    visit = db.get(SiteVisit, visit_id)
    if not visit:
        raise HTTPException(status_code=404, detail="Site visit not found")

    if payload.visit_date or payload.time_slot:
        new_date = payload.visit_date or visit.visit_date
        new_slot = payload.time_slot or visit.time_slot
        conflict = db.scalar(
            select(SiteVisit).where(
                SiteVisit.id != visit.id,
                SiteVisit.property_id == visit.property_id,
                SiteVisit.visit_date == new_date,
                SiteVisit.time_slot == new_slot,
                SiteVisit.status.in_(["requested", "confirmed", "rescheduled"]),
            )
        )
        if conflict:
            raise HTTPException(status_code=409, detail="Selected date/time slot conflicts with another visit")
        visit.visit_date = new_date
        visit.time_slot = new_slot

    if payload.status:
        visit.status = payload.status
    if payload.agent_id is not None:
        visit.agent_id = payload.agent_id
    if payload.feedback is not None:
        visit.feedback = payload.feedback
    if payload.rating is not None:
        visit.rating = payload.rating

    if visit.user_id and payload.status in {"confirmed", "rejected", "rescheduled", "completed", "cancelled"}:
        send_notification(
            db,
            user_id=visit.user_id,
            event_type="site_visit",
            title=f"Site Visit {payload.status.title()}",
            message=f"Your site visit on {visit.visit_date} ({visit.time_slot}) is now {payload.status}.",
            action_url="/dashboard/site-visits",
        )
    db.commit()
    db.refresh(visit)
    return {
        "id": visit.id,
        "status": visit.status,
        "visit_date": visit.visit_date,
        "time_slot": visit.time_slot,
        "feedback": visit.feedback,
        "rating": visit.rating,
    }
