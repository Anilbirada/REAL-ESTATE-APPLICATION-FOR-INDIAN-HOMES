from datetime import datetime, timezone
import json
from pathlib import Path
import re
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Request, status
from sqlalchemy import select, func, or_, and_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload, defer

from app.db.session import get_db
from app.core.config import settings
from app.core.deps import (
    get_current_user,
    get_current_user_optional,
    require_roles,
    STAFF_ROLES,
    LISTING_MANAGER_ROLES,
)
from app.models.users import User
from app.models.actors import Agent
from app.models.locations import State, City, Region, Location
from app.models.properties import (
    Property,
    PropertyImage,
    Amenity,
    PropertyAmenity,
    Wishlist,
    PropertyComparison,
    Review,
)
from app.models.marketplace import PropertyReport
from app.schemas.schemas import (
    PropertyCreate,
    PropertyUpdate,
    PropertyModeration,
    ReviewCreate,
    PropertyReportCreate,
    OwnerPropertyStatusUpdate,
    PropertyImageReorderRequest,
)
from app.services.audit import log_audit, send_notification

router = APIRouter(tags=["Properties"])

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}
RESIDENTIAL_CATEGORIES = {"apartment", "villa", "independent_house", "plot", "penthouse", "pg_coliving", "flatmate"}
MAX_PROPERTY_PHOTOS = 20

BUILDING_AGE_TO_YEARS = {
    "New Building": 0,
    "1 Year Property": 1,
    "2 Year Property": 2,
    "3 Years": 3,
    "4 Years": 4,
    "5 Years": 5,
    "5–10 Years": 8,
    "10+ Years": 12,
}


def _age_years_to_label(years: Optional[int]) -> str:
    if years is None or years <= 0:
        return "New Building"
    if years == 1:
        return "1 Year Property"
    if years == 2:
        return "2 Year Property"
    if years == 3:
        return "3 Years"
    if years == 4:
        return "4 Years"
    if years == 5:
        return "5 Years"
    if years <= 10:
        return "5–10 Years"
    return "10+ Years"


def format_inr(amount: float, listing_type: str = "buy") -> str:
    if listing_type == "rent":
        return f"₹{int(amount):,}/mo"
    if amount >= 10000000:
        return f"₹{amount / 10000000:.2f} Cr"
    if amount >= 100000:
        return f"₹{amount / 100000:.2f} Lakh"
    return f"₹{int(amount):,}"


def slugify(text: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return f"{base}-{uuid.uuid4().hex[:6]}"


def _clean_tel_number(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    cleaned = re.sub(r"[^0-9+]", "", raw.strip())
    if not cleaned:
        return None
    if len(cleaned) == 10 and cleaned[0] in "6789":
        return f"+91{cleaned}"
    return cleaned


def _parse_extra_specs(raw: Optional[str]) -> dict:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _is_agent_managed_listing(prop: Property) -> bool:
    return bool(
        prop.listing_contact_type == "agent"
        or prop.posted_by_type == "agent"
        or prop.agent_id is not None
    )


def _build_public_contact(prop: Property) -> dict:
    """
    Strictly enforce contact-routing rules:
    - Agent-posted/managed listings MUST display the agent and route calls ONLY to the agent's verified mobile.
    - NEVER fall back to owner's private mobile number for an agent listing.
    - Direct-owner listings display the owner and route calls to the owner's contact number.
    """
    if _is_agent_managed_listing(prop):
        agent = prop.agent
        agent_user = agent.user if agent else None
        agent_name = agent_user.full_name if agent_user else "Authorized Agent"
        # CRITICAL: Never fall back to prop.owner_contact_phone or prop.owner_user.phone
        agent_phone = (agent_user.phone or agent_user.normalized_mobile) if agent_user else None
        tel_clean = _clean_tel_number(agent_phone)
        agent_code = (agent.agent_code if agent and agent.agent_code else (f"IH-AGT-{agent.id:04d}" if agent else None))
        return {
            "type": "agent",
            "display_label": f"Posted By: {agent_name}",
            "role_subtitle": "Agent – Indian Homes Properties",
            "name": agent_name,
            "phone": agent_phone,
            "tel_href": f"tel:{tel_clean}" if tel_clean else None,
            "whatsapp_number": tel_clean.lstrip("+") if tel_clean else None,
            "cta_label": "Call Agent",
            "agent_id": agent.id if agent else prop.agent_id,
            "agent_code": agent_code,
            "agency_name": (agent.agency_name if agent and agent.agency_name else "Indian Homes Properties"),
            "photo_url": agent.photo_url if agent else None,
            "rating": agent.rating if agent else None,
            "rera_license_no": agent.rera_license_no if agent else None,
            "is_verified": bool(agent.is_verified) if agent else False,
            "contact_available": bool(tel_clean),
        }

    # Direct owner / builder listing
    contact_type = prop.listing_contact_type or prop.posted_by_type or "owner"
    owner_user = prop.owner_user or prop.listing_contact_user
    owner_name = prop.owner_contact_name or (owner_user.full_name if owner_user else "Property Owner")
    owner_phone = prop.owner_contact_phone or (owner_user.phone if owner_user else None)
    tel_clean = _clean_tel_number(owner_phone)
    is_builder = contact_type == "builder"
    return {
        "type": "builder" if is_builder else "owner",
        "display_label": f"Posted By: {owner_name}",
        "role_subtitle": "Builder / Developer" if is_builder else "Property Owner – Direct Listing",
        "name": owner_name,
        "phone": owner_phone,
        "tel_href": f"tel:{tel_clean}" if tel_clean else None,
        "whatsapp_number": tel_clean.lstrip("+") if tel_clean else None,
        "cta_label": "Call Builder" if is_builder else "Call Owner",
        "agent_id": None,
        "agent_code": None,
        "agency_name": None,
        "photo_url": None,
        "rating": None,
        "rera_license_no": prop.rera_number if is_builder else None,
        "is_verified": bool(owner_user and owner_user.is_verified),
        "contact_available": bool(tel_clean),
    }


def property_eager_options():
    """Eager-load relationships used by serialize_property() to eliminate N+1 queries while keeping binary BLOBs deferred."""
    return (
        selectinload(Property.images).defer(PropertyImage.image_data),
        selectinload(Property.property_amenities).selectinload(PropertyAmenity.amenity),
    )


def serialize_property(prop: Property, include_details: bool = False, include_private_owner: bool = False) -> dict:
    images = [
        {
            "id": img.id,
            "image_url": img.image_url,
            "caption": img.caption,
            "is_primary": img.is_primary,
            "sort_order": img.sort_order,
        }
        for img in prop.images
    ]
    amenities = [pa.amenity.name for pa in prop.property_amenities if pa.amenity]
    primary_image = images[0]["image_url"] if images else "/placeholder-property.svg"
    for img in images:
        if img["is_primary"]:
            primary_image = img["image_url"]
            break

    is_agent_listing = _is_agent_managed_listing(prop)
    public_contact = _build_public_contact(prop)
    extra_specs = _parse_extra_specs(prop.extra_specs)

    data = {
        "id": prop.id,
        "property_code": prop.property_code,
        "slug": prop.slug,
        "title": prop.title,
        "listing_type": prop.listing_type,
        "category": prop.category,
        "post_category": prop.post_category,
        "posted_by_type": prop.posted_by_type,
        "listing_contact_type": "agent" if is_agent_listing else (prop.listing_contact_type or prop.posted_by_type or "owner"),
        "status": prop.status,
        "rejection_reason": prop.rejection_reason,
        "is_featured": prop.is_featured,
        "is_luxury": prop.is_luxury,
        "is_affordable": prop.is_affordable,
        "is_new_project": prop.is_new_project,
        "is_recently_launched": prop.is_recently_launched,
        "is_zero_brokerage": prop.is_zero_brokerage,
        "is_free_listing": prop.is_free_listing,
        "is_company_managed": prop.is_company_managed,
        "is_resale": prop.is_resale,
        "building_age": prop.building_age or _age_years_to_label(prop.property_age_years),
        "property_subtype": prop.property_subtype,
        "project_name": prop.project_name,
        "bachelors_allowed": prop.bachelors_allowed,
        "meals_included": prop.meals_included,
        "plot_length_ft": prop.plot_length_ft,
        "plot_breadth_ft": prop.plot_breadth_ft,
        "washrooms": prop.washrooms,
        "extra_specs": extra_specs,
        "preferred_tenants": prop.preferred_tenants,
        "reports_count": prop.reports_count,
        "is_verified": prop.is_verified and not prop.is_demo,
        "is_demo": prop.is_demo,
        "state_name": prop.state_name,
        "city_name": prop.city_name,
        "region_id": prop.region_id,
        "region_name": prop.region_name,
        "location_id": prop.location_id,
        "locality": prop.locality,
        "pincode": prop.pincode,
        "latitude": prop.latitude,
        "longitude": prop.longitude,
        "price_inr": float(prop.price_inr),
        "price_display": prop.price_display or format_inr(float(prop.price_inr), prop.listing_type),
        "price_per_sqft": float(prop.price_per_sqft) if prop.price_per_sqft else None,
        "bedrooms": prop.bedrooms,
        "room_configuration": prop.room_configuration or (f"{prop.bedrooms} BHK" if prop.bedrooms > 0 else None),
        "bathrooms": prop.bathrooms,
        "balconies": prop.balconies,
        "built_up_area_sqft": prop.built_up_area_sqft,
        "carpet_area_sqft": prop.carpet_area_sqft,
        "plot_area_sqft": prop.plot_area_sqft,
        "furnishing_status": prop.furnishing_status,
        "parking_count": prop.parking_count,
        "possession_status": prop.possession_status,
        "rera_registered": prop.rera_registered,
        "rera_number": prop.rera_number,
        "views_count": prop.views_count,
        "enquiries_count": prop.enquiries_count,
        "primary_image": primary_image,
        "images": images,
        "amenities": amenities,
        "public_contact": public_contact,
        "created_at": prop.created_at,
    }

    if prop.agent and prop.agent.user:
        data["agent"] = {
            "id": prop.agent.id,
            "agent_code": prop.agent.agent_code or f"IH-AGT-{prop.agent.id:04d}",
            "full_name": prop.agent.user.full_name,
            "phone": prop.agent.user.phone,
            "email": prop.agent.user.email,
            "agency_name": prop.agent.agency_name or "Indian Homes Properties",
            "photo_url": prop.agent.photo_url,
            "rating": prop.agent.rating,
            "rera_license_no": prop.agent.rera_license_no,
            "is_verified": prop.agent.is_verified,
        }
    else:
        data["agent"] = None

    if include_private_owner:
        data["created_by_user_id"] = prop.created_by_user_id
        data["owner_user_id"] = prop.owner_user_id
        data["agent_id"] = prop.agent_id
        data["listing_contact_user_id"] = prop.listing_contact_user_id
        data["internal_owner"] = {
            "user_id": prop.owner_user_id,
            "name": prop.owner_contact_name or (prop.owner_user.full_name if prop.owner_user else None),
            "phone": prop.owner_contact_phone or (prop.owner_user.phone if prop.owner_user else None),
            "email": prop.owner_contact_email or (prop.owner_user.email if prop.owner_user else None),
        }

    if include_details:
        # CRITICAL PRIVACY RULE: Never expose owner's private contact in public detail responses for agent-managed listings
        public_owner_obj = None
        if not is_agent_listing and (prop.owner_user or prop.owner_contact_name or prop.owner_contact_phone):
            public_owner_obj = {
                "id": prop.owner_user.id if prop.owner_user else None,
                "full_name": prop.owner_contact_name or (prop.owner_user.full_name if prop.owner_user else "Property Owner"),
                "phone": prop.owner_contact_phone or (prop.owner_user.phone if prop.owner_user else None),
                "email": prop.owner_contact_email or (prop.owner_user.email if prop.owner_user else None),
                "preferred_contact_method": prop.preferred_contact_method or "phone_whatsapp",
            }
        data.update(
            {
                "description": prop.description,
                "address": prop.address,
                "plot_area_sqft": prop.plot_area_sqft,
                "maintenance_monthly_inr": float(prop.maintenance_monthly_inr) if prop.maintenance_monthly_inr else None,
                "security_deposit_inr": float(prop.security_deposit_inr) if prop.security_deposit_inr else None,
                "parking_type": prop.parking_type,
                "facing": prop.facing,
                "floor_number": prop.floor_number,
                "total_floors": prop.total_floors,
                "property_age_years": prop.property_age_years,
                "nearby_schools": prop.nearby_schools,
                "nearby_hospitals": prop.nearby_hospitals,
                "nearby_shopping": prop.nearby_shopping,
                "nearby_transport": prop.nearby_transport,
                "video_url": prop.video_url,
                "builder": {
                    "id": prop.builder.id,
                    "company_name": prop.builder.company_name,
                    "slug": prop.builder.slug,
                    "rera_registration_no": prop.builder.rera_registration_no,
                    "rating": prop.builder.rating,
                    "established_year": prop.builder.established_year,
                }
                if prop.builder
                else None,
                "owner": public_owner_obj,
            }
        )
    return data


def _query_properties(
    db: Session,
    *,
    q: Optional[str] = None,
    region_id: Optional[int] = None,
    region_slug: Optional[str] = None,
    region: Optional[str] = None,
    locality_id: Optional[int] = None,
    locality_slug: Optional[str] = None,
    locality: Optional[str] = None,
    localities: Optional[str] = None,
    category: Optional[str] = None,
    property_group: Optional[str] = None,
    listing_type: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    bedrooms: Optional[int] = None,
    room_configuration: Optional[str] = None,
    bathrooms: Optional[int] = None,
    min_area: Optional[float] = None,
    max_area: Optional[float] = None,
    min_carpet_area: Optional[float] = None,
    furnishing_status: Optional[str] = None,
    has_parking: Optional[bool] = None,
    max_age: Optional[int] = None,
    building_age: Optional[str] = None,
    possession_status: Optional[str] = None,
    rera_registered: Optional[bool] = None,
    posted_by_type: Optional[str] = None,
    verified_only: Optional[bool] = None,
    featured: Optional[bool] = None,
    luxury: Optional[bool] = None,
    affordable: Optional[bool] = None,
    new_project: Optional[bool] = None,
    recently_launched: Optional[bool] = None,
    zero_brokerage: Optional[bool] = None,
    company_managed: Optional[bool] = None,
    is_resale: Optional[bool] = None,
    property_subtype: Optional[str] = None,
    status_filter: Optional[str] = None,
    min_lat: Optional[float] = None,
    max_lat: Optional[float] = None,
    min_lng: Optional[float] = None,
    max_lng: Optional[float] = None,
    sort_by: str = "newest",
    page: int = 1,
    page_size: int = 12,
    is_staff: bool = False,
) -> dict:
    # Enforce Bengaluru-only active marketplace
    stmt = select(Property).where(Property.deleted_at.is_(None), Property.city_name == "Bengaluru")

    if status_filter:
        if status_filter != "all" or not is_staff:
            stmt = stmt.where(Property.status == status_filter)
    elif not is_staff:
        stmt = stmt.where(Property.status.in_(["published", "verified", "reserved"]))

    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Property.title.ilike(term),
                Property.description.ilike(term),
                Property.locality.ilike(term),
                Property.region_name.ilike(term),
                Property.pincode.ilike(term),
                Property.property_code.ilike(term),
            )
        )

    if region_id is not None:
        stmt = stmt.where(Property.region_id == region_id)
    elif region_slug:
        reg = db.scalar(select(Region).where(Region.slug == region_slug.lower()))
        if reg:
            stmt = stmt.where(Property.region_id == reg.id)
        else:
            return {"items": [], "total": 0, "page": page, "page_size": page_size, "total_pages": 1}
    elif region:
        stmt = stmt.where(Property.region_name.ilike(f"%{region.strip()}%"))

    if locality_id is not None:
        stmt = stmt.where(Property.location_id == locality_id)
    elif locality_slug:
        loc = db.scalar(select(Location).where(Location.slug == locality_slug.lower(), Location.is_active.is_(True)))
        if loc:
            stmt = stmt.where(Property.location_id == loc.id)
        else:
            return {"items": [], "total": 0, "page": page, "page_size": page_size, "total_pages": 1}
    elif localities:
        names = [x.strip() for x in localities.split(",") if x.strip()]
        if names:
            stmt = stmt.where(or_(*[Property.locality.ilike(n) for n in names]))
    elif locality:
        stmt = stmt.where(Property.locality.ilike(f"%{locality.strip()}%"))

    if property_group == "commercial":
        stmt = stmt.where(Property.category == "commercial")
    elif property_group == "residential":
        stmt = stmt.where(Property.category.in_(RESIDENTIAL_CATEGORIES))
    elif not category and listing_type in {"buy", "rent"}:
        # Keep BUY and RENT views strictly residential unless commercial is explicitly requested
        stmt = stmt.where(Property.category.in_(RESIDENTIAL_CATEGORIES))

    if category:
        stmt = stmt.where(Property.category == category)
    if listing_type:
        stmt = stmt.where(Property.listing_type == listing_type)
    if min_price is not None:
        stmt = stmt.where(Property.price_inr >= min_price)
    if max_price is not None:
        stmt = stmt.where(Property.price_inr <= max_price)
    if bedrooms is not None:
        stmt = stmt.where(Property.bedrooms >= bedrooms)
    if room_configuration:
        rc = room_configuration.strip().upper()
        if rc == "1 BRK":
            rc = "1 RK"
        if rc in ("0 RK", "1 RK"):
            stmt = stmt.where(Property.room_configuration == rc)
        elif rc == "6+ BHK":
            stmt = stmt.where(or_(Property.room_configuration == "6+ BHK", Property.bedrooms >= 6))
        elif rc.endswith(" BHK"):
            try:
                num = int(rc.split()[0])
                stmt = stmt.where(
                    or_(
                        Property.room_configuration == rc,
                        and_(Property.room_configuration.is_(None), Property.bedrooms == num),
                    )
                )
            except ValueError:
                stmt = stmt.where(Property.room_configuration == rc)
        else:
            stmt = stmt.where(Property.room_configuration == rc)
    if bathrooms is not None:
        stmt = stmt.where(Property.bathrooms >= bathrooms)
    if min_area is not None:
        stmt = stmt.where(Property.built_up_area_sqft >= min_area)
    if max_area is not None:
        stmt = stmt.where(Property.built_up_area_sqft <= max_area)
    if min_carpet_area is not None:
        stmt = stmt.where(Property.carpet_area_sqft >= min_carpet_area)
    if furnishing_status:
        stmt = stmt.where(Property.furnishing_status == furnishing_status)
    if has_parking:
        stmt = stmt.where(Property.parking_count > 0)
    if max_age is not None:
        stmt = stmt.where(Property.property_age_years <= max_age)
    if building_age:
        stmt = stmt.where(Property.building_age == building_age)
    if possession_status:
        stmt = stmt.where(Property.possession_status == possession_status)
    if rera_registered is not None:
        stmt = stmt.where(Property.rera_registered.is_(rera_registered))
    if posted_by_type:
        stmt = stmt.where(Property.posted_by_type == posted_by_type)
    if verified_only:
        stmt = stmt.where(Property.is_verified.is_(True), Property.is_demo.is_(False))
    if featured:
        stmt = stmt.where(Property.is_featured.is_(True))
    if luxury:
        stmt = stmt.where(Property.is_luxury.is_(True))
    if affordable:
        stmt = stmt.where(Property.is_affordable.is_(True))
    if new_project:
        stmt = stmt.where(Property.is_new_project.is_(True))
    if recently_launched:
        stmt = stmt.where(Property.is_recently_launched.is_(True))
    if zero_brokerage:
        stmt = stmt.where(Property.is_zero_brokerage.is_(True))
    if company_managed is not None:
        stmt = stmt.where(Property.is_company_managed.is_(company_managed))
    if is_resale is not None:
        stmt = stmt.where(Property.is_resale.is_(is_resale))
    if property_subtype:
        stmt = stmt.where(Property.property_subtype == property_subtype)
    if all(v is not None for v in (min_lat, max_lat, min_lng, max_lng)):
        stmt = stmt.where(
            and_(
                Property.latitude >= min_lat,
                Property.latitude <= max_lat,
                Property.longitude >= min_lng,
                Property.longitude <= max_lng,
            )
        )

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_stmt) or 0

    if sort_by == "price_asc":
        stmt = stmt.order_by(Property.price_inr.asc())
    elif sort_by == "price_desc":
        stmt = stmt.order_by(Property.price_inr.desc())
    elif sort_by == "popularity":
        stmt = stmt.order_by(Property.views_count.desc(), Property.enquiries_count.desc())
    elif sort_by == "relevance":
        stmt = stmt.order_by(Property.is_featured.desc(), Property.views_count.desc(), Property.created_at.desc())
    else:
        stmt = stmt.order_by(Property.created_at.desc())

    offset = (page - 1) * page_size
    items = db.scalars(stmt.options(*property_eager_options()).offset(offset).limit(page_size)).all()

    return {
        "items": [serialize_property(p) for p in items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
    }


@router.get("/properties")
@router.get("/properties/bengaluru")
def search_properties(
    q: Optional[str] = None,
    region_id: Optional[int] = None,
    region_slug: Optional[str] = None,
    region: Optional[str] = None,
    locality_id: Optional[int] = None,
    locality_slug: Optional[str] = None,
    locality: Optional[str] = None,
    localities: Optional[str] = None,
    category: Optional[str] = None,
    property_group: Optional[str] = None,
    listing_type: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    bedrooms: Optional[int] = None,
    room_configuration: Optional[str] = None,
    bathrooms: Optional[int] = None,
    min_area: Optional[float] = None,
    max_area: Optional[float] = None,
    min_carpet_area: Optional[float] = None,
    furnishing_status: Optional[str] = None,
    has_parking: Optional[bool] = None,
    max_age: Optional[int] = None,
    building_age: Optional[str] = None,
    possession_status: Optional[str] = None,
    rera_registered: Optional[bool] = None,
    posted_by_type: Optional[str] = None,
    verified_only: Optional[bool] = None,
    featured: Optional[bool] = None,
    luxury: Optional[bool] = None,
    affordable: Optional[bool] = None,
    new_project: Optional[bool] = None,
    recently_launched: Optional[bool] = None,
    zero_brokerage: Optional[bool] = None,
    company_managed: Optional[bool] = None,
    is_resale: Optional[bool] = None,
    property_subtype: Optional[str] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    min_lat: Optional[float] = None,
    max_lat: Optional[float] = None,
    min_lng: Optional[float] = None,
    max_lng: Optional[float] = None,
    sort_by: str = Query(default="newest", pattern="^(newest|price_asc|price_desc|popularity|relevance)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    is_staff = bool(current_user and current_user.role and current_user.role.name in STAFF_ROLES)
    return _query_properties(
        db,
        q=q,
        region_id=region_id,
        region_slug=region_slug,
        region=region,
        locality_id=locality_id,
        locality_slug=locality_slug,
        locality=locality,
        localities=localities,
        category=category,
        property_group=property_group,
        listing_type=listing_type,
        min_price=min_price,
        max_price=max_price,
        bedrooms=bedrooms,
        room_configuration=room_configuration,
        bathrooms=bathrooms,
        min_area=min_area,
        max_area=max_area,
        min_carpet_area=min_carpet_area,
        furnishing_status=furnishing_status,
        has_parking=has_parking,
        max_age=max_age,
        building_age=building_age,
        possession_status=possession_status,
        rera_registered=rera_registered,
        posted_by_type=posted_by_type,
        verified_only=verified_only,
        featured=featured,
        luxury=luxury,
        affordable=affordable,
        new_project=new_project,
        recently_launched=recently_launched,
        zero_brokerage=zero_brokerage,
        company_managed=company_managed,
        is_resale=is_resale,
        property_subtype=property_subtype,
        status_filter=status_filter,
        min_lat=min_lat,
        max_lat=max_lat,
        min_lng=min_lng,
        max_lng=max_lng,
        sort_by=sort_by,
        page=page,
        page_size=page_size,
        is_staff=is_staff,
    )


@router.get("/properties/bengaluru/region/{region_ref}")
def properties_by_bengaluru_region(
    region_ref: str,
    listing_type: Optional[str] = None,
    category: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    bedrooms: Optional[int] = None,
    sort_by: str = Query(default="newest", pattern="^(newest|price_asc|price_desc|popularity|relevance)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    db: Session = Depends(get_db),
):
    if region_ref.isdigit():
        reg = db.get(Region, int(region_ref))
    else:
        reg = db.scalar(select(Region).where(Region.slug == region_ref.lower()))
    if not reg or not reg.is_active:
        raise HTTPException(status_code=404, detail="Bengaluru region not found")

    locs = db.scalars(
        select(Location).where(Location.region_id == reg.id, Location.is_active.is_(True)).order_by(Location.locality)
    ).all()
    loc_counts = dict(
        db.execute(
            select(Property.location_id, func.count(Property.id))
            .where(Property.deleted_at.is_(None), Property.region_id == reg.id, Property.status.in_(["published", "verified", "reserved"]))
            .group_by(Property.location_id)
        ).all()
    )

    result = _query_properties(
        db,
        region_id=reg.id,
        listing_type=listing_type,
        category=category,
        min_price=min_price,
        max_price=max_price,
        bedrooms=bedrooms,
        sort_by=sort_by,
        page=page,
        page_size=page_size,
    )
    result["region"] = {
        "id": reg.id,
        "name": reg.name,
        "slug": reg.slug,
        "description": reg.description,
        "image_url": reg.image_url,
        "latitude": reg.latitude,
        "longitude": reg.longitude,
        "locality_count": len(locs),
    }
    result["localities"] = [
        {
            "id": l.id,
            "locality": l.locality,
            "slug": l.slug,
            "pincode": l.pincode,
            "is_peripheral": l.is_peripheral,
            "property_count": loc_counts.get(l.id, 0),
        }
        for l in locs
    ]
    return result


@router.get("/properties/bengaluru/locality/{locality_ref}")
def properties_by_bengaluru_locality(
    locality_ref: str,
    listing_type: Optional[str] = None,
    category: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    bedrooms: Optional[int] = None,
    sort_by: str = Query(default="newest", pattern="^(newest|price_asc|price_desc|popularity|relevance)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
    db: Session = Depends(get_db),
):
    if locality_ref.isdigit():
        loc = db.get(Location, int(locality_ref))
    else:
        loc = db.scalar(select(Location).where(Location.slug == locality_ref.lower()))
    if not loc or not loc.is_active:
        raise HTTPException(status_code=404, detail="Bengaluru locality not found")

    result = _query_properties(
        db,
        locality_id=loc.id,
        listing_type=listing_type,
        category=category,
        min_price=min_price,
        max_price=max_price,
        bedrooms=bedrooms,
        sort_by=sort_by,
        page=page,
        page_size=page_size,
    )

    related = db.scalars(
        select(Location)
        .where(Location.region_id == loc.region_id, Location.id != loc.id, Location.is_active.is_(True))
        .order_by(Location.is_popular.desc(), Location.locality)
        .limit(10)
    ).all()

    result["locality"] = {
        "id": loc.id,
        "locality": loc.locality,
        "slug": loc.slug,
        "pincode": loc.pincode,
        "latitude": loc.latitude,
        "longitude": loc.longitude,
        "is_peripheral": loc.is_peripheral,
        "region_id": loc.region_id,
        "region_name": loc.region.name if loc.region else "",
        "region_slug": loc.region.slug if loc.region else "",
    }
    result["related_localities"] = [
        {"id": r.id, "locality": r.locality, "slug": r.slug, "pincode": r.pincode, "is_peripheral": r.is_peripheral}
        for r in related
    ]
    return result


@router.get("/properties/my-listings")
def my_listings(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = current_user.role.name if current_user.role else ""
    stmt = select(Property).where(Property.deleted_at.is_(None))
    if role not in STAFF_ROLES:
        agent = db.scalar(select(Agent).where(Agent.user_id == current_user.id))
        if agent:
            stmt = stmt.where(
                or_(
                    Property.created_by_user_id == current_user.id,
                    Property.owner_user_id == current_user.id,
                    Property.agent_id == agent.id,
                )
            )
        else:
            stmt = stmt.where(
                or_(
                    Property.created_by_user_id == current_user.id,
                    Property.owner_user_id == current_user.id,
                )
            )
    props = db.scalars(stmt.order_by(Property.created_at.desc())).all()
    return [serialize_property(p, include_private_owner=True) for p in props]


@router.get("/properties/{id_or_slug}")
def get_property_detail(
    id_or_slug: str,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if id_or_slug.isdigit():
        prop = db.scalar(select(Property).where(Property.id == int(id_or_slug), Property.deleted_at.is_(None)))
    else:
        prop = db.scalar(select(Property).where(Property.slug == id_or_slug, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    prop.views_count = (prop.views_count or 0) + 1
    db.commit()

    similar = db.scalars(
        select(Property)
        .where(
            Property.deleted_at.is_(None),
            Property.city_name == "Bengaluru",
            Property.id != prop.id,
            Property.status.in_(["published", "verified"]),
            or_(Property.region_id == prop.region_id, Property.category == prop.category),
        )
        .order_by(Property.is_featured.desc(), Property.views_count.desc())
        .limit(4)
    ).all()

    reviews = db.scalars(
        select(Review)
        .where(Review.property_id == prop.id, Review.is_approved.is_(True))
        .order_by(Review.created_at.desc())
        .limit(10)
    ).all()

    is_staff = bool(current_user and current_user.role and current_user.role.name in STAFF_ROLES)
    data = serialize_property(prop, include_details=True, include_private_owner=is_staff)
    data["similar_properties"] = [serialize_property(s) for s in similar]
    data["reviews"] = [
        {
            "id": r.id,
            "author_name": r.user.full_name if r.user else "User",
            "rating": r.rating,
            "title": r.title,
            "comment": r.comment,
            "created_at": r.created_at,
        }
        for r in reviews
    ]
    return data


@router.post("/properties", status_code=status.HTTP_201_CREATED)
@router.post("/properties/free-post", status_code=status.HTTP_201_CREATED)
def create_property(
    payload: PropertyCreate,
    request: Request,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    # Strictly enforce Bengaluru, Karnataka location hierarchy
    if payload.state_name.strip().lower() != "karnataka" or payload.city_name.strip().lower() != "bengaluru":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="INDIAN HOMES currently accepts property listings exclusively in Bengaluru, Karnataka.",
        )

    blr_city = db.scalar(select(City).where(City.slug == "bengaluru", City.is_active.is_(True)))
    if not blr_city:
        raise HTTPException(status_code=500, detail="Bengaluru city configuration missing")

    # Resolve locality (default to first active locality in region or Whitefield if omitted)
    loc: Optional[Location] = None
    if payload.location_id:
        loc = db.scalar(select(Location).where(Location.id == payload.location_id, Location.city_id == blr_city.id, Location.is_active.is_(True)))
    if not loc and payload.locality and payload.locality.strip():
        loc = db.scalar(
            select(Location).where(
                Location.city_id == blr_city.id,
                func.lower(Location.locality) == payload.locality.strip().lower(),
                Location.is_active.is_(True),
            )
        )
    if not loc and not (payload.locality and payload.locality.strip()):
        if payload.region_id:
            loc = db.scalar(select(Location).where(Location.region_id == payload.region_id, Location.is_active.is_(True)))
        if not loc:
            loc = db.scalar(select(Location).where(Location.city_id == blr_city.id, Location.is_active.is_(True)))
    if not loc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Locality '{payload.locality}' is not an active Bengaluru locality. Please select from the Bengaluru location directory.",
        )

    # Resolve & validate Region-Locality pair (prevent invalid combinations)
    reg: Optional[Region] = None
    if payload.region_id:
        reg = db.scalar(select(Region).where(Region.id == payload.region_id, Region.city_id == blr_city.id, Region.is_active.is_(True)))
        if not reg:
            raise HTTPException(status_code=400, detail="Invalid Bengaluru region selected")
        if loc.region_id != reg.id:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid region-locality combination: '{loc.locality}' does not belong to '{reg.name}'.",
            )
    elif payload.region_name:
        reg = db.scalar(
            select(Region).where(
                Region.city_id == blr_city.id,
                func.lower(Region.name) == payload.region_name.strip().lower(),
                Region.is_active.is_(True),
            )
        )
        if not reg:
            raise HTTPException(status_code=400, detail=f"Unknown Bengaluru region '{payload.region_name}'")
        if loc.region_id != reg.id:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid region-locality combination: '{loc.locality}' does not belong to '{reg.name}'.",
            )
    else:
        reg = db.get(Region, loc.region_id) if loc.region_id else None

    if not reg:
        raise HTTPException(status_code=400, detail="A valid Bengaluru region is required")

    # Validate Bengaluru PIN code if explicitly supplied
    clean_pin = (payload.pincode or "").strip()
    if clean_pin and not re.match(r"^(560|561|562)\d{3}$", clean_pin):
        raise HTTPException(
            status_code=400,
            detail="Please enter a valid 6-digit Bengaluru PIN code (starting with 560, 561, or 562).",
        )

    role_name = (current_user.role.name if (current_user and current_user.role) else "owner")
    # Prevent agents from falsely classifying listings as owner-direct zero brokerage
    if role_name == "agent" and (payload.is_zero_brokerage or payload.posted_by_type == "owner"):
        raise HTTPException(
            status_code=400,
            detail="Real Estate Agents cannot classify listings as owner-direct Zero Brokerage.",
        )

    # Automated duplicate check (same submitter + same title + same locality)
    if current_user and payload.title.strip():
        dup = db.scalar(
            select(Property.id).where(
                or_(
                    Property.created_by_user_id == current_user.id,
                    Property.owner_user_id == current_user.id,
                ),
                Property.location_id == loc.id,
                func.lower(Property.title) == payload.title.strip().lower(),
                Property.deleted_at.is_(None),
            )
        )
        if dup:
            raise HTTPException(status_code=409, detail="A listing with this exact title already exists in this locality.")

    # Free Property Posting: Publish immediately unless explicitly saved as draft
    initial_status = "published" if payload.status != "draft" else "draft"

    # Strict 4-role ownership, agent assignment, and public contact routing
    created_by_user_id = current_user.id if current_user else None
    owner_user_id: Optional[int] = current_user.id if current_user else None
    agent_id: Optional[int] = None
    listing_contact_user_id: Optional[int] = current_user.id if current_user else None
    listing_contact_type = "owner"
    effective_posted_by = payload.posted_by_type

    if role_name == "agent" and current_user:
        # Authorized agent posting: require active account + verified/valid mobile number
        if not current_user.is_active or current_user.is_suspended:
            raise HTTPException(status_code=403, detail="Your agent account is inactive or suspended.")
        agent_phone = current_user.phone or current_user.normalized_mobile
        if not _clean_tel_number(agent_phone):
            raise HTTPException(
                status_code=400,
                detail="A valid verified agent mobile number is required before posting a property as an agent.",
            )
        agent = db.scalar(select(Agent).where(Agent.user_id == current_user.id))
        if not agent:
            agent = Agent(
                user_id=current_user.id,
                agency_name="Indian Homes Properties",
                operating_cities="Bengaluru",
                is_verified=bool(current_user.is_verified),
            )
            db.add(agent)
            db.flush()
        if not agent.agent_code:
            agent.agent_code = f"IH-AGT-{agent.id:04d}"
            db.flush()

        agent_id = agent.id
        effective_posted_by = "agent"
        listing_contact_type = "agent"
        listing_contact_user_id = current_user.id
        # Separate owner from agent: do NOT assign the agent as owner_user_id
        owner_user_id = None
        zero_brok = False
    elif role_name in STAFF_ROLES and payload.agent_id:
        assigned_agent = db.get(Agent, payload.agent_id)
        if not assigned_agent or not assigned_agent.user:
            raise HTTPException(status_code=400, detail="Assigned agent not found.")
        if not _clean_tel_number(assigned_agent.user.phone or assigned_agent.user.normalized_mobile):
            raise HTTPException(status_code=400, detail="Assigned agent must have a valid mobile number.")
        agent_id = assigned_agent.id
        effective_posted_by = "agent"
        listing_contact_type = "agent"
        listing_contact_user_id = assigned_agent.user_id
        zero_brok = False
    else:
        # Non-agents cannot spoof agent_id or post as an agent
        if payload.posted_by_type == "agent" and role_name not in STAFF_ROLES:
            effective_posted_by = "owner"
        if role_name == "builder" or effective_posted_by == "builder":
            listing_contact_type = "builder"
        else:
            listing_contact_type = "owner"
        zero_brok = payload.is_zero_brokerage or (
            role_name in {"owner", "buyer", "tenant"} and effective_posted_by in {"owner", "buyer", "tenant"}
        )

    final_title = payload.title.strip() or f"{payload.bedrooms or ''} {'BHK ' if payload.bedrooms else ''}{payload.category.replace('_', ' ').title()} in {loc.locality}, Bengaluru".strip()
    final_desc = payload.description.strip() or f"Property available in {loc.locality}, {reg.name}, Bengaluru ({loc.pincode})."
    final_price = payload.price_inr if payload.price_inr > 0 else (35000 if payload.listing_type in {"rent", "pg", "flatmate"} else 9500000)
    final_area = payload.built_up_area_sqft if payload.built_up_area_sqft > 0 else (payload.plot_area_sqft or 1200)

    # For agent-posted listings, owner_contact_* stores internal owner details only
    if listing_contact_type == "agent":
        stored_owner_name = payload.owner_contact_name.strip() if payload.owner_contact_name else None
        stored_owner_phone = payload.owner_contact_phone.strip() if payload.owner_contact_phone else None
        stored_owner_email = payload.owner_contact_email.strip() if payload.owner_contact_email else None
    else:
        stored_owner_name = payload.owner_contact_name or (current_user.full_name if current_user else "Property Owner")
        stored_owner_phone = payload.owner_contact_phone or (current_user.phone if current_user else None)
        stored_owner_email = payload.owner_contact_email or (current_user.email if current_user else None)

    is_new_proj = bool(payload.is_new_project or payload.post_category == "sale_new_projects")
    extra_specs_json = json.dumps(payload.extra_specs) if payload.extra_specs else None

    prop = Property(
        property_code=f"IH-BLR-{uuid.uuid4().hex[:6].upper()}",
        slug=slugify(f"{final_title}-{loc.locality}-bengaluru"),
        title=final_title,
        description=final_desc,
        listing_type=payload.listing_type,
        category=payload.category,
        post_category=payload.post_category,
        posted_by_type=effective_posted_by,
        listing_contact_type=listing_contact_type,
        status=initial_status,
        is_luxury=final_price >= 20000000 and payload.listing_type == "buy",
        is_affordable=final_price <= 9000000 and payload.listing_type == "buy",
        is_new_project=is_new_proj,
        is_recently_launched=payload.is_recently_launched or is_new_proj,
        is_zero_brokerage=zero_brok,
        is_free_listing=True,
        is_company_managed=bool(payload.is_company_managed) if role_name in STAFF_ROLES else False,
        is_resale=bool(payload.is_resale),
        is_verified=False,
        property_subtype=payload.property_subtype,
        project_name=payload.project_name.strip() if payload.project_name else None,
        bachelors_allowed=payload.bachelors_allowed,
        meals_included=payload.meals_included,
        plot_length_ft=payload.plot_length_ft,
        plot_breadth_ft=payload.plot_breadth_ft,
        washrooms=payload.washrooms,
        extra_specs=extra_specs_json,
        preferred_tenants=payload.preferred_tenants,
        owner_contact_name=stored_owner_name,
        owner_contact_phone=stored_owner_phone,
        owner_contact_email=stored_owner_email,
        preferred_contact_method=payload.preferred_contact_method or "phone_whatsapp",
        state_id=blr_city.state_id,
        city_id=blr_city.id,
        region_id=reg.id,
        location_id=loc.id,
        state_name="Karnataka",
        city_name="Bengaluru",
        region_name=reg.name,
        locality=loc.locality,
        address=payload.address or f"{loc.locality}, {reg.name}, Bengaluru, Karnataka {loc.pincode}",
        pincode=clean_pin or loc.pincode,
        latitude=payload.latitude if payload.latitude is not None else loc.latitude,
        longitude=payload.longitude if payload.longitude is not None else loc.longitude,
        price_inr=final_price,
        price_display=format_inr(final_price, payload.listing_type),
        price_per_sqft=round(final_price / final_area, 2) if final_area > 0 else None,
        maintenance_monthly_inr=payload.maintenance_monthly_inr,
        security_deposit_inr=payload.security_deposit_inr,
        bedrooms=payload.bedrooms,
        room_configuration=(
            None
            if not payload.room_configuration or payload.room_configuration.strip().lower() == "not applicable"
            else ("1 RK" if payload.room_configuration.strip().upper() == "1 BRK" else payload.room_configuration.strip().upper())
        ),
        bathrooms=payload.bathrooms,
        balconies=payload.balconies,
        built_up_area_sqft=final_area,
        carpet_area_sqft=payload.carpet_area_sqft or (round(final_area * 0.78, 1) if payload.category != "plot" else None),
        plot_area_sqft=payload.plot_area_sqft,
        furnishing_status=payload.furnishing_status,
        parking_count=payload.parking_count,
        parking_type=payload.parking_type,
        facing=payload.facing,
        floor_number=payload.floor_number,
        total_floors=payload.total_floors,
        property_age_years=BUILDING_AGE_TO_YEARS.get(payload.building_age, payload.property_age_years) if payload.building_age else payload.property_age_years,
        building_age=payload.building_age or _age_years_to_label(payload.property_age_years),
        possession_status=payload.possession_status,
        rera_registered=payload.rera_registered or bool(payload.rera_number and payload.rera_number.strip()),
        rera_number=payload.rera_number.strip() if payload.rera_number else None,
        nearby_schools=payload.nearby_schools,
        nearby_hospitals=payload.nearby_hospitals,
        nearby_shopping=payload.nearby_shopping,
        nearby_transport=payload.nearby_transport,
        video_url=payload.video_url,
        created_by_user_id=created_by_user_id,
        owner_user_id=owner_user_id,
        agent_id=agent_id,
        listing_contact_user_id=listing_contact_user_id,
        builder_id=payload.builder_id,
    )
    db.add(prop)
    db.flush()

    for idx, url in enumerate(payload.image_urls[:MAX_PROPERTY_PHOTOS]):
        db.add(PropertyImage(property_id=prop.id, image_url=url, is_primary=(idx == 0), sort_order=idx))

    for name in payload.amenity_names:
        am = db.scalar(select(Amenity).where(func.lower(Amenity.name) == name.lower()))
        if not am:
            am = Amenity(name=name.strip(), category="general")
            db.add(am)
            db.flush()
        db.add(PropertyAmenity(property_id=prop.id, amenity_id=am.id))

    if current_user:
        send_notification(
            db,
            user_id=current_user.id,
            event_type="property_submitted",
            title=f"Property Posted: {prop.title}",
            message=f"Your property ({prop.property_code}) in {loc.locality}, Bengaluru has been saved with status '{prop.status}'.",
            action_url=f"/property/{prop.slug}",
        )

    log_audit(
        db,
        user_id=current_user.id if current_user else None,
        action="property.create",
        entity_type="property",
        entity_id=prop.id,
        details=f"Created Bengaluru property {prop.property_code} in {loc.locality}, {reg.name} ({prop.status}, contact={listing_contact_type})",
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(prop)
    return serialize_property(prop, include_details=True, include_private_owner=bool(current_user))


def _assert_can_manage_property(user: User, prop: Property, db: Session):
    role_name = user.role.name if user.role else ""
    if role_name in STAFF_ROLES:
        return
    if prop.created_by_user_id == user.id or prop.owner_user_id == user.id:
        return
    agent = db.scalar(select(Agent).where(Agent.user_id == user.id))
    if agent and prop.agent_id == agent.id:
        return
    raise HTTPException(status_code=403, detail="You do not have permission to manage this property")


@router.put("/properties/{property_id}")
def update_property(
    property_id: int,
    payload: PropertyUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prop = db.scalar(select(Property).where(Property.id == property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    _assert_can_manage_property(current_user, prop, db)

    updates = payload.model_dump(exclude_unset=True)
    role_name = current_user.role.name if current_user.role else ""
    if "is_featured" in updates and role_name not in STAFF_ROLES:
        updates.pop("is_featured")
    if "is_company_managed" in updates and role_name not in STAFF_ROLES:
        updates.pop("is_company_managed")
    if "agent_id" in updates and role_name not in STAFF_ROLES:
        updates.pop("agent_id")
    if "extra_specs" in updates:
        raw_specs = updates.pop("extra_specs")
        if raw_specs is not None:
            prop.extra_specs = json.dumps(raw_specs)
    if "building_age" in updates and updates["building_age"]:
        if "property_age_years" not in updates and updates["building_age"] in BUILDING_AGE_TO_YEARS:
            updates["property_age_years"] = BUILDING_AGE_TO_YEARS[updates["building_age"]]
    elif "property_age_years" in updates and updates["property_age_years"] is not None:
        updates["building_age"] = _age_years_to_label(updates["property_age_years"])
    if "status" in updates and role_name not in STAFF_ROLES:
        # Owners may only transition to sold/rented/published via edit
        if updates["status"] not in {"published", "sold", "rented", "draft"}:
            updates.pop("status")

    amenity_names = updates.pop("amenity_names", None)

    # Validate Bengaluru region/locality pairing if location is updated
    new_region_id = updates.get("region_id", prop.region_id)
    new_location_id = updates.get("location_id", prop.location_id)
    if "region_id" in updates or "location_id" in updates:
        if new_region_id and new_location_id:
            reg = db.get(Region, new_region_id)
            loc = db.get(Location, new_location_id)
            if not reg or not loc or loc.region_id != reg.id:
                raise HTTPException(status_code=400, detail="Selected locality does not belong to the selected Bengaluru region")
            prop.region_id = reg.id
            prop.region_name = reg.name
            prop.location_id = loc.id
            prop.locality = loc.locality
            if not updates.get("pincode"):
                prop.pincode = loc.pincode
            updates.pop("region_id", None)
            updates.pop("location_id", None)

    for k, v in updates.items():
        setattr(prop, k, v)

    if any(k in updates for k in ("price_inr", "listing_type", "built_up_area_sqft")):
        prop.price_display = format_inr(float(prop.price_inr), prop.listing_type)
        if prop.built_up_area_sqft and prop.built_up_area_sqft > 0:
            prop.price_per_sqft = round(float(prop.price_inr) / prop.built_up_area_sqft, 2)

    if amenity_names is not None:
        existing_links = db.scalars(select(PropertyAmenity).where(PropertyAmenity.property_id == prop.id)).all()
        for link in existing_links:
            db.delete(link)
        db.flush()
        for name in amenity_names:
            clean = name.strip()
            if not clean:
                continue
            am = db.scalar(select(Amenity).where(func.lower(Amenity.name) == clean.lower()))
            if not am:
                am = Amenity(name=clean, category="general")
                db.add(am)
                db.flush()
            db.add(PropertyAmenity(property_id=prop.id, amenity_id=am.id))

    log_audit(db, user_id=current_user.id, action="property.update", entity_type="property", entity_id=prop.id)
    db.commit()
    db.refresh(prop)
    return serialize_property(prop, include_details=True)


@router.delete("/properties/{property_id}")
def delete_property(
    property_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prop = db.scalar(select(Property).where(Property.id == property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    _assert_can_manage_property(current_user, prop, db)
    prop.deleted_at = datetime.now(timezone.utc)
    prop.status = "archived"
    log_audit(db, user_id=current_user.id, action="property.delete", entity_type="property", entity_id=prop.id)
    db.commit()
    return {"message": "Property archived successfully"}


@router.post("/properties/{property_id}/moderate")
def moderate_property(
    property_id: int,
    payload: PropertyModeration,
    current_user: User = Depends(require_roles("super_admin", "admin", "property_manager")),
    db: Session = Depends(get_db),
):
    prop = db.scalar(select(Property).where(Property.id == property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    if payload.action in {"approve", "publish"}:
        if not prop.region_id or not prop.location_id:
            raise HTTPException(status_code=400, detail="Property must have a valid Bengaluru region and locality before publication")
        prop.status = "published"
        prop.approved_by_id = current_user.id
        prop.rejection_reason = None
    elif payload.action == "verify":
        if prop.is_demo:
            raise HTTPException(status_code=400, detail="DEMO listings cannot be marked as verified real-world listings")
        prop.status = "verified"
        prop.is_verified = True
        prop.approved_by_id = current_user.id
    elif payload.action == "reject":
        prop.status = "rejected"
        prop.rejection_reason = payload.reason or "Does not meet listing guidelines"
    elif payload.action == "request_corrections":
        prop.status = "pending_approval"
        prop.rejection_reason = payload.reason or "Corrections requested by admin"
    elif payload.action in {"unpublish", "hide", "suspend"}:
        prop.status = "archived" if payload.action == "suspend" else "draft"
    elif payload.action == "toggle_zero_brokerage":
        prop.is_zero_brokerage = not prop.is_zero_brokerage
    elif payload.action == "toggle_recently_launched":
        prop.is_recently_launched = not prop.is_recently_launched
    elif payload.action == "toggle_company_managed":
        prop.is_company_managed = not prop.is_company_managed
    elif payload.action == "toggle_resale":
        prop.is_resale = not prop.is_resale

    if prop.owner_user_id:
        send_notification(
            db,
            user_id=prop.owner_user_id,
            event_type="property_approval",
            title=f"Listing Update: {prop.title}",
            message=f"Your property status is now '{prop.status}'. {payload.reason or ''}".strip(),
            action_url=f"/property/{prop.slug}",
        )
    log_audit(
        db,
        user_id=current_user.id,
        action=f"property.{payload.action}",
        entity_type="property",
        entity_id=prop.id,
        details=payload.reason,
    )
    db.commit()
    return serialize_property(prop)


@router.post("/properties/{property_id}/images", status_code=status.HTTP_201_CREATED)
async def upload_property_image(
    property_id: int,
    file: UploadFile = File(...),
    caption: Optional[str] = None,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    prop = db.scalar(select(Property).where(Property.id == property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    if prop.owner_user_id is not None or prop.created_by_user_id is not None:
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required to upload images to this property")
        _assert_can_manage_property(current_user, prop, db)

    existing_count = db.scalar(select(func.count(PropertyImage.id)).where(PropertyImage.property_id == property_id)) or 0
    if existing_count >= MAX_PROPERTY_PHOTOS:
        raise HTTPException(status_code=400, detail=f"Maximum {MAX_PROPERTY_PHOTOS} photos allowed per property.")

    ext_by_mime = {
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "image/gif": ".gif",
        "image/avif": ".avif",
    }
    ext = ext_by_mime.get((file.content_type or "").lower())
    if not ext and file.filename:
        suffix = Path(file.filename).suffix.lower()
        if suffix in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"}:
            ext = ".jpg" if suffix == ".jpeg" else suffix
    if not ext:
        raise HTTPException(status_code=400, detail="Only JPG, PNG, WEBP, GIF, and AVIF images are allowed")

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit")
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Empty image file")

    filename = f"prop_{property_id}_{uuid.uuid4().hex[:10]}{ext}"
    try:
        upload_dir = Path(settings.UPLOAD_DIR) / "properties"
        upload_dir.mkdir(parents=True, exist_ok=True)
        (upload_dir / filename).write_bytes(content)
    except OSError:
        # On read-only serverless filesystems (e.g. Vercel), image_data in PostgreSQL is the durable store
        pass

    mime_by_ext = {
        ".jpg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".gif": "image/gif",
        ".avif": "image/avif",
    }
    resolved_mime = (file.content_type or "").lower() or mime_by_ext.get(ext, "image/jpeg")
    clean_caption = caption.strip() if caption and caption.strip() else None

    img = PropertyImage(
        property_id=property_id,
        image_url=f"/uploads/properties/{filename}",
        caption=clean_caption,
        mime_type=resolved_mime,
        image_data=content,
        is_primary=(existing_count == 0),
        sort_order=existing_count,
    )
    db.add(img)
    db.commit()
    db.refresh(img)
    return {"id": img.id, "image_url": img.image_url, "is_primary": img.is_primary, "sort_order": img.sort_order}


@router.delete("/properties/{property_id}/images/{image_id}")
def delete_property_image(
    property_id: int,
    image_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prop = db.scalar(select(Property).where(Property.id == property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    _assert_can_manage_property(current_user, prop, db)

    img = db.scalar(select(PropertyImage).where(PropertyImage.id == image_id, PropertyImage.property_id == property_id))
    if not img:
        raise HTTPException(status_code=404, detail="Image not found")
    was_primary = img.is_primary
    db.delete(img)
    db.flush()
    if was_primary:
        next_img = db.scalar(
            select(PropertyImage).where(PropertyImage.property_id == property_id).order_by(PropertyImage.sort_order.asc())
        )
        if next_img:
            next_img.is_primary = True
    db.commit()
    return {"deleted": True, "image_id": image_id}


@router.put("/properties/{property_id}/images/reorder")
def reorder_property_images(
    property_id: int,
    payload: PropertyImageReorderRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prop = db.scalar(select(Property).where(Property.id == property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    _assert_can_manage_property(current_user, prop, db)

    images = db.scalars(
        select(PropertyImage).where(PropertyImage.property_id == property_id).order_by(PropertyImage.sort_order.asc(), PropertyImage.id.asc())
    ).all()
    by_id = {img.id: img for img in images}
    order_pos = 0
    seen: set[int] = set()
    for img_id in payload.image_ids:
        if img_id in by_id and img_id not in seen:
            by_id[img_id].sort_order = order_pos
            by_id[img_id].is_primary = order_pos == 0
            seen.add(img_id)
            order_pos += 1
    for img in images:
        if img.id not in seen:
            img.sort_order = order_pos
            img.is_primary = order_pos == 0
            order_pos += 1

    db.commit()
    return {
        "reordered": True,
        "images": [
            {"id": img.id, "image_url": img.image_url, "caption": img.caption, "is_primary": img.is_primary, "sort_order": img.sort_order}
            for img in sorted(images, key=lambda x: (x.sort_order, x.id))
        ],
    }


# --- Wishlist ---
@router.get("/wishlist")
def get_wishlist(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Wishlist).where(Wishlist.user_id == current_user.id).order_by(Wishlist.created_at.desc())).all()
    return [serialize_property(w.property) for w in rows if w.property and w.property.deleted_at is None]


@router.post("/wishlist/{property_id}")
def toggle_wishlist(property_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prop = db.scalar(select(Property).where(Property.id == property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    existing = db.scalar(select(Wishlist).where(Wishlist.user_id == current_user.id, Wishlist.property_id == property_id))
    if existing:
        db.delete(existing)
        db.commit()
        return {"wishlisted": False, "property_id": property_id, "message": "Removed from wishlist"}
    try:
        db.add(Wishlist(user_id=current_user.id, property_id=property_id))
        db.commit()
    except IntegrityError:
        db.rollback()
    return {"wishlisted": True, "property_id": property_id, "message": "Added to wishlist"}


@router.delete("/wishlist/{property_id}")
def remove_from_wishlist(property_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    existing = db.scalar(select(Wishlist).where(Wishlist.user_id == current_user.id, Wishlist.property_id == property_id))
    if existing:
        db.delete(existing)
        db.commit()
    return {"wishlisted": False, "property_id": property_id, "message": "Removed from wishlist"}


# --- Property Comparison ---
@router.get("/compare")
def get_compare_list(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(PropertyComparison).where(PropertyComparison.user_id == current_user.id).order_by(PropertyComparison.created_at.desc())
    ).all()
    return [serialize_property(r.property, include_details=True) for r in rows if r.property and r.property.deleted_at is None]


@router.post("/compare/{property_id}")
def toggle_compare(property_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    prop = db.scalar(select(Property).where(Property.id == property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    existing = db.scalar(
        select(PropertyComparison).where(PropertyComparison.user_id == current_user.id, PropertyComparison.property_id == property_id)
    )
    if existing:
        db.delete(existing)
        db.commit()
        return {"compared": False, "property_id": property_id}
    count = db.scalar(select(func.count(PropertyComparison.id)).where(PropertyComparison.user_id == current_user.id)) or 0
    if count >= 4:
        raise HTTPException(status_code=400, detail="You can compare up to 4 properties at a time")
    db.add(PropertyComparison(user_id=current_user.id, property_id=property_id))
    db.commit()
    return {"compared": True, "property_id": property_id}


# --- Reviews ---
@router.post("/reviews", status_code=status.HTTP_201_CREATED)
def create_review(payload: ReviewCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not payload.property_id and not payload.agent_id:
        raise HTTPException(status_code=400, detail="Either property_id or agent_id is required")
    rev = Review(
        user_id=current_user.id,
        property_id=payload.property_id,
        agent_id=payload.agent_id,
        rating=payload.rating,
        title=payload.title,
        comment=payload.comment,
    )
    db.add(rev)
    if payload.agent_id:
        agent = db.get(Agent, payload.agent_id)
        if agent:
            avg_rating = db.scalar(select(func.avg(Review.rating)).where(Review.agent_id == agent.id))
            cnt = db.scalar(select(func.count(Review.id)).where(Review.agent_id == agent.id)) or 0
            agent.rating = round(float(avg_rating or payload.rating), 2)
            agent.review_count = cnt + 1
    db.commit()
    db.refresh(rev)
    return {"id": rev.id, "rating": rev.rating, "comment": rev.comment, "created_at": rev.created_at}


# --- Owner Lifecycle Actions (Mark Sold / Rented / Renew) ---
@router.post("/properties/{property_id}/owner-status")
def owner_update_status(
    property_id: int,
    payload: OwnerPropertyStatusUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prop = db.scalar(select(Property).where(Property.id == property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    _assert_can_manage_property(current_user, prop, db)

    if payload.action == "mark_sold":
        prop.status = "sold"
    elif payload.action == "mark_rented":
        prop.status = "rented"
    elif payload.action == "renew":
        prop.status = "published"
        prop.updated_at = datetime.now(timezone.utc)
    elif payload.action == "archive":
        prop.status = "archived"

    log_audit(db, user_id=current_user.id, action=f"property.{payload.action}", entity_type="property", entity_id=prop.id)
    db.commit()
    return serialize_property(prop)


# --- Report Suspicious / Fraudulent Property ---
@router.post("/properties/{property_id}/report", status_code=status.HTTP_201_CREATED)
def report_property(
    property_id: int,
    payload: PropertyReportCreate,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    prop = db.scalar(select(Property).where(Property.id == property_id, Property.deleted_at.is_(None)))
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    rep = PropertyReport(
        property_id=prop.id,
        reporter_user_id=current_user.id if current_user else None,
        reason=payload.reason.strip(),
        details=payload.details,
        status="open",
    )
    db.add(rep)
    prop.reports_count = (prop.reports_count or 0) + 1
    log_audit(
        db,
        user_id=current_user.id if current_user else None,
        action="property.report",
        entity_type="property",
        entity_id=prop.id,
        details=payload.reason,
    )
    db.commit()
    return {"id": rep.id, "property_id": prop.id, "reports_count": prop.reports_count, "message": "Report submitted for admin review."}
