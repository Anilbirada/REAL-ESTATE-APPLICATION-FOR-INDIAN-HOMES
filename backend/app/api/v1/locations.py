import re
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.orm import Session, selectinload

from app.db.session import get_db
from app.core.deps import require_roles, ADMIN_ROLES
from app.models.users import User
from app.models.locations import State, City, Region, Location
from app.models.properties import Amenity, Property, Review
from app.models.actors import Agent, Builder
from app.models.system import WebsiteBanner, AuditLog
from app.schemas.schemas import LocalityCreate, LocalityUpdate
from app.services.audit import log_audit
from app.services.ttl_cache import cached_call, invalidate_prefix

router = APIRouter(tags=["Locations & Directory"])


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _get_bengaluru_city(db: Session) -> City:
    city = db.scalar(select(City).where(City.slug == "bengaluru"))
    if not city:
        raise HTTPException(status_code=404, detail="Bengaluru city record not initialized")
    return city


def _serialize_locality(loc: Location, prop_count: int = 0) -> dict:
    return {
        "id": loc.id,
        "locality": loc.locality,
        "slug": loc.slug or _slugify(loc.locality),
        "pincode": loc.pincode,
        "city_id": loc.city_id,
        "city_name": loc.city.name if loc.city else "Bengaluru",
        "region_id": loc.region_id,
        "region_name": loc.region.name if loc.region else "",
        "region_slug": loc.region.slug if loc.region else "",
        "latitude": loc.latitude,
        "longitude": loc.longitude,
        "is_peripheral": loc.is_peripheral,
        "is_popular": loc.is_popular,
        "is_active": loc.is_active,
        "property_count": prop_count,
    }


@router.get("/locations/states")
def list_states(include_inactive: bool = False, db: Session = Depends(get_db)):
    q = select(State)
    if not include_inactive:
        q = q.where(State.is_active.is_(True))
    states = db.scalars(q.order_by(State.name)).all()
    return [
        {"id": s.id, "name": s.name, "code": s.code, "is_union_territory": s.is_union_territory, "is_active": s.is_active}
        for s in states
    ]


@router.get("/locations/cities")
def list_cities(
    state_id: Optional[int] = None,
    popular_only: bool = False,
    include_inactive: bool = False,
    db: Session = Depends(get_db),
):
    q = select(City)
    if not include_inactive:
        q = q.where(City.is_active.is_(True))
    if state_id:
        q = q.where(City.state_id == state_id)
    if popular_only:
        q = q.where(City.is_popular.is_(True))
    cities = db.scalars(q.order_by(City.is_popular.desc(), City.name)).all()

    counts = dict(
        db.execute(
            select(Property.city_name, func.count(Property.id))
            .where(Property.deleted_at.is_(None), Property.status.in_(["published", "verified", "reserved"]))
            .group_by(Property.city_name)
        ).all()
    )
    return [
        {
            "id": c.id,
            "name": c.name,
            "slug": c.slug,
            "state_id": c.state_id,
            "state_name": c.state.name if c.state else "Karnataka",
            "latitude": c.latitude,
            "longitude": c.longitude,
            "is_popular": c.is_popular,
            "is_active": c.is_active,
            "image_url": c.image_url,
            "property_count": counts.get(c.name, 0),
        }
        for c in cities
    ]


@router.get("/locations/bengaluru/regions")
def list_bengaluru_regions(include_localities: bool = False, db: Session = Depends(get_db)):
    if not include_localities:
        return cached_call("public:blr_regions:summary", 120.0, lambda: _query_bengaluru_regions(False, db))
    return _query_bengaluru_regions(True, db)


def _query_bengaluru_regions(include_localities: bool, db: Session):
    blr = _get_bengaluru_city(db)
    regions = db.scalars(
        select(Region).where(Region.city_id == blr.id, Region.is_active.is_(True)).order_by(Region.sort_order, Region.name)
    ).all()

    prop_counts = dict(
        db.execute(
            select(Property.region_id, func.count(Property.id))
            .where(
                Property.deleted_at.is_(None),
                Property.city_id == blr.id,
                Property.status.in_(["published", "verified", "reserved"]),
            )
            .group_by(Property.region_id)
        ).all()
    )
    loc_counts = dict(
        db.execute(
            select(Location.region_id, func.count(Location.id))
            .where(Location.city_id == blr.id, Location.is_active.is_(True))
            .group_by(Location.region_id)
        ).all()
    )

    loc_prop_counts = {}
    if include_localities:
        loc_prop_counts = dict(
            db.execute(
                select(Property.location_id, func.count(Property.id))
                .where(
                    Property.deleted_at.is_(None),
                    Property.city_id == blr.id,
                    Property.status.in_(["published", "verified", "reserved"]),
                )
                .group_by(Property.location_id)
            ).all()
        )

    result = []
    for r in regions:
        item = {
            "id": r.id,
            "name": r.name,
            "slug": r.slug,
            "description": r.description,
            "image_url": r.image_url,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "sort_order": r.sort_order,
            "property_count": prop_counts.get(r.id, 0),
            "locality_count": loc_counts.get(r.id, 0),
        }
        if include_localities:
            locs = db.scalars(
                select(Location)
                .options(selectinload(Location.city), selectinload(Location.region))
                .where(Location.region_id == r.id, Location.is_active.is_(True))
                .order_by(Location.locality)
            ).all()
            item["localities"] = [_serialize_locality(l, loc_prop_counts.get(l.id, 0)) for l in locs]
        result.append(item)
    return result


@router.get("/locations/bengaluru/localities")
def list_bengaluru_localities(
    q: Optional[str] = None,
    region_id: Optional[int] = None,
    region_slug: Optional[str] = None,
    popular_only: bool = False,
    include_inactive: bool = False,
    db: Session = Depends(get_db),
):
    is_default_query = not any([q, region_id, region_slug, popular_only, include_inactive])
    if is_default_query:
        return cached_call("public:blr_localities:all", 300.0, lambda: _query_bengaluru_localities(db=db))
    return _query_bengaluru_localities(
        q=q, region_id=region_id, region_slug=region_slug, popular_only=popular_only, include_inactive=include_inactive, db=db
    )


def _query_bengaluru_localities(
    q: Optional[str] = None,
    region_id: Optional[int] = None,
    region_slug: Optional[str] = None,
    popular_only: bool = False,
    include_inactive: bool = False,
    db: Session = None,
):
    blr = _get_bengaluru_city(db)
    stmt = select(Location).where(Location.city_id == blr.id)
    if not include_inactive:
        stmt = stmt.where(Location.is_active.is_(True))
    if region_id:
        stmt = stmt.where(Location.region_id == region_id)
    if region_slug:
        reg = db.scalar(select(Region).where(Region.slug == region_slug.lower()))
        if reg:
            stmt = stmt.where(Location.region_id == reg.id)
        else:
            return []
    if popular_only:
        stmt = stmt.where(Location.is_popular.is_(True))
    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where((Location.locality.ilike(term)) | (Location.pincode.ilike(term)))

    locs = db.scalars(
        stmt.options(selectinload(Location.city), selectinload(Location.region)).order_by(Location.locality)
    ).all()
    counts = dict(
        db.execute(
            select(Property.location_id, func.count(Property.id))
            .where(
                Property.deleted_at.is_(None),
                Property.city_id == blr.id,
                Property.status.in_(["published", "verified", "reserved"]),
            )
            .group_by(Property.location_id)
        ).all()
    )
    return [_serialize_locality(l, counts.get(l.id, 0)) for l in locs]


@router.get("/locations/regions/{region_ref}/localities")
def list_region_localities(region_ref: str, db: Session = Depends(get_db)):
    if region_ref.isdigit():
        reg = db.get(Region, int(region_ref))
    else:
        reg = db.scalar(select(Region).where(Region.slug == region_ref.lower()))
    if not reg:
        raise HTTPException(status_code=404, detail="Bengaluru region not found")

    locs = db.scalars(
        select(Location).where(Location.region_id == reg.id, Location.is_active.is_(True)).order_by(Location.locality)
    ).all()
    counts = dict(
        db.execute(
            select(Property.location_id, func.count(Property.id))
            .where(
                Property.deleted_at.is_(None),
                Property.region_id == reg.id,
                Property.status.in_(["published", "verified", "reserved"]),
            )
            .group_by(Property.location_id)
        ).all()
    )
    return [_serialize_locality(l, counts.get(l.id, 0)) for l in locs]


@router.get("/locations/localities")
def list_localities_compat(
    city_name: Optional[str] = None,
    region_id: Optional[int] = None,
    db: Session = Depends(get_db),
):
    return list_bengaluru_localities(region_id=region_id, db=db)


# --- Admin Location Management ---
@router.post("/admin/locations/localities", status_code=status.HTTP_201_CREATED)
def admin_create_locality(
    payload: LocalityCreate,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    blr = _get_bengaluru_city(db)
    reg = db.get(Region, payload.region_id)
    if not reg or reg.city_id != blr.id:
        raise HTTPException(status_code=400, detail="Invalid Bengaluru region selected")

    clean_name = payload.locality.strip()
    existing = db.scalar(
        select(Location).where(Location.city_id == blr.id, func.lower(Location.locality) == clean_name.lower())
    )
    if existing:
        raise HTTPException(status_code=409, detail=f"Locality '{clean_name}' already exists in Bengaluru")

    loc = Location(
        city_id=blr.id,
        region_id=reg.id,
        locality=clean_name,
        slug=_slugify(clean_name),
        pincode=payload.pincode.strip(),
        latitude=payload.latitude,
        longitude=payload.longitude,
        is_peripheral=payload.is_peripheral,
        is_popular=payload.is_popular,
        is_active=True,
    )
    db.add(loc)
    db.flush()
    log_audit(
        db,
        user_id=current_user.id,
        action="location.create",
        entity_type="locality",
        entity_id=loc.id,
        details=f"Added locality '{loc.locality}' ({loc.pincode}) under {reg.name}",
    )
    db.commit()
    db.refresh(loc)
    return _serialize_locality(loc, 0)


@router.put("/admin/locations/localities/{locality_id}")
def admin_update_locality(
    locality_id: int,
    payload: LocalityUpdate,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    blr = _get_bengaluru_city(db)
    loc = db.get(Location, locality_id)
    if not loc or loc.city_id != blr.id:
        raise HTTPException(status_code=404, detail="Bengaluru locality not found")

    changes: list[str] = []

    if payload.locality is not None:
        clean_name = payload.locality.strip()
        dup = db.scalar(
            select(Location).where(
                Location.city_id == blr.id,
                Location.id != loc.id,
                func.lower(Location.locality) == clean_name.lower(),
            )
        )
        if dup:
            raise HTTPException(status_code=409, detail=f"Locality '{clean_name}' already exists")
        if clean_name != loc.locality:
            changes.append(f"name: {loc.locality} -> {clean_name}")
            loc.locality = clean_name
            loc.slug = _slugify(clean_name)

    if payload.region_id is not None and payload.region_id != loc.region_id:
        new_reg = db.get(Region, payload.region_id)
        if not new_reg or new_reg.city_id != blr.id:
            raise HTTPException(status_code=400, detail="Invalid Bengaluru region")
        changes.append(f"region_id: {loc.region_id} -> {new_reg.id} ({new_reg.name})")
        loc.region_id = new_reg.id
        # Keep existing properties synced to the reassigned region
        linked_props = db.scalars(select(Property).where(Property.location_id == loc.id)).all()
        for p in linked_props:
            p.region_id = new_reg.id
            p.region_name = new_reg.name

    if payload.pincode is not None and payload.pincode != loc.pincode:
        changes.append(f"pincode: {loc.pincode} -> {payload.pincode}")
        loc.pincode = payload.pincode.strip()
    if payload.latitude is not None:
        loc.latitude = payload.latitude
    if payload.longitude is not None:
        loc.longitude = payload.longitude
    if payload.is_peripheral is not None:
        loc.is_peripheral = payload.is_peripheral
    if payload.is_popular is not None:
        loc.is_popular = payload.is_popular

    if payload.is_active is False and loc.is_active:
        active_prop_count = (
            db.scalar(
                select(func.count(Property.id)).where(
                    Property.location_id == loc.id,
                    Property.deleted_at.is_(None),
                    Property.status.in_(["published", "verified", "reserved"]),
                )
            )
            or 0
        )
        if active_prop_count > 0:
            if not payload.reassign_to_locality_id:
                raise HTTPException(
                    status_code=400,
                    detail=f"Cannot deactivate '{loc.locality}' because it has {active_prop_count} active properties. Provide reassign_to_locality_id first.",
                )
            target = db.get(Location, payload.reassign_to_locality_id)
            if not target or not target.is_active or target.id == loc.id:
                raise HTTPException(status_code=400, detail="Invalid reassignment target locality")
            for p in db.scalars(select(Property).where(Property.location_id == loc.id, Property.deleted_at.is_(None))).all():
                p.location_id = target.id
                p.locality = target.locality
                p.region_id = target.region_id
                p.region_name = target.region.name if target.region else p.region_name
            changes.append(f"reassigned {active_prop_count} properties -> {target.locality}")
        loc.is_active = False
        changes.append("deactivated")
    elif payload.is_active is True and not loc.is_active:
        loc.is_active = True
        changes.append("activated")

    log_audit(
        db,
        user_id=current_user.id,
        action="location.update",
        entity_type="locality",
        entity_id=loc.id,
        details="; ".join(changes) if changes else "Updated locality metadata",
    )
    db.commit()
    db.refresh(loc)
    count = (
        db.scalar(
            select(func.count(Property.id)).where(
                Property.location_id == loc.id,
                Property.deleted_at.is_(None),
                Property.status.in_(["published", "verified", "reserved"]),
            )
        )
        or 0
    )
    return _serialize_locality(loc, count)


@router.get("/admin/locations/audit-logs")
def admin_location_audit_logs(
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    logs = db.scalars(
        select(AuditLog)
        .where(AuditLog.entity_type == "locality")
        .order_by(AuditLog.created_at.desc())
        .limit(50)
    ).all()
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "entity_id": l.entity_id,
            "details": l.details,
            "created_at": l.created_at,
        }
        for l in logs
    ]


@router.get("/amenities")
def list_amenities(db: Session = Depends(get_db)):
    rows = db.scalars(select(Amenity).order_by(Amenity.category, Amenity.name)).all()
    return [{"id": a.id, "name": a.name, "category": a.category, "icon": a.icon} for a in rows]


@router.get("/agents")
def list_agents(
    city: Optional[str] = None,
    verified_only: bool = False,
    db: Session = Depends(get_db),
):
    q = select(Agent)
    if verified_only:
        q = q.where(Agent.is_verified.is_(True))
    if city:
        q = q.where(Agent.operating_cities.ilike(f"%{city}%"))
    agents = db.scalars(q.order_by(Agent.rating.desc(), Agent.deals_closed.desc())).all()

    prop_counts = dict(
        db.execute(
            select(Property.agent_id, func.count(Property.id))
            .where(Property.deleted_at.is_(None))
            .group_by(Property.agent_id)
        ).all()
    )
    return [
        {
            "id": a.id,
            "user_id": a.user_id,
            "full_name": a.user.full_name if a.user else "Agent",
            "email": a.user.email if a.user else "",
            "phone": a.user.phone if a.user else "",
            "agency_name": a.agency_name,
            "photo_url": a.photo_url,
            "rera_license_no": a.rera_license_no,
            "experience_years": a.experience_years,
            "specializations": a.specializations,
            "operating_cities": a.operating_cities,
            "bio": a.bio,
            "deals_closed": a.deals_closed,
            "rating": a.rating,
            "review_count": a.review_count,
            "is_verified": a.is_verified,
            "is_demo": a.is_demo,
            "listings_count": prop_counts.get(a.id, 0),
        }
        for a in agents
    ]


@router.get("/builders")
def list_builders(city: Optional[str] = None, db: Session = Depends(get_db)):
    q = select(Builder)
    if city:
        q = q.where(Builder.headquarters_city.ilike(f"%{city}%"))
    builders = db.scalars(q.order_by(Builder.rating.desc(), Builder.total_projects.desc())).all()
    return [
        {
            "id": b.id,
            "company_name": b.company_name,
            "slug": b.slug,
            "logo_url": b.logo_url,
            "description": b.description,
            "established_year": b.established_year,
            "rera_registration_no": b.rera_registration_no,
            "headquarters_city": b.headquarters_city,
            "total_projects": b.total_projects,
            "completed_projects": b.completed_projects,
            "website": b.website,
            "rating": b.rating,
            "is_verified": b.is_verified,
            "is_demo": b.is_demo,
        }
        for b in builders
    ]


@router.get("/testimonials")
def list_testimonials(db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Review)
        .where(Review.is_approved.is_(True), Review.is_featured_testimonial.is_(True))
        .order_by(Review.created_at.desc())
        .limit(8)
    ).all()
    return [
        {
            "id": r.id,
            "author_name": r.user.full_name if r.user else "Customer",
            "rating": r.rating,
            "title": r.title,
            "comment": r.comment,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/banners")
def list_banners(db: Session = Depends(get_db)):
    rows = db.scalars(select(WebsiteBanner).where(WebsiteBanner.is_active.is_(True)).order_by(WebsiteBanner.sort_order)).all()
    return [
        {
            "id": b.id,
            "title": b.title,
            "subtitle": b.subtitle,
            "image_url": b.image_url,
            "cta_label": b.cta_label,
            "cta_url": b.cta_url,
        }
        for b in rows
    ]
