"""expand bengaluru localities to 109 across 5 zones

Revision ID: b2c3d4e5f6a7
Revises: a91b2c3d4e5f
Create Date: 2026-12-17 11:45:00.000000
"""
from typing import Sequence, Union
from alembic import op
from sqlalchemy.orm import Session


revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, None] = "a91b2c3d4e5f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    session = Session(bind=bind)
    try:
        from app.db.bengaluru_seed import BENGALURU_LOCALITIES, make_slug
        from app.models.locations import City, Region, Location
        from sqlalchemy import select

        bengaluru = session.scalar(select(City).where(City.slug == "bengaluru"))
        if not bengaluru:
            return

        regions = {
            r.slug: r
            for r in session.scalars(select(Region).where(Region.city_id == bengaluru.id)).all()
        }
        if not regions:
            return

        for r_slug, loc_name, pincode, lat, lng, is_periph, is_pop in BENGALURU_LOCALITIES:
            reg = regions.get(r_slug)
            if not reg:
                continue
            loc = session.scalar(
                select(Location).where(Location.city_id == bengaluru.id, Location.locality == loc_name)
            )
            if not loc:
                session.add(
                    Location(
                        city_id=bengaluru.id,
                        region_id=reg.id,
                        locality=loc_name,
                        slug=make_slug(loc_name),
                        pincode=pincode,
                        latitude=lat,
                        longitude=lng,
                        is_peripheral=is_periph,
                        is_popular=is_pop,
                        is_active=True,
                    )
                )
            else:
                loc.is_active = True
        session.commit()
    finally:
        session.close()


def downgrade() -> None:
    # Non-destructive downgrade: preserve existing location IDs and property references
    pass
