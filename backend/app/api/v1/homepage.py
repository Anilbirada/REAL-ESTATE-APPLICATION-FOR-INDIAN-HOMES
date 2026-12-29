"""
Aggregated Homepage Bundle API — collapses 6 separate homepage HTTP calls into ONE
fast, N+1-free, in-memory & Edge-CDN cached response.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.properties import Property
from app.api.v1.locations import list_bengaluru_regions, list_bengaluru_localities
from app.api.v1.properties import serialize_property, property_eager_options
from app.services.ttl_cache import cached_call

router = APIRouter(tags=["Homepage Bundle"])


def _build_homepage_bundle(db: Session) -> dict:
    regions = list_bengaluru_regions(include_localities=False, db=db)
    localities = list_bengaluru_localities(db=db)

    # Single eager-loaded query eliminates 4 separate queries + ~90 N+1 lazy loads
    recent_props = db.scalars(
        select(Property)
        .options(*property_eager_options())
        .where(
            Property.deleted_at.is_(None),
            Property.status.in_(["published", "verified", "reserved"]),
            Property.city_name.ilike("bengaluru"),
        )
        .order_by(Property.created_at.desc())
        .limit(48)
    ).all()

    featured = [p for p in recent_props if p.is_featured][:6] or recent_props[:6]
    company_managed = [p for p in recent_props if p.is_company_managed][:3]
    resale = [p for p in recent_props if p.is_resale][:3]
    zero_brokerage = [p for p in recent_props if p.is_zero_brokerage][:3]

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
