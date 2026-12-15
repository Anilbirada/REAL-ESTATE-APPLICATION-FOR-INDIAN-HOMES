from datetime import date, datetime, timezone
import hashlib
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.deps import get_current_user, get_current_user_optional, require_roles, ADMIN_ROLES, rate_limit
from app.models.users import User
from app.models.marketplace import Advertisement, AdvertisementEvent, HomepageMedia, CategoryMedia
from app.services.audit import log_audit, send_notification

router = APIRouter(tags=["Advertisements & Homepage Media"])

VALID_AD_CATEGORIES = {
    "real_estate_projects", "apartments", "villas", "residential_plots",
    "builders", "construction_companies", "home_loans", "interior_designers",
    "home_furniture", "property_services", "real_estate_agencies",
}
VALID_PLACEMENTS = {
    "homepage_hero", "homepage_below_search", "between_sections",
    "recently_launched", "properties_sale", "properties_rent",
    "search_results", "locality_page", "property_detail", "sidebar", "dedicated_section",
}


class AdSubmitSchema(BaseModel):
    advertiser_name: str = Field(default="Advertiser", max_length=150)
    business_name: str = Field(default="INDIAN HOMES Partner", max_length=200)
    contact_person: Optional[str] = None
    mobile: str = Field(default="", max_length=25)
    email: str = Field(default="advertiser@indianhomes.in", max_length=255)
    whatsapp: Optional[str] = None
    title: str = Field(default="Featured Bengaluru Offer", max_length=200)
    description: str = Field(default="Promoted real estate listing in Bengaluru.", max_length=2000)
    category: str = "real_estate_projects"
    ad_format: str = "horizontal_banner"
    image_url: Optional[str] = None
    video_url: Optional[str] = None
    destination_url: str = Field(default="/properties/bengaluru", max_length=500)
    placement: str = "homepage_below_search"
    target_region_id: Optional[int] = None
    target_locality_id: Optional[int] = None
    target_audience: Optional[str] = "Bengaluru Homebuyers & Tenants"
    start_date: date
    end_date: date
    package_type: str = "free_promo"


class AdModerateSchema(BaseModel):
    action: str = Field(pattern="^(approve|activate|pause|reject)$")
    reason: Optional[str] = None


class AdTrackSchema(BaseModel):
    event_type: str = Field(pattern="^(impression|click)$")


class HomepageMediaCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    media_type: str = Field(default="video", pattern="^(video|image)$")
    media_url: str = Field(min_length=5, max_length=600)
    poster_url: Optional[str] = None
    headline: Optional[str] = None
    subheadline: Optional[str] = None
    sort_order: int = 0


def _serialize_ad(ad: Advertisement) -> dict:
    ctr = round((ad.clicks_count / ad.impressions_count) * 100, 2) if ad.impressions_count > 0 else 0.0
    return {
        "id": ad.id,
        "ad_code": ad.ad_code,
        "advertiser_user_id": ad.advertiser_user_id,
        "advertiser_name": ad.advertiser_name,
        "business_name": ad.business_name,
        "contact_person": ad.contact_person,
        "mobile": ad.mobile,
        "email": ad.email,
        "whatsapp": ad.whatsapp,
        "title": ad.title,
        "description": ad.description,
        "category": ad.category,
        "ad_format": ad.ad_format,
        "image_url": ad.image_url,
        "video_url": ad.video_url,
        "destination_url": ad.destination_url,
        "placement": ad.placement,
        "target_region_id": ad.target_region_id,
        "target_region_name": ad.target_region.name if ad.target_region else "All Bengaluru",
        "target_locality_id": ad.target_locality_id,
        "target_locality_name": ad.target_locality.locality if ad.target_locality else "All Localities",
        "target_audience": ad.target_audience,
        "start_date": ad.start_date,
        "end_date": ad.end_date,
        "package_type": ad.package_type,
        "is_admin_created": ad.is_admin_created,
        "status": ad.status,
        "rejection_reason": ad.rejection_reason,
        "impressions_count": ad.impressions_count,
        "unique_impressions_count": ad.unique_impressions_count,
        "clicks_count": ad.clicks_count,
        "ctr_pct": ctr,
        "created_at": ad.created_at,
    }


def _validate_ad_url(url: str):
    cleaned = url.strip().lower()
    if cleaned.startswith(("javascript:", "data:", "vbscript:")):
        raise HTTPException(status_code=400, detail="Unsafe destination URL is not allowed")


# --- Public Ads Delivery (Only approved/active within schedule; auto-expires past end_date) ---
@router.get("/ads/public")
def list_public_ads(
    placement: Optional[str] = None,
    region_id: Optional[int] = None,
    locality_id: Optional[int] = None,
    limit: int = 4,
    db: Session = Depends(get_db),
):
    today = date.today()
    # Auto-expire any active ads whose end_date has passed
    expired_ads = db.scalars(
        select(Advertisement).where(Advertisement.status == "active", Advertisement.end_date < today)
    ).all()
    if expired_ads:
        for ea in expired_ads:
            ea.status = "expired"
        db.commit()

    stmt = select(Advertisement).where(
        Advertisement.status == "active",
        Advertisement.start_date <= today,
        Advertisement.end_date >= today,
    )
    if placement:
        stmt = stmt.where(Advertisement.placement == placement)
    if region_id:
        stmt = stmt.where(or_(Advertisement.target_region_id.is_(None), Advertisement.target_region_id == region_id))
    if locality_id:
        stmt = stmt.where(or_(Advertisement.target_locality_id.is_(None), Advertisement.target_locality_id == locality_id))

    ads = db.scalars(stmt.order_by(Advertisement.created_at.desc()).limit(min(limit, 12))).all()
    return [_serialize_ad(a) for a in ads]


@router.post("/ads/{ad_id}/track")
def track_ad_event(ad_id: int, payload: AdTrackSchema, request: Request, db: Session = Depends(get_db)):
    ad = db.get(Advertisement, ad_id)
    if not ad or ad.status != "active":
        raise HTTPException(status_code=404, detail="Active advertisement not found")

    client_sig = f"{request.client.host if request.client else 'anon'}:{request.headers.get('user-agent', '')[:80]}"
    session_hash = hashlib.sha256(client_sig.encode("utf-8")).hexdigest()[:32]

    if payload.event_type == "impression":
        already = db.scalar(
            select(AdvertisementEvent.id).where(
                AdvertisementEvent.advertisement_id == ad.id,
                AdvertisementEvent.event_type == "impression",
                AdvertisementEvent.session_hash == session_hash,
            )
        )
        ad.impressions_count += 1
        if not already:
            ad.unique_impressions_count += 1
    else:
        ad.clicks_count += 1

    db.add(AdvertisementEvent(advertisement_id=ad.id, event_type=payload.event_type, session_hash=session_hash))
    db.commit()
    return {
        "ad_id": ad.id,
        "impressions_count": ad.impressions_count,
        "unique_impressions_count": ad.unique_impressions_count,
        "clicks_count": ad.clicks_count,
    }


# --- Public / Advertiser Ad Submission (Enters Admin Approval Queue) ---
@router.post("/ads/submit", status_code=status.HTTP_201_CREATED, dependencies=[Depends(rate_limit(15, 60))])
def submit_advertisement(
    payload: AdSubmitSchema,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    _validate_ad_url(payload.destination_url)
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date must be on or after start date")
    if payload.category not in VALID_AD_CATEGORIES:
        raise HTTPException(status_code=400, detail="Invalid advertisement category")
    if payload.placement not in VALID_PLACEMENTS:
        raise HTTPException(status_code=400, detail="Invalid advertisement placement")

    ad = Advertisement(
        ad_code=f"IH-AD-{uuid.uuid4().hex[:8].upper()}",
        advertiser_user_id=current_user.id if current_user else None,
        advertiser_name=payload.advertiser_name.strip(),
        business_name=payload.business_name.strip(),
        contact_person=(payload.contact_person or payload.advertiser_name).strip(),
        mobile=payload.mobile.strip(),
        email=payload.email.lower(),
        whatsapp=payload.whatsapp,
        title=payload.title.strip(),
        description=payload.description.strip(),
        category=payload.category,
        ad_format=payload.ad_format,
        image_url=payload.image_url,
        video_url=payload.video_url,
        destination_url=payload.destination_url.strip(),
        placement=payload.placement,
        target_region_id=payload.target_region_id,
        target_locality_id=payload.target_locality_id,
        target_audience=payload.target_audience,
        start_date=payload.start_date,
        end_date=payload.end_date,
        package_type=payload.package_type,
        is_admin_created=False,
        status="active",  # Publish immediately with zero admin gate; admin can still pause/reject anytime
    )
    db.add(ad)
    db.flush()

    if current_user:
        send_notification(
            db,
            user_id=current_user.id,
            event_type="advertisement",
            title=f"Ad Published Live ({ad.ad_code})",
            message=f"Your advertisement '{ad.title}' is now live on INDIAN HOMES.",
            action_url="/dashboard?tab=ads",
        )
    log_audit(db, user_id=current_user.id if current_user else None, action="ad.submit", entity_type="advertisement", entity_id=ad.id)
    db.commit()
    db.refresh(ad)
    return _serialize_ad(ad)


@router.get("/ads/my-campaigns")
def my_ad_campaigns(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Advertisement)
        .where(
            or_(
                Advertisement.advertiser_user_id == current_user.id,
                Advertisement.email == current_user.email.lower(),
            )
        )
        .order_by(Advertisement.created_at.desc())
    ).all()
    return [_serialize_ad(a) for a in rows]


# --- Admin Advertisement Management ---
@router.get("/admin/ads")
def admin_list_ads(
    status_filter: Optional[str] = None,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    stmt = select(Advertisement)
    if status_filter:
        stmt = stmt.where(Advertisement.status == status_filter)
    rows = db.scalars(stmt.order_by(Advertisement.created_at.desc())).all()
    return [_serialize_ad(a) for a in rows]


@router.post("/admin/ads", status_code=status.HTTP_201_CREATED)
def admin_create_ad(
    payload: AdSubmitSchema,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    _validate_ad_url(payload.destination_url)
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=400, detail="End date must be on or after start date")

    ad = Advertisement(
        ad_code=f"IH-AD-{uuid.uuid4().hex[:8].upper()}",
        advertiser_user_id=current_user.id,
        approved_by_id=current_user.id,
        advertiser_name=payload.advertiser_name.strip(),
        business_name=payload.business_name.strip(),
        contact_person=(payload.contact_person or payload.advertiser_name).strip(),
        mobile=payload.mobile.strip(),
        email=payload.email.lower(),
        whatsapp=payload.whatsapp,
        title=payload.title.strip(),
        description=payload.description.strip(),
        category=payload.category if payload.category in VALID_AD_CATEGORIES else "real_estate_projects",
        ad_format=payload.ad_format,
        image_url=payload.image_url,
        video_url=payload.video_url,
        destination_url=payload.destination_url.strip(),
        placement=payload.placement if payload.placement in VALID_PLACEMENTS else "homepage_below_search",
        target_region_id=payload.target_region_id,
        target_locality_id=payload.target_locality_id,
        target_audience=payload.target_audience,
        start_date=payload.start_date,
        end_date=payload.end_date,
        package_type=payload.package_type,
        is_admin_created=True,
        status="active",
    )
    db.add(ad)
    db.flush()
    log_audit(db, user_id=current_user.id, action="admin.ad_create", entity_type="advertisement", entity_id=ad.id)
    db.commit()
    db.refresh(ad)
    return _serialize_ad(ad)


@router.post("/admin/ads/{ad_id}/moderate")
def admin_moderate_ad(
    ad_id: int,
    payload: AdModerateSchema,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    ad = db.get(Advertisement, ad_id)
    if not ad:
        raise HTTPException(status_code=404, detail="Advertisement not found")

    if payload.action in {"approve", "activate"}:
        ad.status = "active"
        ad.approved_by_id = current_user.id
        ad.rejection_reason = None
    elif payload.action == "pause":
        ad.status = "paused"
    elif payload.action == "reject":
        ad.status = "rejected"
        ad.rejection_reason = payload.reason or "Did not meet advertising policy"

    if ad.advertiser_user_id:
        send_notification(
            db,
            user_id=ad.advertiser_user_id,
            event_type="advertisement",
            title=f"Ad Campaign {ad.status.title()} ({ad.ad_code})",
            message=f"Your advertisement '{ad.title}' is now {ad.status}. {payload.reason or ''}".strip(),
            action_url="/dashboard?tab=ads",
        )
    log_audit(db, user_id=current_user.id, action=f"admin.ad_{payload.action}", entity_type="advertisement", entity_id=ad.id)
    db.commit()
    db.refresh(ad)
    return _serialize_ad(ad)


@router.delete("/admin/ads/{ad_id}")
def admin_delete_ad(
    ad_id: int,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    ad = db.get(Advertisement, ad_id)
    if not ad:
        raise HTTPException(status_code=404, detail="Advertisement not found")
    db.delete(ad)
    log_audit(db, user_id=current_user.id, action="admin.ad_delete", entity_type="advertisement", entity_id=ad_id)
    db.commit()
    return {"message": "Advertisement deleted"}


@router.get("/admin/ads/analytics")
def admin_ads_analytics(
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    total = db.scalar(select(func.count(Advertisement.id))) or 0
    active = db.scalar(select(func.count(Advertisement.id)).where(Advertisement.status == "active")) or 0
    pending = db.scalar(select(func.count(Advertisement.id)).where(Advertisement.status == "pending_approval")) or 0
    expired = db.scalar(select(func.count(Advertisement.id)).where(Advertisement.status == "expired")) or 0
    rejected = db.scalar(select(func.count(Advertisement.id)).where(Advertisement.status == "rejected")) or 0
    impressions = db.scalar(select(func.coalesce(func.sum(Advertisement.impressions_count), 0))) or 0
    unique_impressions = db.scalar(select(func.coalesce(func.sum(Advertisement.unique_impressions_count), 0))) or 0
    clicks = db.scalar(select(func.coalesce(func.sum(Advertisement.clicks_count), 0))) or 0
    ctr = round((clicks / impressions) * 100, 2) if impressions > 0 else 0.0
    return {
        "total_ads": total,
        "active_ads": active,
        "pending_ads": pending,
        "expired_ads": expired,
        "rejected_ads": rejected,
        "total_impressions": impressions,
        "unique_impressions": unique_impressions,
        "total_clicks": clicks,
        "overall_ctr_pct": ctr,
    }


# --- Homepage Media CMS (Luxury Hero Videos & Images) ---
@router.get("/homepage-media")
def list_homepage_media(db: Session = Depends(get_db)):
    rows = db.scalars(
        select(HomepageMedia).where(HomepageMedia.is_active.is_(True)).order_by(HomepageMedia.sort_order, HomepageMedia.id)
    ).all()
    return [
        {
            "id": m.id,
            "title": m.title,
            "media_type": m.media_type,
            "media_url": m.media_url,
            "poster_url": m.poster_url,
            "headline": m.headline,
            "subheadline": m.subheadline,
            "sort_order": m.sort_order,
        }
        for m in rows
    ]


@router.post("/admin/homepage-media", status_code=status.HTTP_201_CREATED)
def admin_add_homepage_media(
    payload: HomepageMediaCreate,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    m = HomepageMedia(
        title=payload.title.strip(),
        media_type=payload.media_type,
        media_url=payload.media_url.strip(),
        poster_url=payload.poster_url,
        headline=payload.headline,
        subheadline=payload.subheadline,
        sort_order=payload.sort_order,
        is_active=True,
    )
    db.add(m)
    log_audit(db, user_id=current_user.id, action="admin.homepage_media_add", entity_type="homepage_media", details=m.title)
    db.commit()
    db.refresh(m)
    return {"id": m.id, "title": m.title, "media_type": m.media_type, "media_url": m.media_url}


@router.delete("/admin/homepage-media/{media_id}")
def admin_delete_homepage_media(
    media_id: int,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    m = db.get(HomepageMedia, media_id)
    if not m:
        raise HTTPException(status_code=404, detail="Media item not found")
    db.delete(m)
    db.commit()
    return {"message": "Homepage media removed"}


# --- Category-Specific Hero Media CMS (6 Categories: BUY, RENT, COMMERCIAL, PG, PLOTS, FLATMATE) ---
class CategoryMediaUpdate(BaseModel):
    headline: Optional[str] = None
    subheadline: Optional[str] = None
    search_placeholder: Optional[str] = None
    accent_gradient: Optional[str] = None
    background_image: Optional[str] = None
    background_video: Optional[str] = None
    poster_image: Optional[str] = None
    mobile_image: Optional[str] = None
    fallback_image: Optional[str] = None
    is_active: Optional[bool] = None


def _serialize_category_media(cm: CategoryMedia) -> dict:
    return {
        "id": cm.id,
        "category_key": cm.category_key,
        "category_name": cm.category_name,
        "headline": cm.headline,
        "subheadline": cm.subheadline,
        "search_placeholder": cm.search_placeholder,
        "accent_gradient": cm.accent_gradient,
        "background_image": cm.background_image,
        "background_video": cm.background_video,
        "poster_image": cm.poster_image,
        "mobile_image": cm.mobile_image,
        "fallback_image": cm.fallback_image,
        "is_active": cm.is_active,
        "sort_order": cm.sort_order,
        "updated_at": cm.updated_at,
    }


@router.get("/category-media")
def list_category_media(include_inactive: bool = False, db: Session = Depends(get_db)):
    stmt = select(CategoryMedia)
    if not include_inactive:
        stmt = stmt.where(CategoryMedia.is_active.is_(True))
    rows = db.scalars(stmt.order_by(CategoryMedia.sort_order, CategoryMedia.id)).all()
    return [_serialize_category_media(r) for r in rows]


@router.put("/admin/category-media/{category_key}")
def admin_update_category_media(
    category_key: str,
    payload: CategoryMediaUpdate,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    cm = db.scalar(select(CategoryMedia).where(CategoryMedia.category_key == category_key.lower()))
    if not cm:
        raise HTTPException(status_code=404, detail=f"Category media '{category_key}' not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(cm, k, v)
    log_audit(db, user_id=current_user.id, action="admin.category_media_update", entity_type="category_media", entity_id=cm.id, details=category_key)
    db.commit()
    db.refresh(cm)
    return _serialize_category_media(cm)
