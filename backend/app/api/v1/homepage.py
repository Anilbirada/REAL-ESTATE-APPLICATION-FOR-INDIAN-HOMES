"""
Aggregated Homepage Bundle API — collapses 6 separate homepage HTTP calls into ONE
fast, in-memory & Edge-CDN cached response.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.properties import Property
from app.api.v1.locations import list_bengaluru_regions, list_bengaluru_localities
from app.api.v1.properties import serialize_property
from app.services.ttl_cache import cached_call

router = APIRouter(tags=["Homepage Bundle"])


def _build_homepage_bundle(db: Session) -> dict:
    regions = list_bengaluru_regions(include_localities=False, db=db)
    localities = list_bengaluru_localities(db=db)

    base_filter = [
        Property.deleted_at.is_(None),
        Property.status.in_(["published", "verified", "reserved"]),
        Property.city_name.ilike("bengaluru"),
    ]

    featured = db.scalars(
        select(Property)
        .where(*base_filter, Property.is_featured.is_(True))
        .order_by(Property.created_at.desc())
        .limit(6)
    ).all()
    if not featured:
        featured = db.scalars(
            select(Property).where(*base_filter).order_by(Property.created_at.desc()).limit(6)
        ).all()

    company_managed = db.scalars(
        select(Property)
        .where(*base_filter, Property.is_company_managed.is_(True))
        .order_by(Property.created_at.desc())
        .limit(3)
    ).all()

    resale = db.scalars(
        select(Property)
        .where(*base_filter, Property.is_resale.is_(True))
        .order_by(Property.created_at.desc())
        .limit(3)
    ).all()

    zero_brokerage = db.scalars(
        select(Property)
        .where(*base_filter, Property.is_zero_brokerage.is_(True))
        .order_by(Property.created_at.desc())
        .limit(3)
    ).all()

    return {
        "regions": regions,
        "localities": localities,
        "featured": [serialize_property(p) for p in featured],
        "company_managed": [serialize_property(p) for p in company_managed],
        "resale": [serialize_property(p) for p in resale],
        "zero_brokerage": [serialize_property(p) for p in zero_brokerage],
    }


@router.get("/homepage-bundle")
def get_homepage_bundle(db: Session = Depends(get_db)):
    return cached_call("public:homepage_bundle", 60.0, lambda: _build_homepage_bundle(db))
