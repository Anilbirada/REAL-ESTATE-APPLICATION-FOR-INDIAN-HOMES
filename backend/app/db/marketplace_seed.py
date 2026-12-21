"""
Seeds Phase-3 Marketplace enhancements idempotently:
- Advertiser role + demo user (advertiser@indianhomes.in)
- Enriches Bengaluru DEMO listings with is_recently_launched & owner-direct is_zero_brokerage flags
- Adds Bengaluru PG / Co-Living and Flatmate demo listings so all 6 categories have real DB records
- Seeds approved active Sponsored Advertisements across placements + 1 pending_approval submission
- Seeds Homepage Hero Luxury Video & Architectural Photography CMS records
"""
from datetime import date, datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    Role, User, UserProfile, Region, Location, Property, PropertyImage,
    Advertisement, HomepageMedia, CategoryMedia,
)


def seed_marketplace_enhancements(db: Session) -> dict:
    now = datetime.now(timezone.utc)
    today = date.today()

    # 1. Advertiser role + demo user
    adv_role = db.scalar(select(Role).where(Role.name == "advertiser"))
    if not adv_role:
        adv_role = Role(name="advertiser", display_name="Advertiser", description="Submit and manage ad campaigns")
        db.add(adv_role)
        db.flush()

    adv_user = db.scalar(select(User).where(User.email == "advertiser@indianhomes.in"))
    if not adv_user:
        adv_user = User(
            email="advertiser@indianhomes.in",
            normalized_email="advertiser@indianhomes.in",
            full_name="Nikhil Bansal",
            phone="+919800000061",
            normalized_mobile="+919800000061",
            password_hash=hash_password("IndianHomes@2026"),
            role_id=adv_role.id,
            is_active=True,
            is_verified=True,
            email_verified=True,
            mobile_verified=True,
            is_demo=True,
        )
        db.add(adv_user)
        db.flush()
        db.add(UserProfile(user_id=adv_user.id, city="Bengaluru", state="Karnataka", kyc_status="verified"))

    owner_user = db.scalar(select(User).where(User.email == "owner@indianhomes.in"))
    admin_user = db.scalar(select(User).where(User.email == "superadmin@indianhomes.in"))

    # 2. Tag existing Bengaluru DEMO listings for Recently Launched & Zero Brokerage (owner-direct only)
    blr_props = db.scalars(
        select(Property).where(Property.deleted_at.is_(None), Property.city_name == "Bengaluru")
    ).all()
    for p in blr_props:
        if p.posted_by_type == "owner":
            p.is_zero_brokerage = True
        elif p.posted_by_type == "agent":
            p.is_zero_brokerage = False
        if p.is_new_project or p.possession_status == "under_construction":
            p.is_recently_launched = True

    # 3. Seed PG / Co-Living & Flatmate demo listings across Bengaluru (6 listings)
    pg_flatmate_specs = [
        ("IH-BLR-PG01", "Luxury Co-Living Studio PG", "pg", "pg_coliving", "pg_coliving", "BTM Layout", "south", 14500, 1, 1, 320, "fully_furnished", "Working Professionals"),
        ("IH-BLR-PG02", "Executive Women's Co-Living PG", "pg", "pg_coliving", "pg_coliving", "HSR Layout", "south", 16000, 1, 1, 350, "fully_furnished", "Female"),
        ("IH-BLR-PG03", "Tech Park Premium Co-Living", "pg", "pg_coliving", "pg_coliving", "Whitefield", "east", 15500, 1, 1, 340, "fully_furnished", "Any"),
        ("IH-BLR-FM01", "Shared 3 BHK Flatmate Room (Private Bath)", "flatmate", "flatmate", "flatmate", "Indiranagar", "east", 21500, 1, 1, 450, "fully_furnished", "Male / Working"),
        ("IH-BLR-FM02", "Spacious 2 BHK Flatmate Spot", "flatmate", "flatmate", "flatmate", "Koramangala", "south", 18000, 1, 1, 400, "semi_furnished", "Female"),
        ("IH-BLR-FM03", "Modern 3 BHK Flatmate Near Manyata", "flatmate", "flatmate", "flatmate", "Hebbal", "north", 13500, 1, 1, 380, "semi_furnished", "Any"),
    ]
    pg_imgs = [
        "https://images.unsplash.com/photo-1522708323590-d24dbb6b0267?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1505691938895-1758d7feb511?auto=format&fit=crop&w=1200&q=80",
        "https://images.unsplash.com/photo-1554995207-c18c203602cb?auto=format&fit=crop&w=1200&q=80",
    ]
    added_pg = 0
    for code, title_pre, ltype, cat, subtype, loc_name, reg_slug, rent_amt, beds, baths, area, furn, pref_t in pg_flatmate_specs:
        if db.scalar(select(Property.id).where(Property.property_code == code)):
            continue
        reg = db.scalar(select(Region).where(Region.slug == reg_slug))
        loc = db.scalar(select(Location).where(Location.locality == loc_name, Location.is_active.is_(True)))
        if not loc and reg:
            loc = db.scalar(select(Location).where(Location.region_id == reg.id, Location.is_active.is_(True)))
        if not reg or not loc:
            continue
        p = Property(
            property_code=code,
            slug=f"{code.lower()}-{loc.slug}-bengaluru",
            title=f"{title_pre} in {loc.locality}, {reg.name}",
            description=(
                f"[DEMO LISTING] Well-maintained {title_pre.lower()} in {loc.locality}, Bengaluru with high-speed Wi-Fi, "
                f"housekeeping, power backup, and zero brokerage direct owner listing."
            ),
            listing_type=ltype,
            category=cat,
            property_subtype=subtype,
            posted_by_type="owner",
            status="published",
            is_zero_brokerage=True,
            is_free_listing=True,
            is_verified=False,
            is_demo=True,
            state_id=loc.city.state_id if loc.city else None,
            city_id=loc.city_id,
            region_id=reg.id,
            location_id=loc.id,
            state_name="Karnataka",
            city_name="Bengaluru",
            region_name=reg.name,
            locality=loc.locality,
            address=f"Main Road, {loc.locality}, {reg.name}, Bengaluru {loc.pincode}",
            pincode=loc.pincode,
            latitude=loc.latitude,
            longitude=loc.longitude,
            price_inr=rent_amt,
            price_display=f"₹{rent_amt:,}/mo",
            security_deposit_inr=rent_amt * 2,
            bedrooms=beds,
            bathrooms=baths,
            balconies=1,
            built_up_area_sqft=area,
            carpet_area_sqft=round(area * 0.85, 1),
            furnishing_status=furn,
            parking_count=1,
            possession_status="ready_to_move",
            preferred_tenants=pref_t,
            owner_user_id=owner_user.id if owner_user else None,
            owner_contact_name="Deepak Malhotra",
            owner_contact_phone="+91-9800000031",
            owner_contact_email="owner@indianhomes.in",
            created_at=now - timedelta(days=2),
        )
        db.add(p)
        db.flush()
        for idx, u in enumerate(pg_imgs):
            db.add(PropertyImage(property_id=p.id, image_url=u, caption=f"{title_pre} View {idx + 1}", is_primary=(idx == 0), sort_order=idx))
        added_pg += 1

    # 4. Seed Sample Advertisements (3 active across placements + 1 pending approval)
    if db.scalar(select(Advertisement.id).limit(1)) is None:
        east_reg = db.scalar(select(Region).where(Region.slug == "east"))
        north_reg = db.scalar(select(Region).where(Region.slug == "north"))
        ad_specs = [
            (
                "IH-AD-DEMO01", "Sovereign Urban Developers", "Sovereign Urban Developers (DEMO)",
                "Sovereign Crest — 3 & 4 BHK Sky Villas in Whitefield",
                "Pre-launch Bengaluru East luxury residences with 45,000 sq.ft clubhouse, 10 mins from ITPL Metro. RERA Registered.",
                "real_estate_projects", "horizontal_banner",
                "https://images.unsplash.com/photo-1613977257363-707ba9348227?auto=format&fit=crop&w=1200&q=80",
                "/properties/bengaluru/whitefield", "homepage_below_search",
                east_reg.id if east_reg else None, "active", True, 1240, 980, 64,
            ),
            (
                "IH-AD-DEMO02", "Deccan Home Finance", "Deccan Home Loans (DEMO)",
                "Home Loans Starting 8.35% p.a. — Instant Bengaluru Sanction",
                "Zero processing fee for INDIAN HOMES buyers across North, South, East, West & Central Bengaluru.",
                "home_loans", "large_banner",
                "https://images.unsplash.com/photo-1600585154340-be6161a56a0c?auto=format&fit=crop&w=1200&q=80",
                "/properties/bengaluru", "between_sections",
                None, "active", True, 940, 760, 41,
            ),
            (
                "IH-AD-DEMO03", "Atelier Interiors BLR", "Atelier Modular Interiors (DEMO)",
                "Turnkey Luxury Home Interiors in 45 Days — Bengaluru",
                "Flat 20% off modular kitchens & wardrobes for new Bengaluru apartment owners. Free 3D design visit.",
                "interior_designers", "small_card",
                "https://images.unsplash.com/photo-1600607687939-ce8a6c25118c?auto=format&fit=crop&w=900&q=80",
                "/advertise", "property_detail",
                None, "active", True, 610, 502, 29,
            ),
            (
                "IH-AD-DEMO04", "Nikhil Bansal", "Skyline Airport Plots (DEMO)",
                "BIAAPA Approved Villa Plots near Devanahalli Airport",
                "Gated community plots starting ₹62 Lakh with underground utilities and 24x7 security.",
                "residential_plots", "featured_project",
                "https://images.unsplash.com/photo-1500382017468-9049fed747ef?auto=format&fit=crop&w=1200&q=80",
                "/properties/bengaluru/devanahalli", "sidebar",
                north_reg.id if north_reg else None, "pending_approval", False, 0, 0, 0,
            ),
        ]
        for (
            code, adv_name, biz, title, desc, cat, fmt, img, dest, place,
            t_reg_id, st, is_adm, imp, u_imp, clk
        ) in ad_specs:
            db.add(
                Advertisement(
                    ad_code=code,
                    advertiser_user_id=adv_user.id if not is_adm else (admin_user.id if admin_user else None),
                    approved_by_id=admin_user.id if (st == "active" and admin_user) else None,
                    advertiser_name=adv_name,
                    business_name=biz,
                    contact_person=adv_name,
                    mobile="+91-9800000061",
                    email="advertiser@indianhomes.in",
                    whatsapp="+919800000061",
                    title=title,
                    description=desc,
                    category=cat,
                    ad_format=fmt,
                    image_url=img,
                    destination_url=dest,
                    placement=place,
                    target_region_id=t_reg_id,
                    target_audience="Bengaluru Homebuyers & Tenants",
                    start_date=today - timedelta(days=5),
                    end_date=today + timedelta(days=90),
                    package_type="premium_featured" if is_adm else "standard",
                    is_admin_created=is_adm,
                    status=st,
                    impressions_count=imp,
                    unique_impressions_count=u_imp,
                    clicks_count=clk,
                )
            )

    # 5. Seed Homepage Hero Slideshow CMS with all 5 User-Supplied INDIAN HOMES Images
    supplied_hero_slides = [
        (
            "INDIAN HOMES — Bengaluru Metro & Skyline",
            "image",
            "/hero/slide-1-bengaluru-metro.jpg",
            "/hero/slide-1-bengaluru-metro.jpg",
            "Find Your Perfect Home",
            "Discover premium apartments, villas, plots and commercial properties in Bengaluru.",
            1,
        ),
        (
            "INDIAN HOMES — Family Dream Home in Bengaluru",
            "image",
            "/hero/slide-2-family-home.jpg",
            "/hero/slide-2-family-home.jpg",
            "Find Your Perfect Home",
            "Trusted residential homes, apartments, villas & plots across 5 Bengaluru regions.",
            2,
        ),
        (
            "INDIAN HOMES — Bengaluru The City of Opportunities",
            "image",
            "/hero/slide-3-city-opportunities.jpg",
            "/hero/slide-3-city-opportunities.jpg",
            "Bengaluru — The City of Opportunities",
            "Explore premier IT corridors, commercial hubs, and high-return property investments.",
            3,
        ),
        (
            "INDIAN HOMES — Luxury Twilight Pool Villa",
            "image",
            "/hero/slide-4-luxury-villa.jpg",
            "/hero/slide-4-luxury-villa.jpg",
            "Luxury Villas & Premium Residences",
            "Handpicked luxury villas and architectural homes across Bengaluru's finest neighborhoods.",
            4,
        ),
        (
            "INDIAN HOMES — Green Garden City Living (Lalbagh)",
            "image",
            "/hero/slide-5-lalbagh-green.jpg",
            "/hero/slide-5-lalbagh-green.jpg",
            "Green Living in India's Garden City",
            "Serene residential layouts, villa plots & park-facing homes across Bengaluru.",
            5,
        ),
    ]
    # Replace legacy stock hero slides with the 5 user-supplied slides if not already present
    existing_urls = {m.media_url for m in db.scalars(select(HomepageMedia)).all()}
    if "/hero/slide-1-bengaluru-metro.jpg" not in existing_urls:
        for old_m in db.scalars(select(HomepageMedia)).all():
            db.delete(old_m)
        db.flush()
        for title, mtype, murl, poster, head, sub, order in supplied_hero_slides:
            db.add(
                HomepageMedia(
                    title=title,
                    media_type=mtype,
                    media_url=murl,
                    poster_url=poster,
                    headline=head,
                    subheadline=sub,
                    sort_order=order,
                    is_active=True,
                )
            )

    # 6. Seed 6 Distinct Category Media Configurations (BUY, RENT, COMMERCIAL, PG/CO-LIVING, PLOTS, FLATMATE)
    category_media_specs = [
        (
            "buy", "BUY",
            "Find Your Perfect Home",
            "Discover premium apartments, villas, plots and commercial properties in Bengaluru.",
            "Search properties, apartments, villas or localities...",
            "from-slate-950/70 via-indigo-950/55 to-slate-950/75",
            "/hero/slide-4-luxury-villa.jpg",
            "/hero/slide-4-luxury-villa.jpg",
            1,
        ),
        (
            "rent", "RENT",
            "Properties for Rent in Bengaluru",
            "Discover furnished apartments, family flats & zero-brokerage owner rentals across Bengaluru.",
            "Search rental apartments, houses or localities...",
            "from-rose-950/85 via-pink-900/65 to-amber-950/75",
            "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?auto=format&fit=crop&w=1920&q=85",
            "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?auto=format&fit=crop&w=960&q=80",
            2,
        ),
        (
            "commercial", "COMMERCIAL",
            "Commercial Real Estate in Bengaluru",
            "Grade-A corporate offices, IT park suites, high-street retail shops & warehouses in Bengaluru.",
            "Search offices, shops or commercial properties...",
            "from-blue-950/75 via-sky-900/60 to-indigo-950/75",
            "/hero/slide-3-city-opportunities.jpg",
            "/hero/slide-3-city-opportunities.jpg",
            3,
        ),
        (
            "pg", "PG / CO-LIVING",
            "PG / Co-Living Spaces in Bengaluru",
            "Modern boys, girls & unisex co-living spaces with Wi-Fi, meals & zero brokerage near tech parks.",
            "Search PG accommodation or co-living spaces...",
            "from-orange-950/85 via-amber-900/70 to-stone-950/80",
            "https://images.unsplash.com/photo-1522708323590-d24dbb6b0267?auto=format&fit=crop&w=1920&q=85",
            "https://images.unsplash.com/photo-1522708323590-d24dbb6b0267?auto=format&fit=crop&w=960&q=80",
            4,
        ),
        (
            "plots", "PLOTS",
            "Plots & Residential Land in Bengaluru",
            "RERA & BIAAPA-ready residential layouts, villa plots & high-growth Bengaluru land investments.",
            "Search residential plots or land...",
            "from-emerald-950/75 via-green-900/55 to-teal-950/75",
            "/hero/slide-5-lalbagh-green.jpg",
            "/hero/slide-5-lalbagh-green.jpg",
            5,
        ),
        (
            "flatmate", "FLATMATE",
            "Flatmates & Shared Homes in Bengaluru",
            "Find verified shared rooms, modern flatmate apartments & flexible living spaces across Bengaluru.",
            "Search shared apartments or find a flatmate...",
            "from-teal-950/85 via-cyan-900/70 to-slate-950/80",
            "https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?auto=format&fit=crop&w=1920&q=85",
            "https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?auto=format&fit=crop&w=960&q=80",
            6,
        ),
    ]
    for c_key, c_name, head, sub, ph, grad, img, mob, order in category_media_specs:
        existing_cm = db.scalar(select(CategoryMedia).where(CategoryMedia.category_key == c_key))
        if not existing_cm:
            db.add(
                CategoryMedia(
                    category_key=c_key,
                    category_name=c_name,
                    headline=head,
                    subheadline=sub,
                    search_placeholder=ph,
                    accent_gradient=grad,
                    background_image=img,
                    background_video=None,
                    poster_image=img,
                    mobile_image=mob,
                    fallback_image=img,
                    sort_order=order,
                    is_active=True,
                )
            )
        elif c_key in {"buy", "commercial", "plots"} and not existing_cm.background_image.startswith("/hero/"):
            existing_cm.headline = head
            existing_cm.subheadline = sub
            existing_cm.accent_gradient = grad
            existing_cm.background_image = img
            existing_cm.poster_image = img
            existing_cm.mobile_image = mob
            existing_cm.fallback_image = img

    db.flush()
    return {"added_pg_flatmate": added_pg}
