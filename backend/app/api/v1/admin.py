from datetime import date, datetime, timezone
from collections import defaultdict
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.deps import require_roles, ADMIN_ROLES, STAFF_ROLES
from app.models.users import User, Role
from app.models.actors import Agent, Builder
from app.models.locations import Region, Location
from app.models.properties import Property
from app.models.crm import Enquiry, Lead, SiteVisit
from app.models.transactions import Booking, Payment, RentalAgreement, RentPayment
from app.models.system import AuditLog, SystemSetting
from app.models.marketplace import Advertisement, PropertyReport
from app.schemas.schemas import AdminUserUpdate, SettingUpdate
from app.services.audit import log_audit

router = APIRouter(prefix="/admin", tags=["Administration & Analytics"])


@router.get("/dashboard")
def admin_dashboard_analytics(
    current_user: User = Depends(require_roles(*STAFF_ROLES)),
    db: Session = Depends(get_db),
):
    # Scoped to active Bengaluru properties; separates DEMO vs Verified Live listings
    blr_base = (Property.deleted_at.is_(None), Property.city_name == "Bengaluru")

    total_properties = db.scalar(select(func.count(Property.id)).where(*blr_base)) or 0
    demo_properties = db.scalar(select(func.count(Property.id)).where(*blr_base, Property.is_demo.is_(True))) or 0
    live_properties = total_properties - demo_properties
    active_properties = (
        db.scalar(select(func.count(Property.id)).where(*blr_base, Property.status.in_(["published", "verified"]))) or 0
    )
    pending_properties = (
        db.scalar(select(func.count(Property.id)).where(*blr_base, Property.status == "pending_approval")) or 0
    )
    verified_properties = (
        db.scalar(select(func.count(Property.id)).where(*blr_base, Property.is_verified.is_(True), Property.is_demo.is_(False)))
        or 0
    )
    sold_properties = db.scalar(select(func.count(Property.id)).where(*blr_base, Property.status == "sold")) or 0
    rented_properties = db.scalar(select(func.count(Property.id)).where(*blr_base, Property.status == "rented")) or 0

    for_sale_properties = db.scalar(select(func.count(Property.id)).where(*blr_base, Property.listing_type == "buy")) or 0
    for_rent_properties = db.scalar(select(func.count(Property.id)).where(*blr_base, Property.listing_type == "rent")) or 0
    commercial_properties = db.scalar(select(func.count(Property.id)).where(*blr_base, Property.category == "commercial")) or 0
    residential_properties = total_properties - commercial_properties

    # Region-wise counts
    region_rows = db.execute(
        select(Region.name, Region.slug, func.count(Property.id))
        .outerjoin(Property, (Property.region_id == Region.id) & (Property.deleted_at.is_(None)) & (Property.city_name == "Bengaluru"))
        .where(Region.is_active.is_(True))
        .group_by(Region.id, Region.name, Region.slug)
        .order_by(Region.sort_order)
    ).all()
    region_counts_map = {slug: cnt for _, slug, cnt in region_rows}
    properties_by_region = [{"region": name, "slug": slug, "count": cnt} for name, slug, cnt in region_rows]

    # Top localities by property count
    properties_by_locality = [
        {"locality": loc, "count": cnt}
        for loc, cnt in db.execute(
            select(Property.locality, func.count(Property.id))
            .where(*blr_base)
            .group_by(Property.locality)
            .order_by(func.count(Property.id).desc())
            .limit(15)
        ).all()
    ]

    # Average listed BUY price by locality (in ₹ Lakhs for readability)
    avg_price_by_locality = [
        {"locality": loc, "avg_price_lakhs": round(float(avg_p) / 100000.0, 1)}
        for loc, avg_p in db.execute(
            select(Property.locality, func.avg(Property.price_inr))
            .where(*blr_base, Property.listing_type == "buy")
            .group_by(Property.locality)
            .order_by(func.avg(Property.price_inr).desc())
            .limit(12)
        ).all()
        if avg_p is not None
    ]

    # Category distribution
    category_dist = [
        {"category": cat.replace("_", " ").title(), "count": cnt}
        for cat, cnt in db.execute(
            select(Property.category, func.count(Property.id))
            .where(*blr_base)
            .group_by(Property.category)
            .order_by(func.count(Property.id).desc())
        ).all()
    ]

    # Buy vs Rent distribution
    buy_vs_rent = [
        {"type": "For Sale (Buy)", "count": for_sale_properties},
        {"type": "For Rent", "count": for_rent_properties},
    ]

    # Monthly registrations & enquiries
    props_dates = db.scalars(select(Property.created_at).where(*blr_base)).all()
    monthly_props: dict[str, int] = defaultdict(int)
    for dt in props_dates:
        if dt:
            monthly_props[dt.strftime("%Y-%m")] += 1

    enq_dates = db.scalars(select(Enquiry.created_at)).all()
    monthly_enq: dict[str, int] = defaultdict(int)
    for dt in enq_dates:
        if dt:
            monthly_enq[dt.strftime("%Y-%m")] += 1

    all_months = sorted(set(monthly_props.keys()) | set(monthly_enq.keys()))
    monthly_trends = [
        {
            "month": m,
            "properties": monthly_props.get(m, 0),
            "enquiries": monthly_enq.get(m, 0),
        }
        for m in all_months
    ]

    # Users, agents, CRM, bookings, revenue
    role_counts = dict(
        db.execute(
            select(Role.name, func.count(User.id))
            .join(User, User.role_id == Role.id)
            .where(User.deleted_at.is_(None))
            .group_by(Role.name)
        ).all()
    )
    total_users = sum(role_counts.values())
    total_builders = db.scalar(select(func.count(Builder.id))) or 0
    total_agents = db.scalar(select(func.count(Agent.id))) or 0
    total_enquiries = db.scalar(select(func.count(Enquiry.id))) or 0
    total_leads = db.scalar(select(func.count(Lead.id))) or 0
    total_bookings = db.scalar(select(func.count(Booking.id))) or 0
    completed_site_visits = db.scalar(select(func.count(SiteVisit.id)).where(SiteVisit.status == "completed")) or 0
    total_site_visits = db.scalar(select(func.count(SiteVisit.id))) or 0
    active_localities = db.scalar(select(func.count(Location.id)).where(Location.is_active.is_(True))) or 0

    total_revenue = float(
        db.scalar(select(func.coalesce(func.sum(Payment.amount_inr), 0)).where(Payment.status == "successful")) or 0
    )
    pending_payments = float(
        db.scalar(select(func.coalesce(func.sum(Payment.amount_inr), 0)).where(Payment.status.in_(["pending", "processing"]))) or 0
    )
    active_rentals = db.scalar(select(func.count(RentalAgreement.id)).where(RentalAgreement.status == "active")) or 0
    free_listings = db.scalar(select(func.count(Property.id)).where(*blr_base, Property.is_free_listing.is_(True))) or 0
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    new_properties_today = db.scalar(select(func.count(Property.id)).where(*blr_base, Property.created_at >= today_start)) or 0
    unverified_listings = total_properties - verified_properties
    reported_listings = db.scalar(select(func.count(Property.id)).where(*blr_base, Property.reports_count > 0)) or 0
    active_ads = db.scalar(select(func.count(Advertisement.id)).where(Advertisement.status == "active")) or 0
    pending_ads = db.scalar(select(func.count(Advertisement.id)).where(Advertisement.status == "pending_approval")) or 0
    ad_impressions = db.scalar(select(func.coalesce(func.sum(Advertisement.impressions_count), 0))) or 0
    ad_clicks = db.scalar(select(func.coalesce(func.sum(Advertisement.clicks_count), 0))) or 0

    agents = db.scalars(select(Agent).order_by(Agent.deals_closed.desc()).limit(8)).all()
    agent_perf = [
        {"name": a.user.full_name if a.user else f"Agent #{a.id}", "deals_closed": a.deals_closed, "rating": a.rating}
        for a in agents
    ]

    return {
        "kpis": {
            "market": "Bengaluru, Karnataka",
            "total_properties": total_properties,
            "demo_properties": demo_properties,
            "live_properties": live_properties,
            "verified_properties": verified_properties,
            "active_properties": active_properties,
            "pending_properties": pending_properties,
            "sold_properties": sold_properties,
            "rented_properties": rented_properties,
            "for_sale_properties": for_sale_properties,
            "for_rent_properties": for_rent_properties,
            "commercial_properties": commercial_properties,
            "residential_properties": residential_properties,
            "north_bengaluru": region_counts_map.get("north", 0),
            "south_bengaluru": region_counts_map.get("south", 0),
            "east_bengaluru": region_counts_map.get("east", 0),
            "west_bengaluru": region_counts_map.get("west", 0),
            "central_bengaluru": region_counts_map.get("central", 0),
            "active_localities": active_localities,
            "total_customers": total_users,
            "total_buyers": role_counts.get("buyer", 0),
            "total_sellers": role_counts.get("owner", 0),
            "total_tenants": role_counts.get("tenant", 0),
            "total_agents": total_agents,
            "total_builders": total_builders,
            "total_enquiries": total_enquiries,
            "total_leads": total_leads,
            "total_bookings": total_bookings,
            "total_site_visits": total_site_visits,
            "completed_site_visits": completed_site_visits,
            "total_revenue_inr": total_revenue,
            "pending_payments_inr": pending_payments,
            "active_rentals": active_rentals,
            "free_listings": free_listings,
            "new_properties_today": new_properties_today,
            "unverified_listings": unverified_listings,
            "reported_listings": reported_listings,
            "active_ads": active_ads,
            "pending_ads": pending_ads,
            "ad_impressions": ad_impressions,
            "ad_clicks": ad_clicks,
        },
        "charts": {
            "properties_by_region": properties_by_region,
            "properties_by_locality": properties_by_locality,
            "monthly_trends": monthly_trends,
            "avg_price_by_locality": avg_price_by_locality,
            "buy_vs_rent": buy_vs_rent,
            "properties_by_category": category_dist,
            "agent_performance": agent_perf,
        },
    }


@router.get("/users")
def list_users(
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    users = db.scalars(select(User).where(User.deleted_at.is_(None)).order_by(User.created_at.desc())).all()
    return [
        {
            "id": u.id,
            "email": u.email,
            "full_name": u.full_name,
            "phone": u.phone,
            "role": u.role.name if u.role else "",
            "role_display": u.role.display_name if u.role else "",
            "is_active": u.is_active,
            "is_verified": u.is_verified,
            "is_suspended": u.is_suspended,
            "is_demo": u.is_demo,
            "created_at": u.created_at,
        }
        for u in users
    ]


@router.put("/users/{user_id}")
def update_user_admin(
    user_id: int,
    payload: AdminUserUpdate,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if payload.role:
        role = db.scalar(select(Role).where(Role.name == payload.role))
        if not role:
            raise HTTPException(status_code=400, detail="Unknown role")
        user.role_id = role.id
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.is_suspended is not None:
        user.is_suspended = payload.is_suspended
    if payload.is_verified is not None:
        user.is_verified = payload.is_verified

    log_audit(db, user_id=current_user.id, action="admin.user_update", entity_type="user", entity_id=user.id)
    db.commit()
    return {"id": user.id, "is_active": user.is_active, "is_suspended": user.is_suspended, "role": user.role.name}


@router.post("/agents/{agent_id}/verify")
def verify_agent(
    agent_id: int,
    verified: bool = True,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    agent.is_verified = verified
    log_audit(db, user_id=current_user.id, action="admin.agent_verify", entity_type="agent", entity_id=agent.id)
    db.commit()
    return {"id": agent.id, "is_verified": agent.is_verified}


@router.get("/audit-logs")
def list_audit_logs(
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    logs = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(100)).all()
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details,
            "ip_address": l.ip_address,
            "created_at": l.created_at,
        }
        for l in logs
    ]


@router.get("/settings")
def list_settings(current_user: User = Depends(require_roles(*ADMIN_ROLES)), db: Session = Depends(get_db)):
    rows = db.scalars(select(SystemSetting).order_by(SystemSetting.key)).all()
    return [{"key": s.key, "value": s.value, "category": s.category, "description": s.description} for s in rows]


@router.put("/settings/{key}")
def update_setting(
    key: str,
    payload: SettingUpdate,
    current_user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    setting = db.scalar(select(SystemSetting).where(SystemSetting.key == key))
    if not setting:
        setting = SystemSetting(key=key, value=payload.value, description=payload.description)
        db.add(setting)
    else:
        setting.value = payload.value
        if payload.description is not None:
            setting.description = payload.description
    db.commit()
    return {"key": setting.key, "value": setting.value}


@router.get("/reports")
def list_property_reports(
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    rows = db.scalars(select(PropertyReport).order_by(PropertyReport.created_at.desc()).limit(100)).all()
    return [
        {
            "id": r.id,
            "property_id": r.property_id,
            "property_title": r.property.title if r.property else "",
            "reason": r.reason,
            "details": r.details,
            "status": r.status,
            "created_at": r.created_at,
        }
        for r in rows
    ]


DEFAULT_SITE_CONFIG: dict[str, str] = {
    "brand_name": "INDIAN HOMES PROPERTIES",
    "hero_headline": "Best Real Estate Free Property Listing in Bangalore",
    "hero_subheadline": "Discover residential apartments, luxury villas, independent houses, plots, and commercial properties across all 5 regions and 74 localities of Bengaluru.",
    "hero_banner_url": "/hero/slide-1-bengaluru-metro.webp",
    "company_name": "INDIAN HOMES PROPERTIES",
    "office_address": "Awaiting official company office address confirmation (Bengaluru, Karnataka)",
    "contact_phone": "Awaiting official phone confirmation",
    "whatsapp_number": "",
    "contact_email": "Awaiting official email confirmation",
    "business_hours": "Mon – Sun, 9:00 AM – 9:00 PM IST",
    "maps_embed_url": "",
    "social_facebook": "",
    "social_instagram": "",
    "social_youtube": "",
    "social_linkedin": "",
    "terms_version": "2026.1",
    "terms_custom_note": "",
    "footer_note": "Listings marked DEMO are illustrative demonstration records, not verified live market listings.",
}


@router.get("/site-config", tags=["Site Configuration"])
def get_public_site_config(db: Session = Depends(get_db)):
    rows = db.scalars(select(SystemSetting).where(SystemSetting.category == "site_config")).all()
    cfg = dict(DEFAULT_SITE_CONFIG)
    for row in rows:
        if row.key in cfg:
            cfg[row.key] = row.value
    return cfg


@router.put("/site-config", tags=["Site Configuration"])
def update_public_site_config(
    updates: dict[str, str],
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    saved: dict[str, str] = {}
    for k, v in updates.items():
        if k not in DEFAULT_SITE_CONFIG:
            continue
        clean_val = str(v).strip()
        existing = db.scalar(select(SystemSetting).where(SystemSetting.key == k))
        if existing:
            existing.value = clean_val
            existing.category = "site_config"
        else:
            db.add(SystemSetting(key=k, value=clean_val, category="site_config"))
        saved[k] = clean_val
    log_audit(db, user_id=current_user.id, action="admin.site_config_update", entity_type="system_setting", details=",".join(saved.keys()))
    db.commit()
    return get_public_site_config(db)
