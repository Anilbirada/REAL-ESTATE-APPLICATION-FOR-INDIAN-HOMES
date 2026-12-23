"""
INDIAN HOMES PROPERTIES — Enterprise Interactive Executive Dashboard & Complete CRM API.

Features:
- Real-time Executive Dashboard (14 KPIs with period comparison, Property/CRM/Business charts,
  Recent Activities feed, Management Alerts, full filters, and safe Demo Mode isolation).
- Unified Customer Management with phone/email deduplication.
- Full 10-stage Sales Pipeline (Kanban drag-and-drop), Lead Assignment, Activity History.
- Agent Management & Performance Metrics.
- Follow-Up Management with overdue tracking and reminders.
- Property Visit / Appointment scheduling with agent + property slot conflict prevention.
- CRM Reports with CSV and PDF export (permission-gated).
- Safe Demo Data Seeder & Clearer (Admin only; strictly isolated via `is_demo=True`).
"""
from collections import defaultdict
import csv
from datetime import datetime, date, timedelta, timezone
import io
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_, and_
from sqlalchemy.orm import Session

from app.core.deps import (
    get_current_user,
    require_roles,
    ADMIN_ROLES,
    STAFF_ROLES,
    CRM_ROLES,
)
from app.core.security import normalize_phone
from app.db.session import get_db
from app.models.users import User
from app.models.actors import Agent
from app.models.properties import Property
from app.models.crm import CrmCustomer, Enquiry, Lead, LeadActivity, CrmFollowUp, SiteVisit
from app.models.transactions import Payment, Commission
from app.services.audit import log_audit, send_notification
from app.services.crm_demo_seed import seed_crm_demo_data, clear_crm_demo_data
from app.services.pdf_generator import build_simple_pdf

router = APIRouter(tags=["Executive Dashboard & Enterprise CRM"])

PIPELINE_STAGES = [
    "new",
    "contacted",
    "qualified",
    "property_shortlisted",
    "visit_scheduled",
    "negotiation",
    "converted",
    "lost",
    "not_interested",
    "on_hold",
]
ALL_VALID_STAGES = set(PIPELINE_STAGES) | {"interested", "site_visit_scheduled"}


def _get_agent_for_user(db: Session, user: User) -> Optional[Agent]:
    return db.scalar(select(Agent).where(Agent.user_id == user.id))


def _resolve_date_bounds(
    date_range: str,
    start_date: Optional[date],
    end_date: Optional[date],
) -> tuple[Optional[datetime], Optional[datetime], Optional[datetime], Optional[datetime]]:
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if start_date and end_date:
        cur_start = datetime(start_date.year, start_date.month, start_date.day, tzinfo=timezone.utc)
        cur_end = datetime(end_date.year, end_date.month, end_date.day, 23, 59, 59, tzinfo=timezone.utc)
        span = max((cur_end - cur_start).days, 1)
        return cur_start, cur_end, cur_start - timedelta(days=span), cur_start
    if date_range == "today":
        return today_start, now, today_start - timedelta(days=1), today_start
    if date_range == "this_week":
        cur_start = today_start - timedelta(days=today_start.weekday())
        return cur_start, now, cur_start - timedelta(days=7), cur_start
    if date_range == "this_month":
        cur_start = today_start.replace(day=1)
        prev_end = cur_start
        prev_start = (cur_start - timedelta(days=1)).replace(day=1)
        return cur_start, now, prev_start, prev_end
    if date_range == "prev_month":
        cur_end = today_start.replace(day=1)
        cur_start = (cur_end - timedelta(days=1)).replace(day=1)
        prev_end = cur_start
        prev_start = (cur_start - timedelta(days=1)).replace(day=1)
        return cur_start, cur_end, prev_start, prev_end
    if date_range == "current_year":
        cur_start = today_start.replace(month=1, day=1)
        prev_start = cur_start.replace(year=cur_start.year - 1)
        return cur_start, now, prev_start, cur_start
    # default "all": compare last 30 days vs previous 30 days for delta
    return None, None, now - timedelta(days=60), now - timedelta(days=30)


def _pct_delta(cur: float, prev: float) -> Optional[float]:
    if prev == 0:
        return None if cur == 0 else 100.0
    return round(((cur - prev) / prev) * 100.0, 1)


def _ensure_aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


# ==============================================================================
# 1. INTERACTIVE EXECUTIVE DASHBOARD
# ==============================================================================
@router.get("/executive/dashboard")
def get_executive_dashboard(
    date_range: str = Query(default="all", pattern="^(all|today|this_week|this_month|prev_month|current_year)$"),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    listing_type: Optional[str] = None,
    property_type: Optional[str] = None,
    location: Optional[str] = None,
    agent_id: Optional[int] = None,
    lead_status: Optional[str] = None,
    lead_source: Optional[str] = None,
    include_demo: bool = Query(default=False),
    current_user: User = Depends(require_roles(*CRM_ROLES, *STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    role = current_user.role.name if current_user.role else ""
    scoped_agent = _get_agent_for_user(db, current_user) if role == "agent" else None
    effective_agent_id = scoped_agent.id if scoped_agent else agent_id

    cur_start, cur_end, prev_start, prev_end = _resolve_date_bounds(date_range, start_date, end_date)
    now = datetime.now(timezone.utc)

    # --- Properties ---
    p_stmt = select(Property).where(Property.deleted_at.is_(None))
    if not include_demo:
        p_stmt = p_stmt.where(Property.is_demo.is_(False))
    if listing_type == "commercial":
        p_stmt = p_stmt.where(Property.category == "commercial")
    elif listing_type in ("buy", "rent"):
        p_stmt = p_stmt.where(Property.listing_type == listing_type)
    if property_type:
        p_stmt = p_stmt.where(Property.category == property_type)
    if location:
        p_stmt = p_stmt.where(Property.locality.ilike(f"%{location}%"))
    if effective_agent_id:
        p_stmt = p_stmt.where(Property.agent_id == effective_agent_id)
    all_props = db.scalars(p_stmt).all()

    def _in_range(dt: Optional[datetime], s: Optional[datetime], e: Optional[datetime]) -> bool:
        if s is None and e is None:
            return True
        adt = _ensure_aware(dt)
        if adt is None:
            return False
        if s and adt < s:
            return False
        if e and adt > e:
            return False
        return True

    props = [p for p in all_props if _in_range(p.created_at, cur_start, cur_end)]
    prev_props = [p for p in all_props if _in_range(p.created_at, prev_start, prev_end)]

    # --- Customers ---
    c_stmt = select(CrmCustomer)
    if not include_demo:
        c_stmt = c_stmt.where(CrmCustomer.is_demo.is_(False))
    if location:
        c_stmt = c_stmt.where(CrmCustomer.preferred_location.ilike(f"%{location}%"))
    if effective_agent_id:
        c_stmt = c_stmt.where(CrmCustomer.assigned_agent_id == effective_agent_id)
    all_customers = db.scalars(c_stmt).all()
    customers = [c for c in all_customers if _in_range(c.created_at, cur_start, cur_end)]
    prev_customers = [c for c in all_customers if _in_range(c.created_at, prev_start, prev_end)]

    # --- Leads ---
    l_stmt = select(Lead)
    if not include_demo:
        l_stmt = l_stmt.where(Lead.is_demo.is_(False))
    if effective_agent_id:
        l_stmt = l_stmt.where(Lead.assigned_agent_id == effective_agent_id)
    if lead_status:
        l_stmt = l_stmt.where(Lead.status == lead_status)
    if lead_source:
        l_stmt = l_stmt.where(Lead.source == lead_source)
    if location:
        l_stmt = l_stmt.where(Lead.preferred_location.ilike(f"%{location}%"))
    if listing_type in ("buy", "rent", "commercial"):
        l_stmt = l_stmt.where(Lead.listing_purpose == listing_type)
    if property_type:
        l_stmt = l_stmt.where(Lead.property_type == property_type)
    all_leads = db.scalars(l_stmt.order_by(Lead.created_at.desc())).all()
    leads = [l for l in all_leads if _in_range(l.created_at, cur_start, cur_end)]
    prev_leads = [l for l in all_leads if _in_range(l.created_at, prev_start, prev_end)]

    # --- Enquiries ---
    e_stmt = select(Enquiry)
    if not include_demo:
        e_stmt = e_stmt.where(Enquiry.is_demo.is_(False))
    if effective_agent_id:
        e_stmt = e_stmt.where(Enquiry.assigned_agent_id == effective_agent_id)
    all_enquiries = db.scalars(e_stmt.order_by(Enquiry.created_at.desc())).all()
    enquiries = [e for e in all_enquiries if _in_range(e.created_at, cur_start, cur_end)]
    prev_enquiries = [e for e in all_enquiries if _in_range(e.created_at, prev_start, prev_end)]

    # --- Follow-ups ---
    f_stmt = select(CrmFollowUp)
    if not include_demo:
        f_stmt = f_stmt.where(CrmFollowUp.is_demo.is_(False))
    if effective_agent_id:
        f_stmt = f_stmt.where(CrmFollowUp.assigned_agent_id == effective_agent_id)
    all_followups = db.scalars(f_stmt).all()

    # --- Visits ---
    v_stmt = select(SiteVisit)
    if not include_demo:
        v_stmt = v_stmt.where(SiteVisit.is_demo.is_(False))
    if effective_agent_id:
        v_stmt = v_stmt.where(SiteVisit.agent_id == effective_agent_id)
    all_visits = db.scalars(v_stmt).all()
    visits = [v for v in all_visits if _in_range(v.created_at, cur_start, cur_end)]

    # --- Agents & Finance ---
    agents = db.scalars(select(Agent)).all()
    payments = db.scalars(select(Payment).where(Payment.status == "paid")).all()
    commissions = db.scalars(select(Commission)).all()
    total_revenue_inr = sum(float(p.amount_inr or 0) for p in payments if _in_range(p.paid_at or p.created_at, cur_start, cur_end))
    prev_revenue_inr = sum(float(p.amount_inr or 0) for p in payments if _in_range(p.paid_at or p.created_at, prev_start, prev_end))
    commission_revenue_inr = sum(float(c.commission_amount_inr or 0) for c in commissions if _in_range(c.created_at, cur_start, cur_end))

    # --- 14 Executive KPIs ---
    total_properties = len(props)
    active_listings = sum(1 for p in props if p.status in ("published", "verified"))
    sold_properties = sum(1 for p in props if p.status == "sold")
    rented_properties = sum(1 for p in props if p.status == "rented")
    total_customers = len(customers)
    total_leads = len(leads)
    new_enquiries = sum(1 for e in enquiries if e.status == "new")
    qualified_leads = sum(1 for l in leads if l.status in ("qualified", "property_shortlisted", "visit_scheduled", "negotiation"))
    converted_customers = sum(1 for l in leads if l.status == "converted")
    pending_followups = sum(1 for f in all_followups if f.status in ("pending", "overdue", "rescheduled"))
    scheduled_visits = sum(1 for v in visits if v.status in ("requested", "confirmed", "rescheduled"))
    total_agents = len(agents)

    kpis = [
        {"key": "total_properties", "label": "Total Properties", "value": total_properties, "previous": len(prev_props), "change_pct": _pct_delta(total_properties, len(prev_props)), "href": "/dashboard?tab=properties"},
        {"key": "active_listings", "label": "Active Property Listings", "value": active_listings, "previous": sum(1 for p in prev_props if p.status == "published"), "change_pct": _pct_delta(active_listings, sum(1 for p in prev_props if p.status == "published")), "href": "/properties"},
        {"key": "sold_properties", "label": "Sold Properties", "value": sold_properties, "previous": sum(1 for p in prev_props if p.status == "sold"), "change_pct": _pct_delta(sold_properties, sum(1 for p in prev_props if p.status == "sold")), "href": "/dashboard?tab=properties"},
        {"key": "rented_properties", "label": "Rented Properties", "value": rented_properties, "previous": sum(1 for p in prev_props if p.status == "rented"), "change_pct": _pct_delta(rented_properties, sum(1 for p in prev_props if p.status == "rented")), "href": "/dashboard?tab=properties"},
        {"key": "total_customers", "label": "Total Customers", "value": total_customers, "previous": len(prev_customers), "change_pct": _pct_delta(total_customers, len(prev_customers)), "href": "/crm?section=customers"},
        {"key": "total_leads", "label": "Total Leads", "value": total_leads, "previous": len(prev_leads), "change_pct": _pct_delta(total_leads, len(prev_leads)), "href": "/crm?section=leads"},
        {"key": "new_enquiries", "label": "New Enquiries", "value": new_enquiries, "previous": sum(1 for e in prev_enquiries if e.status == "new"), "change_pct": _pct_delta(new_enquiries, sum(1 for e in prev_enquiries if e.status == "new")), "href": "/crm?section=enquiries"},
        {"key": "qualified_leads", "label": "Qualified Leads", "value": qualified_leads, "previous": sum(1 for l in prev_leads if l.status == "qualified"), "change_pct": _pct_delta(qualified_leads, sum(1 for l in prev_leads if l.status == "qualified")), "href": "/crm?section=pipeline"},
        {"key": "converted_customers", "label": "Converted Customers", "value": converted_customers, "previous": sum(1 for l in prev_leads if l.status == "converted"), "change_pct": _pct_delta(converted_customers, sum(1 for l in prev_leads if l.status == "converted")), "href": "/crm?section=pipeline"},
        {"key": "pending_followups", "label": "Pending Follow-ups", "value": pending_followups, "previous": 0, "change_pct": None, "href": "/crm?section=followups"},
        {"key": "scheduled_visits", "label": "Scheduled Property Visits", "value": scheduled_visits, "previous": 0, "change_pct": None, "href": "/crm?section=visits"},
        {"key": "total_agents", "label": "Total Agents", "value": total_agents, "previous": total_agents, "change_pct": 0.0, "href": "/crm?section=agents"},
        {"key": "revenue_inr", "label": "Revenue (INR)", "value": round(total_revenue_inr, 2), "previous": round(prev_revenue_inr, 2), "change_pct": _pct_delta(total_revenue_inr, prev_revenue_inr), "is_currency": True, "href": "/crm?section=reports"},
        {"key": "commission_revenue_inr", "label": "Commission Revenue", "value": round(commission_revenue_inr, 2), "previous": 0, "change_pct": None, "is_currency": True, "href": "/crm?section=reports"},
    ]

    # --- Property Analytics ---
    by_purpose = [
        {"name": "Buy", "value": sum(1 for p in props if p.listing_type == "buy" and p.category != "commercial")},
        {"name": "Rent", "value": sum(1 for p in props if p.listing_type == "rent" and p.category != "commercial")},
        {"name": "Commercial", "value": sum(1 for p in props if p.category == "commercial")},
    ]
    loc_counts: dict[str, int] = defaultdict(int)
    cat_counts: dict[str, int] = defaultdict(int)
    for p in props:
        loc_counts[p.locality or "Bengaluru"] += 1
        cat_counts[(p.category or "other").replace("_", " ").title()] += 1
    by_location = [{"name": k, "count": v} for k, v in sorted(loc_counts.items(), key=lambda x: -x[1])[:10]]
    by_category = [{"name": k, "count": v} for k, v in sorted(cat_counts.items(), key=lambda x: -x[1])]
    active_vs_inactive = [
        {"name": "Active", "value": active_listings},
        {"name": "Inactive / Pending", "value": max(total_properties - active_listings, 0)},
    ]

    # --- CRM Analytics ---
    leads_by_day: dict[str, int] = defaultdict(int)
    enq_by_day: dict[str, int] = defaultdict(int)
    leads_by_source: dict[str, int] = defaultdict(int)
    leads_by_status: dict[str, int] = defaultdict(int)
    for l in leads:
        dkey = (l.created_at or now).strftime("%Y-%m-%d")
        leads_by_day[dkey] += 1
        leads_by_source[l.source or "website"] += 1
        leads_by_status[l.status or "new"] += 1
    for e in enquiries:
        enq_by_day[(e.created_at or now).strftime("%Y-%m-%d")] += 1

    completed_fu = sum(1 for f in all_followups if f.status == "completed")
    followup_completion_rate = round((completed_fu / len(all_followups)) * 100.0, 1) if all_followups else 0.0
    conversion_rate = round((converted_customers / total_leads) * 100.0, 1) if total_leads else 0.0

    # --- Business Analytics (Agent Performance & Monthly Trends) ---
    agent_perf = []
    for ag in agents:
        ag_leads = [l for l in leads if l.assigned_agent_id == ag.id]
        ag_conv = sum(1 for l in ag_leads if l.status == "converted")
        ag_visits = sum(1 for v in visits if v.agent_id == ag.id and v.status == "completed")
        ag_fu = sum(1 for f in all_followups if f.assigned_agent_id == ag.id and f.status in ("pending", "overdue"))
        agent_perf.append({
            "agent_id": ag.id,
            "name": ag.user.full_name if ag.user else f"Agent #{ag.id}",
            "total_leads": len(ag_leads),
            "converted": ag_conv,
            "conversion_pct": round((ag_conv / len(ag_leads)) * 100.0, 1) if ag_leads else 0.0,
            "pending_followups": ag_fu,
            "completed_visits": ag_visits,
        })
    agent_perf.sort(key=lambda x: (-x["converted"], -x["total_leads"]))

    monthly_biz: dict[str, dict] = defaultdict(lambda: {"month": "", "sales": 0, "rentals": 0, "revenue_inr": 0.0, "enquiries": 0})
    for p in props:
        m = (p.created_at or now).strftime("%Y-%m")
        monthly_biz[m]["month"] = m
        if p.status == "sold":
            monthly_biz[m]["sales"] += 1
        elif p.status == "rented":
            monthly_biz[m]["rentals"] += 1
    for pay in payments:
        m = (pay.paid_at or pay.created_at or now).strftime("%Y-%m")
        monthly_biz[m]["month"] = m
        monthly_biz[m]["revenue_inr"] += float(pay.amount_inr or 0)
    for e in enquiries:
        m = (e.created_at or now).strftime("%Y-%m")
        monthly_biz[m]["month"] = m
        monthly_biz[m]["enquiries"] += 1

    # --- Recent Activities Feed ---
    recent_activities = []
    for e in enquiries[:5]:
        recent_activities.append({
            "type": "enquiry",
            "title": f"New enquiry from {e.name}",
            "subtitle": e.property.title if e.property else "General Bengaluru Enquiry",
            "timestamp": e.created_at,
            "href": "/crm?section=enquiries",
        })
    for l in leads[:5]:
        recent_activities.append({
            "type": "lead",
            "title": f"Lead {l.lead_code or f'#{l.id}'} ({l.customer_name}) — {l.status.replace('_', ' ')}",
            "subtitle": f"{l.preferred_location or 'Bengaluru'} • {l.source}",
            "timestamp": l.updated_at or l.created_at,
            "href": "/crm?section=leads",
        })
    for v in visits[:4]:
        recent_activities.append({
            "type": "visit",
            "title": f"Visit {v.status}: {v.visitor_name} on {v.visit_date} ({v.time_slot})",
            "subtitle": v.property.title if v.property else f"Property #{v.property_id}",
            "timestamp": v.created_at,
            "href": "/crm?section=visits",
        })
    recent_activities.sort(key=lambda x: _ensure_aware(x["timestamp"]) or now, reverse=True)

    # --- Management Alerts ---
    alerts = []
    high_no_fu = [l for l in leads if l.priority in ("high", "urgent") and l.status == "new" and not l.last_contacted_at]
    if high_no_fu:
        alerts.append({"severity": "high", "code": "high_priority_leads", "title": f"{len(high_no_fu)} High-Priority Lead(s) Without Follow-up", "href": "/crm?section=leads"})
    if new_enquiries:
        alerts.append({"severity": "medium", "code": "unanswered_enquiries", "title": f"{new_enquiries} Unanswered Customer Enquir{'y' if new_enquiries == 1 else 'ies'}", "href": "/crm?section=enquiries"})
    overdue_fu = [f for f in all_followups if f.status == "overdue" or (f.status == "pending" and (_ensure_aware(f.scheduled_at) or now) < now)]
    if overdue_fu:
        alerts.append({"severity": "high", "code": "overdue_followups", "title": f"{len(overdue_fu)} Overdue Follow-up Task(s)", "href": "/crm?section=followups"})
    upcoming_visits = [v for v in all_visits if v.status in ("requested", "confirmed") and v.visit_date >= date.today()]
    if upcoming_visits:
        alerts.append({"severity": "info", "code": "upcoming_visits", "title": f"{len(upcoming_visits)} Upcoming Property Visit(s)", "href": "/crm?section=visits"})
    pending_prop_approvals = sum(1 for p in props if p.status == "pending_approval")
    if pending_prop_approvals:
        alerts.append({"severity": "medium", "code": "pending_approvals", "title": f"{pending_prop_approvals} Propert{'y' if pending_prop_approvals == 1 else 'ies'} Pending Approval", "href": "/dashboard?tab=posting_mgmt"})
    unverified_props = sum(1 for p in props if not p.is_verified)
    if unverified_props:
        alerts.append({"severity": "info", "code": "unverified_props", "title": f"{unverified_props} Unverified Property Listing(s)", "href": "/dashboard?tab=properties"})

    demo_counts = {
        "customers": db.scalar(select(func.count(CrmCustomer.id)).where(CrmCustomer.is_demo.is_(True))) or 0,
        "leads": db.scalar(select(func.count(Lead.id)).where(Lead.is_demo.is_(True))) or 0,
        "enquiries": db.scalar(select(func.count(Enquiry.id)).where(Enquiry.is_demo.is_(True))) or 0,
        "followups": db.scalar(select(func.count(CrmFollowUp.id)).where(CrmFollowUp.is_demo.is_(True))) or 0,
        "visits": db.scalar(select(func.count(SiteVisit.id)).where(SiteVisit.is_demo.is_(True))) or 0,
    }

    return {
        "include_demo": include_demo,
        "demo_available": demo_counts,
        "filters": {
            "date_range": date_range,
            "listing_type": listing_type,
            "property_type": property_type,
            "location": location,
            "agent_id": effective_agent_id,
            "lead_status": lead_status,
            "lead_source": lead_source,
        },
        "kpis": kpis,
        "summary_rates": {
            "lead_conversion_rate_pct": conversion_rate,
            "followup_completion_rate_pct": followup_completion_rate,
        },
        "property_analytics": {
            "by_purpose": by_purpose,
            "by_location": by_location,
            "by_category": by_category,
            "active_vs_inactive": active_vs_inactive,
        },
        "crm_analytics": {
            "leads_over_time": [{"date": k, "leads": v, "enquiries": enq_by_day.get(k, 0)} for k, v in sorted(leads_by_day.items())[-14:]],
            "leads_by_source": [{"name": k.replace("_", " ").title(), "key": k, "value": v} for k, v in sorted(leads_by_source.items(), key=lambda x: -x[1])],
            "leads_by_status": [{"name": s.replace("_", " ").title(), "key": s, "value": leads_by_status.get(s, 0)} for s in PIPELINE_STAGES],
        },
        "business_analytics": {
            "monthly_trends": [v for _, v in sorted(monthly_biz.items())[-12:]],
            "agent_performance": agent_perf[:10],
            "top_locations": by_location[:8],
        },
        "recent_activities": recent_activities[:12],
        "alerts": alerts,
    }


# ==============================================================================
# 2. DEMO DATA SEED & CLEAR (ADMIN ONLY)
# ==============================================================================
@router.post("/crm/demo-data/seed")
def admin_seed_crm_demo(
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    res = seed_crm_demo_data(db)
    log_audit(db, user_id=current_user.id, action="crm.demo_seed", entity_type="crm", details=str(res["totals_demo"]))
    db.commit()
    return res


@router.delete("/crm/demo-data/clear")
def admin_clear_crm_demo(
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    res = clear_crm_demo_data(db)
    log_audit(db, user_id=current_user.id, action="crm.demo_clear", entity_type="crm", details=str(res["deleted"]))
    db.commit()
    return res


# ==============================================================================
# 3. CUSTOMER MANAGEMENT (UNIFIED, DEDUPLICATED)
# ==============================================================================
class CustomerCreatePayload(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    phone: str = Field(min_length=7, max_length=25)
    email: Optional[str] = Field(default=None, max_length=255)
    customer_type: str = Field(default="buyer", pattern="^(buyer|seller|tenant|landlord|investor|general)$")
    property_interest: Optional[str] = Field(default="buy", pattern="^(buy|rent|commercial)$")
    preferred_location: Optional[str] = Field(default="Bengaluru", max_length=120)
    budget_min_inr: Optional[float] = Field(default=None, ge=0)
    budget_max_inr: Optional[float] = Field(default=None, ge=0)
    assigned_agent_id: Optional[int] = None
    notes: Optional[str] = None


class CustomerUpdatePayload(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    email: Optional[str] = Field(default=None, max_length=255)
    customer_type: Optional[str] = Field(default=None, pattern="^(buyer|seller|tenant|landlord|investor|general)$")
    property_interest: Optional[str] = Field(default=None, pattern="^(buy|rent|commercial)$")
    preferred_location: Optional[str] = Field(default=None, max_length=120)
    budget_min_inr: Optional[float] = Field(default=None, ge=0)
    budget_max_inr: Optional[float] = Field(default=None, ge=0)
    assigned_agent_id: Optional[int] = None
    status: Optional[str] = Field(default=None, pattern="^(active|inactive|converted|archived)$")
    notes: Optional[str] = None


def _serialize_customer(c: CrmCustomer) -> dict:
    return {
        "id": c.id,
        "customer_code": c.customer_code,
        "user_id": c.user_id,
        "full_name": c.full_name,
        "email": c.email,
        "phone": c.phone,
        "customer_type": c.customer_type,
        "property_interest": c.property_interest,
        "preferred_location": c.preferred_location,
        "budget_min_inr": float(c.budget_min_inr) if c.budget_min_inr is not None else None,
        "budget_max_inr": float(c.budget_max_inr) if c.budget_max_inr is not None else None,
        "assigned_agent_id": c.assigned_agent_id,
        "assigned_agent_name": c.assigned_agent.user.full_name if (c.assigned_agent and c.assigned_agent.user) else None,
        "status": c.status,
        "notes": c.notes,
        "is_demo": c.is_demo,
        "created_at": c.created_at,
    }


@router.get("/crm/customers")
def list_crm_customers(
    customer_type: Optional[str] = None,
    status_filter: Optional[str] = None,
    q: Optional[str] = None,
    include_demo: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(require_roles(*CRM_ROLES, *STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    stmt = select(CrmCustomer)
    if not include_demo:
        stmt = stmt.where(CrmCustomer.is_demo.is_(False))
    if current_user.role and current_user.role.name == "agent":
        ag = _get_agent_for_user(db, current_user)
        if not ag:
            return {"items": [], "total": 0, "page": page}
        stmt = stmt.where(CrmCustomer.assigned_agent_id == ag.id)
    if customer_type:
        stmt = stmt.where(CrmCustomer.customer_type == customer_type)
    if status_filter:
        stmt = stmt.where(CrmCustomer.status == status_filter)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                CrmCustomer.full_name.ilike(like),
                CrmCustomer.phone.ilike(like),
                CrmCustomer.email.ilike(like),
                CrmCustomer.preferred_location.ilike(like),
            )
        )
    all_rows = db.scalars(stmt.order_by(CrmCustomer.created_at.desc())).all()
    total = len(all_rows)
    sliced = all_rows[(page - 1) * page_size : page * page_size]
    return {"items": [_serialize_customer(c) for c in sliced], "total": total, "page": page}


@router.post("/crm/customers", status_code=status.HTTP_201_CREATED)
def create_crm_customer(
    payload: CustomerCreatePayload,
    current_user: User = Depends(require_roles(*CRM_ROLES, *STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    norm_phone = normalize_phone(payload.phone, "+91") or payload.phone.strip()
    norm_email = payload.email.strip().lower() if payload.email else None

    existing = db.scalar(
        select(CrmCustomer).where(
            or_(
                CrmCustomer.normalized_phone == norm_phone,
                and_(CrmCustomer.normalized_email.is_not(None), CrmCustomer.normalized_email == norm_email) if norm_email else False,
            )
        )
    )
    if existing:
        # Preserve single customer profile; update missing fields without duplicating
        if payload.notes:
            existing.notes = f"{existing.notes or ''}\n{payload.notes}".strip()
        db.commit()
        db.refresh(existing)
        return {**_serialize_customer(existing), "deduplicated": True}

    assigned_id = payload.assigned_agent_id
    if not assigned_id and current_user.role and current_user.role.name == "agent":
        ag = _get_agent_for_user(db, current_user)
        assigned_id = ag.id if ag else None

    cust = CrmCustomer(
        customer_code=f"IHP-CUST-{uuid.uuid4().hex[:6].upper()}",
        assigned_agent_id=assigned_id,
        full_name=payload.full_name.strip(),
        email=norm_email,
        phone=payload.phone.strip(),
        normalized_phone=norm_phone,
        normalized_email=norm_email,
        customer_type=payload.customer_type,
        property_interest=payload.property_interest,
        preferred_location=payload.preferred_location,
        budget_min_inr=payload.budget_min_inr,
        budget_max_inr=payload.budget_max_inr,
        notes=payload.notes,
        is_demo=False,
    )
    db.add(cust)
    db.commit()
    db.refresh(cust)
    return {**_serialize_customer(cust), "deduplicated": False}


@router.get("/crm/customers/{customer_id}")
def get_crm_customer_profile(
    customer_id: int,
    current_user: User = Depends(require_roles(*CRM_ROLES, *STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    cust = db.get(CrmCustomer, customer_id)
    if not cust:
        raise HTTPException(status_code=404, detail="Customer not found.")
    if current_user.role and current_user.role.name == "agent":
        ag = _get_agent_for_user(db, current_user)
        if not ag or cust.assigned_agent_id != ag.id:
            raise HTTPException(status_code=403, detail="Not authorized to access this customer profile.")
    enqs = db.scalars(select(Enquiry).where(Enquiry.customer_id == cust.id).order_by(Enquiry.created_at.desc())).all()
    leads = db.scalars(select(Lead).where(Lead.customer_id == cust.id).order_by(Lead.created_at.desc())).all()
    fus = db.scalars(select(CrmFollowUp).where(CrmFollowUp.customer_id == cust.id).order_by(CrmFollowUp.scheduled_at.desc())).all()
    visits = db.scalars(select(SiteVisit).where(SiteVisit.customer_id == cust.id).order_by(SiteVisit.visit_date.desc())).all()
    return {
        "customer": _serialize_customer(cust),
        "enquiries": [{"id": e.id, "property_id": e.property_id, "property_title": e.property.title if e.property else "General", "message": e.message, "status": e.status, "created_at": e.created_at} for e in enqs],
        "leads": [{"id": l.id, "lead_code": l.lead_code, "status": l.status, "priority": l.priority, "source": l.source, "preferred_location": l.preferred_location, "created_at": l.created_at} for l in leads],
        "followups": [{"id": f.id, "followup_code": f.followup_code, "scheduled_at": f.scheduled_at, "contact_method": f.contact_method, "status": f.status, "notes": f.notes, "outcome": f.outcome} for f in fus],
        "visits": [{"id": v.id, "property_id": v.property_id, "property_title": v.property.title if v.property else "", "visit_date": str(v.visit_date), "time_slot": v.time_slot, "status": v.status} for v in visits],
    }


@router.put("/crm/customers/{customer_id}")
def update_crm_customer(
    customer_id: int,
    payload: CustomerUpdatePayload,
    current_user: User = Depends(require_roles(*CRM_ROLES, *STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    cust = db.get(CrmCustomer, customer_id)
    if not cust:
        raise HTTPException(status_code=404, detail="Customer not found.")
    if current_user.role and current_user.role.name == "agent":
        ag = _get_agent_for_user(db, current_user)
        if not ag or cust.assigned_agent_id != ag.id:
            raise HTTPException(status_code=403, detail="Not authorized to edit this customer.")
    for fld in ("full_name", "email", "customer_type", "property_interest", "preferred_location", "budget_min_inr", "budget_max_inr", "assigned_agent_id", "status", "notes"):
        val = getattr(payload, fld)
        if val is not None:
            setattr(cust, fld, val)
            if fld == "email":
                cust.normalized_email = val.strip().lower()
    db.commit()
    db.refresh(cust)
    return _serialize_customer(cust)


# ==============================================================================
# 4. PIPELINE LEADS V2 (FULL 10 STAGES + PAGINATION + ASSIGNMENT)
# ==============================================================================
class LeadPipelineMovePayload(BaseModel):
    status: str
    assigned_agent_id: Optional[int] = None
    priority: Optional[str] = Field(default=None, pattern="^(low|medium|high|urgent)$")
    notes: Optional[str] = None
    lost_reason: Optional[str] = None


@router.get("/crm/leads/v2")
def list_crm_leads_v2(
    status_filter: Optional[str] = None,
    source: Optional[str] = None,
    priority: Optional[str] = None,
    location: Optional[str] = None,
    agent_id: Optional[int] = None,
    q: Optional[str] = None,
    include_demo: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=200),
    current_user: User = Depends(require_roles(*CRM_ROLES, *STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    stmt = select(Lead)
    if not include_demo:
        stmt = stmt.where(Lead.is_demo.is_(False))
    if current_user.role and current_user.role.name == "agent":
        ag = _get_agent_for_user(db, current_user)
        if not ag:
            return {"items": [], "total": 0, "page": page}
        stmt = stmt.where(Lead.assigned_agent_id == ag.id)
    elif agent_id:
        stmt = stmt.where(Lead.assigned_agent_id == agent_id)
    if status_filter:
        stmt = stmt.where(Lead.status == status_filter)
    if source:
        stmt = stmt.where(Lead.source == source)
    if priority:
        stmt = stmt.where(Lead.priority == priority)
    if location:
        stmt = stmt.where(Lead.preferred_location.ilike(f"%{location}%"))
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Lead.customer_name.ilike(like), Lead.customer_phone.ilike(like), Lead.preferred_location.ilike(like)))

    rows = db.scalars(stmt.order_by(Lead.created_at.desc())).all()
    total = len(rows)
    sliced = rows[(page - 1) * page_size : page * page_size]
    return {
        "items": [
            {
                "id": l.id,
                "lead_code": l.lead_code or f"IHP-LD-{l.id:04d}",
                "customer_id": l.customer_id,
                "property_id": l.property_id,
                "property_title": l.property.title if l.property else None,
                "assigned_agent_id": l.assigned_agent_id,
                "assigned_agent_name": l.assigned_agent.user.full_name if (l.assigned_agent and l.assigned_agent.user) else None,
                "customer_name": l.customer_name,
                "customer_email": l.customer_email,
                "customer_phone": l.customer_phone,
                "customer_type": l.customer_type,
                "listing_purpose": l.listing_purpose,
                "property_type": l.property_type,
                "preferred_location": l.preferred_location or l.preferred_city or "Bengaluru",
                "source": l.source,
                "status": l.status,
                "priority": l.priority,
                "budget_inr": float(l.budget_inr) if l.budget_inr else None,
                "budget_max_inr": float(l.budget_max_inr) if l.budget_max_inr else None,
                "last_contacted_at": l.last_contacted_at,
                "next_followup_at": l.next_followup_at,
                "notes": l.notes,
                "is_demo": l.is_demo,
                "activities": [{"id": a.id, "activity_type": a.activity_type, "content": a.content, "created_at": a.created_at} for a in l.activities[:8]],
                "created_at": l.created_at,
            }
            for l in sliced
        ],
        "total": total,
        "page": page,
    }


@router.put("/crm/leads/{lead_id}/pipeline")
def move_lead_pipeline_stage(
    lead_id: int,
    payload: LeadPipelineMovePayload,
    current_user: User = Depends(require_roles(*CRM_ROLES, *STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    lead = db.get(Lead, lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    if current_user.role and current_user.role.name == "agent":
        ag = _get_agent_for_user(db, current_user)
        if not ag or lead.assigned_agent_id != ag.id:
            raise HTTPException(status_code=403, detail="Agents can only move leads assigned to them.")
    if payload.status not in ALL_VALID_STAGES:
        raise HTTPException(status_code=400, detail=f"Invalid lead status '{payload.status}'.")

    old_status = lead.status
    if payload.status != old_status:
        lead.status = payload.status
        if payload.status != "new":
            lead.last_contacted_at = datetime.now(timezone.utc)
        db.add(
            LeadActivity(
                lead_id=lead.id,
                actor_user_id=current_user.id,
                activity_type="status_change",
                content=f"Pipeline moved: {old_status} → {payload.status}" + (f" ({payload.notes})" if payload.notes else ""),
            )
        )
        if payload.status == "converted" and lead.customer_id:
            cust = db.get(CrmCustomer, lead.customer_id)
            if cust:
                cust.status = "converted"

    if payload.assigned_agent_id is not None and payload.assigned_agent_id != lead.assigned_agent_id:
        ag = db.get(Agent, payload.assigned_agent_id)
        if not ag:
            raise HTTPException(status_code=404, detail="Assigned agent not found.")
        lead.assigned_agent_id = ag.id
        db.add(
            LeadActivity(
                lead_id=lead.id,
                actor_user_id=current_user.id,
                activity_type="assignment",
                content=f"Lead assigned to {ag.user.full_name if ag.user else f'Agent #{ag.id}'}",
            )
        )
        if ag.user_id:
            send_notification(
                db,
                user_id=ag.user_id,
                event_type="lead_assigned",
                title=f"New Lead Assigned: {lead.customer_name}",
                message=f"Lead {lead.lead_code or lead.id} ({lead.preferred_location or 'Bengaluru'}) assigned to you.",
                action_url="/crm?section=leads",
            )

    if payload.priority:
        lead.priority = payload.priority
    if payload.notes:
        lead.notes = payload.notes
    if payload.lost_reason:
        lead.lost_reason = payload.lost_reason

    log_audit(db, user_id=current_user.id, action="crm.lead_pipeline_move", entity_type="lead", entity_id=lead.id, details=f"{old_status}->{lead.status}")
    db.commit()
    db.refresh(lead)
    return {"id": lead.id, "status": lead.status, "assigned_agent_id": lead.assigned_agent_id, "priority": lead.priority}


# ==============================================================================
# 5. AGENT MANAGEMENT & PERFORMANCE
# ==============================================================================
@router.get("/crm/agents")
def list_crm_agents_performance(
    include_demo: bool = Query(default=False),
    current_user: User = Depends(require_roles(*CRM_ROLES, *STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    agents = db.scalars(select(Agent)).all()
    l_stmt = select(Lead)
    f_stmt = select(CrmFollowUp)
    v_stmt = select(SiteVisit)
    if not include_demo:
        l_stmt = l_stmt.where(Lead.is_demo.is_(False))
        f_stmt = f_stmt.where(CrmFollowUp.is_demo.is_(False))
        v_stmt = v_stmt.where(SiteVisit.is_demo.is_(False))
    leads = db.scalars(l_stmt).all()
    fus = db.scalars(f_stmt).all()
    visits = db.scalars(v_stmt).all()

    out = []
    for ag in agents:
        ag_leads = [l for l in leads if l.assigned_agent_id == ag.id]
        converted = sum(1 for l in ag_leads if l.status == "converted")
        out.append({
            "id": ag.id,
            "user_id": ag.user_id,
            "agent_code": ag.agent_code or f"IHP-AGT-{ag.id:04d}",
            "full_name": ag.user.full_name if ag.user else f"Agent #{ag.id}",
            "phone": ag.user.phone if ag.user else "",
            "email": ag.user.email if ag.user else "",
            "specialization": ag.specializations,
            "is_active": ag.user.is_active if ag.user else True,
            "is_verified": ag.is_verified,
            "metrics": {
                "total_assigned_leads": len(ag_leads),
                "new_leads": sum(1 for l in ag_leads if l.status == "new"),
                "contacted_leads": sum(1 for l in ag_leads if l.status == "contacted"),
                "qualified_leads": sum(1 for l in ag_leads if l.status in ("qualified", "property_shortlisted", "visit_scheduled", "negotiation")),
                "converted_leads": converted,
                "lost_leads": sum(1 for l in ag_leads if l.status in ("lost", "not_interested")),
                "conversion_pct": round((converted / len(ag_leads)) * 100.0, 1) if ag_leads else 0.0,
                "pending_followups": sum(1 for f in fus if f.assigned_agent_id == ag.id and f.status in ("pending", "overdue")),
                "completed_visits": sum(1 for v in visits if v.agent_id == ag.id and v.status == "completed"),
            },
        })
    return out


class AgentStatusPayload(BaseModel):
    is_active: bool


@router.patch("/crm/agents/{agent_id}/status")
def toggle_agent_active_status(
    agent_id: int,
    payload: AgentStatusPayload,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    ag = db.get(Agent, agent_id)
    if not ag or not ag.user:
        raise HTTPException(status_code=404, detail="Agent not found.")
    ag.user.is_active = payload.is_active
    log_audit(db, user_id=current_user.id, action="crm.agent_status", entity_type="agent", entity_id=ag.id, details=f"is_active={payload.is_active}")
    db.commit()
    return {"id": ag.id, "is_active": ag.user.is_active}


# ==============================================================================
# 6. FOLLOW-UP MANAGEMENT
# ==============================================================================
class FollowUpCreatePayload(BaseModel):
    lead_id: int
    scheduled_at: datetime
    contact_method: str = Field(default="phone", pattern="^(phone|whatsapp|email|in_person)$")
    notes: str = Field(min_length=2, max_length=1000)
    assigned_agent_id: Optional[int] = None


class FollowUpUpdatePayload(BaseModel):
    status: Optional[str] = Field(default=None, pattern="^(pending|completed|overdue|rescheduled|cancelled)$")
    scheduled_at: Optional[datetime] = None
    outcome: Optional[str] = None
    notes: Optional[str] = None
    next_followup_at: Optional[datetime] = None


@router.get("/crm/followups")
def list_crm_followups(
    status_filter: Optional[str] = None,
    include_demo: bool = Query(default=False),
    current_user: User = Depends(require_roles(*CRM_ROLES, *STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    stmt = select(CrmFollowUp)
    if not include_demo:
        stmt = stmt.where(CrmFollowUp.is_demo.is_(False))
    if current_user.role and current_user.role.name == "agent":
        ag = _get_agent_for_user(db, current_user)
        if not ag:
            return []
        stmt = stmt.where(CrmFollowUp.assigned_agent_id == ag.id)
    if status_filter:
        stmt = stmt.where(CrmFollowUp.status == status_filter)
    rows = db.scalars(stmt.order_by(CrmFollowUp.scheduled_at.asc())).all()
    now = datetime.now(timezone.utc)
    return [
        {
            "id": f.id,
            "followup_code": f.followup_code,
            "lead_id": f.lead_id,
            "customer_id": f.customer_id,
            "customer_name": f.lead.customer_name if f.lead else (f.customer.full_name if f.customer else ""),
            "customer_phone": f.lead.customer_phone if f.lead else "",
            "assigned_agent_id": f.assigned_agent_id,
            "assigned_agent_name": f.assigned_agent.user.full_name if (f.assigned_agent and f.assigned_agent.user) else None,
            "scheduled_at": f.scheduled_at,
            "contact_method": f.contact_method,
            "notes": f.notes,
            "outcome": f.outcome,
            "next_followup_at": f.next_followup_at,
            "status": "overdue" if (f.status == "pending" and (_ensure_aware(f.scheduled_at) or now) < now) else f.status,
            "is_demo": f.is_demo,
        }
        for f in rows
    ]


@router.post("/crm/followups", status_code=status.HTTP_201_CREATED)
def create_crm_followup(
    payload: FollowUpCreatePayload,
    current_user: User = Depends(require_roles(*CRM_ROLES, *STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    lead = db.get(Lead, payload.lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found.")
    assigned_id = payload.assigned_agent_id or lead.assigned_agent_id
    if current_user.role and current_user.role.name == "agent":
        ag = _get_agent_for_user(db, current_user)
        if not ag or (lead.assigned_agent_id and lead.assigned_agent_id != ag.id):
            raise HTTPException(status_code=403, detail="Not authorized to create follow-up for this lead.")
        assigned_id = ag.id

    fu = CrmFollowUp(
        followup_code=f"IHP-FU-{uuid.uuid4().hex[:6].upper()}",
        lead_id=lead.id,
        customer_id=lead.customer_id,
        assigned_agent_id=assigned_id,
        created_by_user_id=current_user.id,
        scheduled_at=payload.scheduled_at,
        contact_method=payload.contact_method,
        notes=payload.notes.strip(),
        status="pending",
        is_demo=False,
    )
    lead.next_followup_at = payload.scheduled_at
    db.add(fu)
    db.add(LeadActivity(lead_id=lead.id, actor_user_id=current_user.id, activity_type="followup", content=f"Follow-up scheduled ({payload.contact_method}): {payload.notes[:120]}"))
    db.commit()
    db.refresh(fu)
    return {"id": fu.id, "followup_code": fu.followup_code, "status": fu.status, "scheduled_at": fu.scheduled_at}


@router.patch("/crm/followups/{followup_id}")
def update_crm_followup(
    followup_id: int,
    payload: FollowUpUpdatePayload,
    current_user: User = Depends(require_roles(*CRM_ROLES, *STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    fu = db.get(CrmFollowUp, followup_id)
    if not fu:
        raise HTTPException(status_code=404, detail="Follow-up not found.")
    if current_user.role and current_user.role.name == "agent":
        ag = _get_agent_for_user(db, current_user)
        if not ag or fu.assigned_agent_id != ag.id:
            raise HTTPException(status_code=403, detail="Not authorized to update this follow-up.")
    if payload.status:
        fu.status = payload.status
        if payload.status == "completed":
            fu.completed_at = datetime.now(timezone.utc)
            if fu.lead:
                fu.lead.last_contacted_at = fu.completed_at
    if payload.scheduled_at:
        fu.scheduled_at = payload.scheduled_at
    if payload.outcome is not None:
        fu.outcome = payload.outcome
    if payload.notes is not None:
        fu.notes = payload.notes
    if payload.next_followup_at is not None:
        fu.next_followup_at = payload.next_followup_at
        if fu.lead:
            fu.lead.next_followup_at = payload.next_followup_at
    db.add(LeadActivity(lead_id=fu.lead_id, actor_user_id=current_user.id, activity_type="followup", content=f"Follow-up {fu.followup_code} updated to {fu.status}" + (f": {fu.outcome}" if fu.outcome else "")))
    db.commit()
    return {"id": fu.id, "followup_code": fu.followup_code, "status": fu.status, "outcome": fu.outcome}


# ==============================================================================
# 7. APPOINTMENTS / PROPERTY VISITS (WITH AGENT + PROPERTY CONFLICT PROTECTION)
# ==============================================================================
class AppointmentCreatePayload(BaseModel):
    property_id: int
    customer_id: Optional[int] = None
    lead_id: Optional[int] = None
    agent_id: Optional[int] = None
    visitor_name: str = Field(min_length=2, max_length=150)
    visitor_email: str = Field(default="visitor@indianhomes.in", max_length=255)
    visitor_phone: str = Field(min_length=7, max_length=25)
    visit_date: date
    time_slot: str = Field(min_length=3, max_length=40)
    notes: Optional[str] = None


@router.post("/crm/appointments", status_code=status.HTTP_201_CREATED)
def schedule_crm_appointment(
    payload: AppointmentCreatePayload,
    current_user: User = Depends(require_roles(*CRM_ROLES, *STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    prop = db.scalar(select(Property).where(Property.id == payload.property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found.")
    assigned_agent = payload.agent_id or prop.agent_id
    if current_user.role and current_user.role.name == "agent":
        ag = _get_agent_for_user(db, current_user)
        assigned_agent = ag.id if ag else assigned_agent

    # Conflict check: same property OR same agent in overlapping active slot
    conflict_clauses = [
        and_(SiteVisit.property_id == prop.id, SiteVisit.visit_date == payload.visit_date, SiteVisit.time_slot == payload.time_slot)
    ]
    if assigned_agent:
        conflict_clauses.append(
            and_(SiteVisit.agent_id == assigned_agent, SiteVisit.visit_date == payload.visit_date, SiteVisit.time_slot == payload.time_slot)
        )
    conflict = db.scalar(
        select(SiteVisit).where(
            SiteVisit.status.in_(["requested", "confirmed", "rescheduled"]),
            or_(*conflict_clauses),
        )
    )
    if conflict:
        raise HTTPException(status_code=409, detail=f"Visit slot {payload.time_slot} on {payload.visit_date} conflicts with an existing appointment for this property or agent.")

    v = SiteVisit(
        property_id=prop.id,
        customer_id=payload.customer_id,
        lead_id=payload.lead_id,
        agent_id=assigned_agent,
        visitor_name=payload.visitor_name.strip(),
        visitor_email=payload.visitor_email.strip().lower(),
        visitor_phone=payload.visitor_phone.strip(),
        visit_date=payload.visit_date,
        time_slot=payload.time_slot,
        status="confirmed",
        notes=payload.notes,
        is_demo=False,
    )
    db.add(v)
    if payload.lead_id:
        lead = db.get(Lead, payload.lead_id)
        if lead:
            lead.status = "visit_scheduled"
            db.add(LeadActivity(lead_id=lead.id, actor_user_id=current_user.id, activity_type="visit", content=f"Property visit scheduled for {prop.title} on {payload.visit_date} ({payload.time_slot})"))
    db.commit()
    db.refresh(v)
    return {"id": v.id, "property_id": v.property_id, "visit_date": str(v.visit_date), "time_slot": v.time_slot, "status": v.status}


# ==============================================================================
# 8. CRM REPORTS & CSV / PDF EXPORTS
# ==============================================================================
def _build_report_rows(db: Session, report_type: str, include_demo: bool) -> tuple[str, list[str], list[list[str]]]:
    if report_type == "agent_performance":
        agents = db.scalars(select(Agent)).all()
        l_stmt = select(Lead) if include_demo else select(Lead).where(Lead.is_demo.is_(False))
        leads = db.scalars(l_stmt).all()
        headers = ["Agent Code", "Agent Name", "Total Leads", "Qualified", "Converted", "Conversion %"]
        rows = []
        for ag in agents:
            al = [l for l in leads if l.assigned_agent_id == ag.id]
            conv = sum(1 for l in al if l.status == "converted")
            qual = sum(1 for l in al if l.status in ("qualified", "property_shortlisted", "visit_scheduled", "negotiation"))
            pct = f"{round((conv / len(al)) * 100.0, 1)}%" if al else "0.0%"
            rows.append([ag.agent_code or f"AGT-{ag.id}", ag.user.full_name if ag.user else f"Agent #{ag.id}", str(len(al)), str(qual), str(conv), pct])
        return "Agent Performance Report", headers, rows

    if report_type == "customer_acquisition":
        c_stmt = select(CrmCustomer) if include_demo else select(CrmCustomer).where(CrmCustomer.is_demo.is_(False))
        custs = db.scalars(c_stmt.order_by(CrmCustomer.created_at.desc())).all()
        headers = ["Customer Code", "Name", "Phone", "Type", "Preferred Location", "Status"]
        rows = [[c.customer_code, c.full_name, c.phone, c.customer_type, c.preferred_location or "Bengaluru", c.status] for c in custs]
        return "Customer Acquisition Report", headers, rows

    if report_type == "followups":
        f_stmt = select(CrmFollowUp) if include_demo else select(CrmFollowUp).where(CrmFollowUp.is_demo.is_(False))
        fus = db.scalars(f_stmt.order_by(CrmFollowUp.scheduled_at.desc())).all()
        headers = ["Follow-up Code", "Customer", "Method", "Scheduled At", "Status", "Outcome"]
        rows = [[f.followup_code, f.lead.customer_name if f.lead else "", f.contact_method, str(f.scheduled_at)[:16], f.status, f.outcome or ""] for f in fus]
        return "Follow-up Activity Report", headers, rows

    if report_type == "appointments":
        v_stmt = select(SiteVisit) if include_demo else select(SiteVisit).where(SiteVisit.is_demo.is_(False))
        vis = db.scalars(v_stmt.order_by(SiteVisit.visit_date.desc())).all()
        headers = ["Visit ID", "Visitor", "Property", "Date", "Slot", "Status"]
        rows = [[str(v.id), v.visitor_name, v.property.title if v.property else "", str(v.visit_date), v.time_slot, v.status] for v in vis]
        return "Property Visits & Appointments Report", headers, rows

    if report_type == "location_performance":
        l_stmt = select(Lead) if include_demo else select(Lead).where(Lead.is_demo.is_(False))
        leads = db.scalars(l_stmt).all()
        loc_map: dict[str, list[Lead]] = defaultdict(list)
        for l in leads:
            loc_map[l.preferred_location or "Bengaluru"].append(l)
        headers = ["Bengaluru Locality", "Total Leads", "Converted", "Conversion %"]
        rows = []
        for loc, grp in sorted(loc_map.items(), key=lambda x: -len(x[1])):
            conv = sum(1 for l in grp if l.status == "converted")
            rows.append([loc, str(len(grp)), str(conv), f"{round((conv / len(grp)) * 100.0, 1)}%"])
        return "Bengaluru Location Performance Report", headers, rows

    # Default: lead_generation / lead_conversion / property_enquiries
    l_stmt = select(Lead) if include_demo else select(Lead).where(Lead.is_demo.is_(False))
    leads = db.scalars(l_stmt.order_by(Lead.created_at.desc())).all()
    headers = ["Lead Code", "Customer", "Phone", "Source", "Location", "Status", "Priority"]
    rows = [[l.lead_code or f"LD-{l.id}", l.customer_name, l.customer_phone, l.source, l.preferred_location or "Bengaluru", l.status, l.priority] for l in leads]
    title = "Lead Conversion Report" if report_type == "lead_conversion" else "Lead Generation & Enquiry Report"
    return title, headers, rows


@router.get("/crm/reports/{report_type}/export")
def export_crm_report(
    report_type: str,
    format: str = Query(default="csv", pattern="^(csv|pdf)$"),
    include_demo: bool = Query(default=False),
    current_user: User = Depends(require_roles(*ADMIN_ROLES, *STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    title, headers, rows = _build_report_rows(db, report_type, include_demo)
    log_audit(db, user_id=current_user.id, action=f"crm.export.{format}", entity_type="crm_report", details=f"type={report_type}, rows={len(rows)}")
    db.commit()

    if format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(headers)
        writer.writerows(rows)
        return Response(
            content=buf.getvalue().encode("utf-8"),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="ihp_{report_type}.csv"'},
        )

    lines = [" | ".join(headers), "-" * 72] + [" | ".join(r) for r in rows[:60]]
    pdf = build_simple_pdf(
        title=f"INDIAN HOMES PROPERTIES — {title}",
        subtitle=f"Generated by {current_user.full_name} | Rows: {len(rows)} | Demo Included: {include_demo}",
        sections=[(title.upper(), lines)],
        footer_note="Indian Homes Properties Enterprise CRM Export",
    )
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="ihp_{report_type}.pdf"'},
    )
