from datetime import date, datetime, timezone
from collections import defaultdict
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.deps import require_roles, ADMIN_ROLES, STAFF_ROLES, ROLE_SUPER_ADMIN, ROLE_ADMIN
from app.core.security import is_valid_indian_mobile, mask_phone, normalize_phone, phone_lookup_variants
from app.models.users import User, Role
from app.models.auth_otp import AuthenticationAuditLog, SmsDeliveryLog
from app.otp.engine import OtpEngine
from app.otp.sessions import revoke_all_user_sessions
from app.models.actors import Agent, Builder
from app.models.locations import Region, Location
from app.models.properties import Property
from app.models.crm import Enquiry, Lead, SiteVisit
from app.models.transactions import Booking, Payment, RentalAgreement, RentPayment
from app.models.system import AuditLog, SystemSetting
from app.models.marketplace import Advertisement, PropertyReport
from app.schemas.schemas import (
    AdminUserUpdate,
    AdminMobileRecoveryRequest,
    AdminAssignAgentRequest,
    AdminCreateAgentRequest,
    SettingUpdate,
)
from app.services.audit import log_audit
from app.api.v1.properties import serialize_property, _clean_tel_number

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
            "mobile_verified": bool(u.mobile_verified),
            "mobile_login_ready": bool(u.mobile_verified and (u.normalized_mobile or u.phone)),
            "last_login_at": u.last_login_at,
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
    if not user or user.deleted_at is not None:
        raise HTTPException(status_code=404, detail="User not found")

    actor_role = current_user.role.name if current_user.role else ""
    target_role = user.role.name if user.role else ""

    # Prevent self role-change or self-suspension
    if user.id == current_user.id:
        if payload.role and payload.role != target_role:
            raise HTTPException(status_code=403, detail="You cannot change your own role.")
        if payload.is_suspended is True or payload.is_active is False:
            raise HTTPException(status_code=403, detail="You cannot suspend or deactivate your own account.")

    # Only Super Admin can modify a Super Admin or assign admin/super_admin roles
    if target_role == ROLE_SUPER_ADMIN and actor_role != ROLE_SUPER_ADMIN:
        raise HTTPException(status_code=403, detail="Only a Super Admin can modify a Super Admin account.")

    if payload.role:
        new_role_name = payload.role.strip().lower()
        if new_role_name in {ROLE_SUPER_ADMIN, ROLE_ADMIN} and actor_role != ROLE_SUPER_ADMIN:
            raise HTTPException(status_code=403, detail="Only a Super Admin can assign Admin or Super Admin roles.")

        # Never demote the last active Super Admin
        if target_role == ROLE_SUPER_ADMIN and new_role_name != ROLE_SUPER_ADMIN:
            sa_count = (
                db.scalar(
                    select(func.count(User.id))
                    .join(Role, User.role_id == Role.id)
                    .where(
                        Role.name == ROLE_SUPER_ADMIN,
                        User.is_active.is_(True),
                        User.is_suspended.is_(False),
                        User.deleted_at.is_(None),
                    )
                )
                or 0
            )
            if sa_count <= 1:
                raise HTTPException(status_code=403, detail="Cannot demote the last active Super Admin.")

        role = db.scalar(select(Role).where(Role.name == new_role_name))
        if not role:
            raise HTTPException(status_code=400, detail="Unknown role")
        user.role_id = role.id

    # Never suspend/deactivate the last active Super Admin
    if target_role == ROLE_SUPER_ADMIN and (payload.is_suspended is True or payload.is_active is False):
        sa_count = (
            db.scalar(
                select(func.count(User.id))
                .join(Role, User.role_id == Role.id)
                .where(
                    Role.name == ROLE_SUPER_ADMIN,
                    User.is_active.is_(True),
                    User.is_suspended.is_(False),
                    User.deleted_at.is_(None),
                )
            )
            or 0
        )
        if sa_count <= 1:
            raise HTTPException(status_code=403, detail="Cannot suspend or deactivate the last active Super Admin.")

    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.is_suspended is not None:
        user.is_suspended = payload.is_suspended
        if payload.is_suspended:
            revoke_all_user_sessions(db, user_id=user.id)
    if payload.is_verified is not None:
        user.is_verified = payload.is_verified

    log_audit(
        db,
        user_id=current_user.id,
        action="admin.user_update",
        entity_type="user",
        entity_id=user.id,
        details=f"role={user.role.name if user.role else ''} active={user.is_active} suspended={user.is_suspended}",
    )
    db.commit()
    db.refresh(user)
    return {"id": user.id, "is_active": user.is_active, "is_suspended": user.is_suspended, "role": user.role.name}


@router.post("/users/{user_id}/mobile")
def admin_recover_user_mobile(
    user_id: int,
    payload: AdminMobileRecoveryRequest,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    """Audited administrative mobile binding/recovery for legacy accounts without a verified mobile."""
    user = db.get(User, user_id)
    if not user or user.deleted_at is not None:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == current_user.id:
        raise HTTPException(status_code=403, detail="Use the self-service OTP flow to change your own mobile number.")

    actor_role = current_user.role.name if current_user.role else ""
    target_role = user.role.name if user.role else ""
    if target_role in STAFF_ROLES and actor_role != ROLE_SUPER_ADMIN:
        raise HTTPException(
            status_code=403,
            detail="Only a Super Admin can recover mobile numbers for staff or admin accounts.",
        )

    if not is_valid_indian_mobile(payload.mobile, payload.country_code):
        raise HTTPException(status_code=400, detail="Please provide a valid 10-digit Indian mobile number (+91).")
    norm_mobile = normalize_phone(payload.mobile, "+91")
    if not norm_mobile:
        raise HTTPException(status_code=400, detail="Invalid mobile number.")

    variants = phone_lookup_variants(norm_mobile)
    dup = db.scalar(
        select(User).where(
            (User.normalized_mobile == norm_mobile) | User.phone.in_(variants),
            User.id != user.id,
            User.deleted_at.is_(None),
        )
    )
    if dup:
        raise HTTPException(status_code=409, detail="This mobile number is already assigned to another account.")

    old_masked = mask_phone(user.phone)
    user.phone = norm_mobile
    user.normalized_mobile = norm_mobile
    user.mobile_verified = True
    user.is_verified = True

    revoked = revoke_all_user_sessions(db, user_id=user.id)
    log_audit(
        db,
        user_id=current_user.id,
        action="admin.mobile_recovery",
        entity_type="user",
        entity_id=user.id,
        details=f"Bound verified mobile {mask_phone(norm_mobile)} (was {old_masked}); reason={payload.reason.strip()}; revoked={revoked}",
    )
    OtpEngine.log_auth_event(
        db,
        event_type="admin.mobile_recovery",
        status="success",
        user_id=user.id,
        normalized_mobile=norm_mobile,
        details={"actor_id": current_user.id, "reason": payload.reason.strip(), "revoked_sessions": revoked},
    )
    db.commit()
    return {
        "id": user.id,
        "phone": user.phone,
        "mobile_verified": True,
        "mobile_login_ready": True,
        "revoked_sessions": revoked,
        "message": "Verified mobile number updated for account recovery.",
    }


@router.get("/auth-audit-logs")
def list_auth_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(AuthenticationAuditLog).order_by(AuthenticationAuditLog.created_at.desc()).limit(limit)
    ).all()
    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "masked_mobile": mask_phone(r.normalized_mobile) if r.normalized_mobile else None,
            "event_type": r.event_type,
            "status": r.status,
            "ip_address": r.ip_address,
            "request_id": r.request_id,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/sms-delivery-logs")
def list_sms_delivery_logs(
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(SmsDeliveryLog).order_by(SmsDeliveryLog.created_at.desc()).limit(limit)
    ).all()
    return [
        {
            "id": r.id,
            "request_id": r.request_id,
            "provider": r.provider,
            "masked_mobile": mask_phone(r.normalized_mobile),
            "purpose": r.purpose,
            "provider_request_id": r.provider_request_id,
            "status": r.status,
            "http_status": r.http_status,
            "error_code": r.error_code,
            "delivered_at": r.delivered_at,
            "created_at": r.created_at,
        }
        for r in rows
    ]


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
    "office_address": "# 63 Manipal county road Singasandra Hosur road Bangalore 560068",
    "contact_phone": "+91-8073996099",
    "whatsapp_number": "",
    "contact_email": "info@indianhomes.co.in",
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


# ==============================================================================
# ADMIN — PROPERTY POSTING MANAGEMENT (Posters, Agent Performance & Contact Audit)
# ==============================================================================
@router.get("/property-posting-management")
def admin_property_posting_management(
    role_filter: Optional[str] = Query(default=None, alias="role"),
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    """
    Complete Admin Property Posting Management:
    - Real DB statistics separating total properties from unique property posters.
    - Full mobile number visibility strictly for authorized Admin / Super Admin roles (audit logged).
    - Agent-wise performance report and poster management table.
    """
    blr_base = (Property.deleted_at.is_(None), Property.city_name == "Bengaluru")
    all_props = db.scalars(select(Property).where(*blr_base).order_by(Property.created_at.desc())).all()

    # Flag any historical non-Bengaluru records for admin review (never silently mutate)
    non_blr_count = (
        db.scalar(
            select(func.count(Property.id)).where(
                Property.deleted_at.is_(None),
                Property.city_name != "Bengaluru",
            )
        )
        or 0
    )

    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    def _is_since(dt: Optional[datetime], bound: datetime) -> bool:
        if not dt:
            return False
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt >= bound

    # Aggregate statistics
    total_properties_posted = len(all_props)
    agent_posted_properties = sum(
        1 for p in all_props if (p.listing_contact_type == "agent" or p.posted_by_type == "agent" or p.agent_id is not None)
    )
    owner_posted_properties = total_properties_posted - agent_posted_properties
    pending_approval_properties = sum(1 for p in all_props if p.status == "pending_approval")
    approved_properties = sum(1 for p in all_props if p.status in {"published", "verified"})
    rejected_properties = sum(1 for p in all_props if p.status == "rejected")
    sold_properties = sum(1 for p in all_props if p.status == "sold")
    rented_properties = sum(1 for p in all_props if p.status == "rented")
    properties_posted_today = sum(1 for p in all_props if _is_since(p.created_at, today_start))
    properties_posted_this_month = sum(1 for p in all_props if _is_since(p.created_at, month_start))

    # Load all agents & users
    all_agents = db.scalars(select(Agent)).all()
    agent_by_user_id = {a.user_id: a for a in all_agents}
    agent_by_id = {a.id: a for a in all_agents}
    total_active_agents = sum(
        1 for a in all_agents if a.user and a.user.is_active and not a.user.is_suspended and a.user.deleted_at is None
    )

    # Group properties by poster user_id (created_by_user_id -> agent.user_id -> owner_user_id)
    poster_props_map: dict[int, list[Property]] = defaultdict(list)
    for p in all_props:
        poster_uid = p.created_by_user_id
        if not poster_uid and p.agent_id and p.agent_id in agent_by_id:
            poster_uid = agent_by_id[p.agent_id].user_id
        if not poster_uid:
            poster_uid = p.owner_user_id
        if poster_uid:
            poster_props_map[poster_uid].append(p)

    unique_property_posters = len(poster_props_map)

    poster_users = (
        db.scalars(select(User).where(User.id.in_(list(poster_props_map.keys())))).all()
        if poster_props_map
        else []
    )
    user_by_id = {u.id: u for u in poster_users}

    posters_table = []
    for uid, props_list in poster_props_map.items():
        u = user_by_id.get(uid)
        if not u:
            continue
        ag = agent_by_user_id.get(uid)
        role_name = u.role.name if u.role else "owner"
        account_role = "Agent" if (role_name == "agent" or ag is not None) else (
            "Builder" if role_name == "builder" else (
                "Admin" if role_name in STAFF_ROLES else "Owner"
            )
        )
        last_dt = max((p.created_at for p in props_list if p.created_at), default=None)
        row = {
            "poster_id": u.id,
            "name": u.full_name,
            "mobile_number": u.phone or u.normalized_mobile or "",
            "email": u.email,
            "account_role": account_role,
            "role_key": role_name,
            "agent_id": ag.id if ag else None,
            "agent_code": (ag.agent_code or f"IH-AGT-{ag.id:04d}") if ag else None,
            "total_properties_posted": len(props_list),
            "approved_properties": sum(1 for p in props_list if p.status in {"published", "verified"}),
            "pending_properties": sum(1 for p in props_list if p.status == "pending_approval"),
            "rejected_properties": sum(1 for p in props_list if p.status == "rejected"),
            "sold_properties": sum(1 for p in props_list if p.status == "sold"),
            "rented_properties": sum(1 for p in props_list if p.status == "rented"),
            "last_posting_date": last_dt,
            "account_status": "Suspended" if u.is_suspended else ("Active" if u.is_active else "Inactive"),
        }
        posters_table.append(row)

    # Apply role & search filters to posters_table
    if role_filter and role_filter.lower() in {"agent", "owner", "builder"}:
        rf = role_filter.lower()
        posters_table = [r for r in posters_table if r["account_role"].lower() == rf]
    if search and search.strip():
        q = search.strip().lower()
        posters_table = [
            r
            for r in posters_table
            if q in (r["name"] or "").lower()
            or q in (r["mobile_number"] or "").lower()
            or q in (r["email"] or "").lower()
            or q in (r["agent_code"] or "").lower()
            or q == str(r["poster_id"])
        ]
    posters_table.sort(key=lambda r: (r["total_properties_posted"], r["poster_id"]), reverse=True)

    # Agent-wise performance report
    agent_props_map: dict[int, list[Property]] = defaultdict(list)
    for p in all_props:
        if p.agent_id:
            agent_props_map[p.agent_id].append(p)
        elif p.created_by_user_id and p.created_by_user_id in agent_by_user_id:
            agent_props_map[agent_by_user_id[p.created_by_user_id].id].append(p)

    agent_performance = []
    for ag in all_agents:
        u = ag.user
        if not u or u.deleted_at is not None:
            continue
        aprops = agent_props_map.get(ag.id, [])
        last_dt = max((p.created_at for p in aprops if p.created_at), default=None)
        agent_performance.append(
            {
                "agent_id": ag.id,
                "agent_code": ag.agent_code or f"IH-AGT-{ag.id:04d}",
                "user_id": u.id,
                "agent_name": u.full_name,
                "agent_mobile": u.phone or u.normalized_mobile or "",
                "agency_name": ag.agency_name or "Indian Homes Properties",
                "is_verified": bool(ag.is_verified),
                "account_status": "Suspended" if u.is_suspended else ("Active" if u.is_active else "Inactive"),
                "total_posted": len(aprops),
                "pending_approval": sum(1 for p in aprops if p.status == "pending_approval"),
                "approved": sum(1 for p in aprops if p.status in {"published", "verified"}),
                "rejected": sum(1 for p in aprops if p.status == "rejected"),
                "sold": sum(1 for p in aprops if p.status == "sold"),
                "rented": sum(1 for p in aprops if p.status == "rented"),
                "latest_activity": last_dt,
            }
        )
    if search and search.strip():
        q = search.strip().lower()
        agent_performance = [
            a
            for a in agent_performance
            if q in (a["agent_name"] or "").lower()
            or q in (a["agent_mobile"] or "").lower()
            or q in (a["agent_code"] or "").lower()
        ]
    agent_performance.sort(key=lambda a: (a["total_posted"], a["agent_id"]), reverse=True)

    # Recent submissions (filterable by status)
    filtered_props = all_props
    if status_filter and status_filter != "all":
        filtered_props = [p for p in filtered_props if p.status == status_filter]
    if search and search.strip():
        q = search.strip().lower()
        filtered_props = [
            p
            for p in filtered_props
            if q in (p.title or "").lower()
            or q in (p.property_code or "").lower()
            or q in (p.locality or "").lower()
            or q in (p.owner_contact_phone or "").lower()
            or (p.agent and p.agent.user and q in (p.agent.user.phone or "").lower())
        ]

    recent_submissions = [serialize_property(p, include_details=True, include_private_owner=True) for p in filtered_props[:50]]

    # Audit log sensitive admin access to full poster mobile numbers
    log_audit(
        db,
        user_id=current_user.id,
        action="admin.view_property_posting_management",
        entity_type="property_posting_report",
        details=f"Viewed {len(posters_table)} posters & {len(agent_performance)} agents (role={role_filter or 'all'}, search={bool(search)})",
    )
    db.commit()

    return {
        "stats": {
            "total_properties_posted": total_properties_posted,
            "unique_property_posters": unique_property_posters,
            "total_active_agents": total_active_agents,
            "agent_posted_properties": agent_posted_properties,
            "owner_posted_properties": owner_posted_properties,
            "pending_approval_properties": pending_approval_properties,
            "approved_properties": approved_properties,
            "rejected_properties": rejected_properties,
            "sold_properties": sold_properties,
            "rented_properties": rented_properties,
            "properties_posted_today": properties_posted_today,
            "properties_posted_this_month": properties_posted_this_month,
            "non_bengaluru_flagged_count": non_blr_count,
        },
        "posters": posters_table,
        "agent_performance": agent_performance,
        "recent_submissions": recent_submissions,
    }


@router.get("/posters/{user_id}/properties")
def admin_get_poster_properties(
    user_id: int,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    """View a specific poster/agent's profile (including mobile number) and full property posting history."""
    target = db.get(User, user_id)
    if not target or target.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Poster account not found")
    ag = db.scalar(select(Agent).where(Agent.user_id == target.id))

    conds = [Property.created_by_user_id == target.id, Property.owner_user_id == target.id]
    if ag:
        conds.append(Property.agent_id == ag.id)

    props = db.scalars(
        select(Property)
        .where(Property.deleted_at.is_(None), or_(*conds))
        .order_by(Property.created_at.desc())
    ).all()

    log_audit(
        db,
        user_id=current_user.id,
        action="admin.view_poster_properties",
        entity_type="user",
        entity_id=target.id,
        details=f"Viewed poster profile & {len(props)} properties for user #{target.id}",
    )
    db.commit()

    return {
        "poster": {
            "id": target.id,
            "name": target.full_name,
            "mobile_number": target.phone or target.normalized_mobile or "",
            "email": target.email,
            "role": target.role.name if target.role else "owner",
            "role_display": target.role.display_name if target.role else "Owner",
            "agent_id": ag.id if ag else None,
            "agent_code": (ag.agent_code or f"IH-AGT-{ag.id:04d}") if ag else None,
            "agency_name": ag.agency_name if ag else None,
            "account_status": "Suspended" if target.is_suspended else ("Active" if target.is_active else "Inactive"),
            "created_at": target.created_at,
        },
        "properties": [serialize_property(p, include_details=True, include_private_owner=True) for p in props],
    }


@router.post("/properties/{property_id}/assign-agent")
def admin_assign_agent_to_property(
    property_id: int,
    payload: AdminAssignAgentRequest,
    current_user: User = Depends(require_roles("super_admin", "admin", "property_manager")),
    db: Session = Depends(get_db),
):
    """Assign or change the responsible agent on a property (updates public contact routing)."""
    prop = db.scalar(select(Property).where(Property.id == property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    if payload.agent_id is None:
        # Unassign agent -> revert to direct owner contact
        prop.agent_id = None
        prop.listing_contact_type = "owner"
        prop.listing_contact_user_id = prop.owner_user_id
        prop.posted_by_type = "owner"
        details = f"Unassigned agent from {prop.property_code}; reason={payload.reason or ''}"
    else:
        agent = db.get(Agent, payload.agent_id)
        if not agent or not agent.user:
            raise HTTPException(status_code=404, detail="Agent not found")
        if not agent.user.is_active or agent.user.is_suspended:
            raise HTTPException(status_code=400, detail="Cannot assign an inactive or suspended agent")
        if not _clean_tel_number(agent.user.phone or agent.user.normalized_mobile):
            raise HTTPException(status_code=400, detail="Agent must have a valid verified mobile number before assignment")
        prop.agent_id = agent.id
        prop.posted_by_type = "agent"
        prop.listing_contact_type = "agent"
        prop.listing_contact_user_id = agent.user_id
        prop.is_zero_brokerage = False
        details = f"Assigned agent #{agent.id} ({agent.user.full_name}) to {prop.property_code}; reason={payload.reason or ''}"

    log_audit(
        db,
        user_id=current_user.id,
        action="admin.property_assign_agent",
        entity_type="property",
        entity_id=prop.id,
        details=details,
    )
    db.commit()
    db.refresh(prop)
    return serialize_property(prop, include_details=True, include_private_owner=True)


@router.post("/agents")
def admin_create_or_promote_agent(
    payload: AdminCreateAgentRequest,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    """Promote an existing user to an authorized Agent and create/update their Agent profile."""
    target = db.get(User, payload.user_id)
    if not target or target.deleted_at is not None:
        raise HTTPException(status_code=404, detail="User not found")
    if not _clean_tel_number(target.phone or target.normalized_mobile):
        raise HTTPException(status_code=400, detail="User must have a valid mobile number before becoming an Agent")

    agent_role = db.scalar(select(Role).where(Role.name == "agent"))
    if not agent_role:
        raise HTTPException(status_code=500, detail="Agent role missing in database")
    target.role_id = agent_role.id

    agent = db.scalar(select(Agent).where(Agent.user_id == target.id))
    if not agent:
        agent = Agent(
            user_id=target.id,
            agency_name=payload.agency_name or "Indian Homes Properties",
            rera_license_no=payload.rera_license_no,
            experience_years=payload.experience_years,
            operating_cities="Bengaluru",
            is_verified=payload.is_verified,
        )
        db.add(agent)
        db.flush()
    else:
        if payload.agency_name:
            agent.agency_name = payload.agency_name
        if payload.rera_license_no is not None:
            agent.rera_license_no = payload.rera_license_no
        agent.experience_years = payload.experience_years
        agent.is_verified = payload.is_verified

    if not agent.agent_code:
        agent.agent_code = f"IH-AGT-{agent.id:04d}"

    log_audit(
        db,
        user_id=current_user.id,
        action="admin.agent_upsert",
        entity_type="agent",
        entity_id=agent.id,
        details=f"Authorized agent {agent.agent_code} for user #{target.id} ({target.full_name})",
    )
    db.commit()
    db.refresh(agent)
    return {
        "agent_id": agent.id,
        "agent_code": agent.agent_code,
        "user_id": target.id,
        "full_name": target.full_name,
        "phone": target.phone,
        "agency_name": agent.agency_name,
        "is_verified": agent.is_verified,
    }
