"""
INDIAN HOMES PROPERTIES — Promotional Popup Campaigns & Funnel Analytics API
Supports:
- Public active campaign retrieval (highest priority within schedule, path targeting/exclusion)
- Deduplicated event tracking (impression, click, close, landing_visit)
- Admin RBAC campaign CRUD, persistent DB-backed image upload, live preview
- Real DB-backed funnel analytics (impressions, clicks, closures, visits, booking requests, confirmed bookings, CTR & conversion rate)
- Default Short-Term Stay promotional campaign seeded as DRAFT / DISABLED until real room inventory is configured
"""
from datetime import datetime, timezone
import json
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import (
    get_current_user_optional,
    require_roles,
    ADMIN_ROLES,
    rate_limit,
)
from app.db.session import get_db
from app.models.promo_popups import PromoCampaign, PromoCampaignEvent, StoredMedia
from app.models.short_term_stays import ShortTermBooking
from app.models.users import User
from app.services.audit import log_audit

router = APIRouter(tags=["Promotional Popups"])

ALLOWED_IMAGE_MIMES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/avif": ".avif",
}
MAX_PROMO_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB

DEFAULT_EXCLUDED_PAGES = [
    "/login",
    "/register",
    "/forgot-password",
    "/post-property",
    "/short-term-stays",
    "/my-bookings",
    "/dashboard",
    "/admin",
    "/owner",
]


def _parse_json_list(raw: Optional[str]) -> list:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except Exception:
        return []


def _sanitize_cta_url(url: str) -> str:
    cleaned = (url or "").strip()
    lower = cleaned.lower()
    if not cleaned or lower.startswith(("javascript:", "data:", "vbscript:", "file:")):
        raise HTTPException(status_code=400, detail="Unsafe CTA URL is not allowed.")
    if not (cleaned.startswith("/") or cleaned.startswith("https://") or cleaned.startswith("http://")):
        raise HTTPException(status_code=400, detail="CTA URL must be a relative path (/...) or an http(s) URL.")
    return cleaned


def _validate_image_bytes(data: bytes, content_type: str) -> str:
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(data) > MAX_PROMO_IMAGE_BYTES:
        raise HTTPException(status_code=400, detail="Image size exceeds 5 MB limit.")
    if content_type not in ALLOWED_IMAGE_MIMES:
        raise HTTPException(status_code=400, detail="Only JPEG, PNG, WebP, and AVIF images are allowed.")
    # Basic magic-byte validation
    is_jpeg = data[:3] == b"\xff\xd8\xff"
    is_png = data[:8] == b"\x89PNG\r\n\x1a\n"
    is_webp = data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    is_avif = b"ftyp" in data[:16]
    if not (is_jpeg or is_png or is_webp or is_avif):
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid image.")
    return ALLOWED_IMAGE_MIMES[content_type]


def _path_matches(path: str, patterns: list[str]) -> bool:
    norm = (path or "/").split("?")[0].rstrip("/") or "/"
    for p in patterns:
        clean = (p or "").strip().rstrip("/") or "/"
        if clean == "*":
            return True
        if clean == "/" and norm == "/":
            return True
        if clean != "/" and (norm == clean or norm.startswith(clean + "/")):
            return True
    return False


def _serialize_campaign(c: PromoCampaign, analytics: Optional[dict] = None) -> dict:
    data = {
        "id": c.id,
        "campaign_code": c.campaign_code,
        "name": c.name,
        "label": c.label,
        "headline": c.headline,
        "description": c.description,
        "highlights": _parse_json_list(c.highlights_json),
        "cta_text": c.cta_text,
        "cta_url": c.cta_url,
        "primary_image_url": c.primary_image_url,
        "gallery_images": _parse_json_list(c.gallery_images_json),
        "is_representative_imagery": c.is_representative_imagery,
        "start_at": c.start_at,
        "end_at": c.end_at,
        "target_pages": _parse_json_list(c.target_pages_json),
        "excluded_pages": _parse_json_list(c.excluded_pages_json),
        "priority": c.priority,
        "status": c.status,
        "is_active": c.is_active,
        "created_at": c.created_at,
        "updated_at": c.updated_at,
    }
    if analytics is not None:
        data["analytics"] = analytics
    return data


def _compute_campaign_analytics(db: Session, campaign_id: int) -> dict:
    rows = db.execute(
        select(PromoCampaignEvent.event_type, func.count(PromoCampaignEvent.id))
        .where(PromoCampaignEvent.campaign_id == campaign_id)
        .group_by(PromoCampaignEvent.event_type)
    ).all()
    counts = {r[0]: int(r[1]) for r in rows}
    impressions = counts.get("impression", 0)
    clicks = counts.get("click", 0)
    closes = counts.get("close", 0)
    landing_visits = counts.get("landing_visit", 0)

    booking_requests = db.scalar(
        select(func.count(ShortTermBooking.id)).where(ShortTermBooking.promo_campaign_id == campaign_id)
    ) or 0
    confirmed_bookings = db.scalar(
        select(func.count(ShortTermBooking.id)).where(
            ShortTermBooking.promo_campaign_id == campaign_id,
            ShortTermBooking.status.in_(["confirmed", "checked_in", "completed"]),
        )
    ) or 0

    ctr_pct = round((clicks / impressions) * 100, 2) if impressions > 0 else 0.0
    conversion_rate_pct = round((booking_requests / impressions) * 100, 2) if impressions > 0 else 0.0
    confirmed_rate_pct = round((confirmed_bookings / impressions) * 100, 2) if impressions > 0 else 0.0

    return {
        "impressions": impressions,
        "clicks": clicks,
        "closes": closes,
        "landing_visits": landing_visits,
        "booking_requests": int(booking_requests),
        "confirmed_bookings": int(confirmed_bookings),
        "ctr_pct": ctr_pct,
        "conversion_rate_pct": conversion_rate_pct,
        "confirmed_rate_pct": confirmed_rate_pct,
    }


def ensure_default_draft_campaign(db: Session) -> Optional[PromoCampaign]:
    """Seed the initial Short-Term Stay promotional campaign as DRAFT/DISABLED if none exists."""
    existing = db.scalar(select(PromoCampaign).limit(1))
    if existing:
        return existing

    campaign = PromoCampaign(
        campaign_code="IH-PROMO-STS-01",
        name="Bengaluru Short-Term Stay Launch Promo",
        label="SHORT-TERM STAY",
        headline="NEED A COMFORTABLE ROOM FOR A FEW HOURS?",
        description=(
            "Find clean and comfortable short-stay rooms in Bengaluru. "
            "Choose hourly, day-wise or overnight accommodation according to your requirements."
        ),
        highlights_json=json.dumps([
            "Hourly Stays",
            "Day-use Rooms",
            "Daily Stays",
            "Convenient Bengaluru Locations",
        ]),
        cta_text="CHECK ROOMS & AVAILABILITY",
        cta_url="/short-term-stays",
        primary_image_url="https://images.unsplash.com/photo-1631049307264-da0ec9d70304?auto=format&fit=crop&w=1200&q=80",
        gallery_images_json=json.dumps([
            "https://images.unsplash.com/photo-1631049307264-da0ec9d70304?auto=format&fit=crop&w=1200&q=80",
            "https://images.unsplash.com/photo-1584622650111-993a426fbf0a?auto=format&fit=crop&w=900&q=80",
            "https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=900&q=80",
        ]),
        is_representative_imagery=True,
        target_pages_json=json.dumps(["/", "/properties", "/properties/bengaluru"]),
        excluded_pages_json=json.dumps(DEFAULT_EXCLUDED_PAGES),
        priority=10,
        status="draft",
        is_active=False,  # Approved policy: stays DRAFT/DISABLED until real room inventory is configured
    )
    db.add(campaign)
    db.flush()
    return campaign


# ==============================================================================
# Schemas
# ==============================================================================
class PromoCampaignCreate(BaseModel):
    name: str = Field(min_length=3, max_length=200)
    label: str = Field(default="SHORT-TERM STAY", min_length=2, max_length=80)
    headline: str = Field(min_length=5, max_length=255)
    description: str = Field(min_length=10, max_length=2000)
    highlights: list[str] = Field(default_factory=lambda: [
        "Hourly Stays", "Day-use Rooms", "Daily Stays", "Convenient Bengaluru Locations"
    ])
    cta_text: str = Field(default="CHECK ROOMS & AVAILABILITY", min_length=2, max_length=120)
    cta_url: str = Field(default="/short-term-stays", max_length=500)
    primary_image_url: Optional[str] = Field(default=None, max_length=600)
    gallery_images: list[str] = Field(default_factory=list)
    is_representative_imagery: bool = True
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    target_pages: list[str] = Field(default_factory=lambda: ["/", "/properties"])
    excluded_pages: list[str] = Field(default_factory=lambda: list(DEFAULT_EXCLUDED_PAGES))
    priority: int = Field(default=10, ge=1, le=1000)
    is_active: bool = False


class PromoCampaignUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=3, max_length=200)
    label: Optional[str] = Field(default=None, min_length=2, max_length=80)
    headline: Optional[str] = Field(default=None, min_length=5, max_length=255)
    description: Optional[str] = Field(default=None, min_length=10, max_length=2000)
    highlights: Optional[list[str]] = None
    cta_text: Optional[str] = Field(default=None, min_length=2, max_length=120)
    cta_url: Optional[str] = Field(default=None, max_length=500)
    primary_image_url: Optional[str] = Field(default=None, max_length=600)
    gallery_images: Optional[list[str]] = None
    is_representative_imagery: Optional[bool] = None
    start_at: Optional[datetime] = None
    end_at: Optional[datetime] = None
    target_pages: Optional[list[str]] = None
    excluded_pages: Optional[list[str]] = None
    priority: Optional[int] = Field(default=None, ge=1, le=1000)
    is_active: Optional[bool] = None
    status: Optional[str] = Field(default=None, pattern="^(draft|active|paused|archived)$")


class PromoEventTrackRequest(BaseModel):
    event_type: str = Field(pattern="^(impression|click|close|landing_visit)$")
    visitor_id: str = Field(min_length=4, max_length=80)
    page_path: Optional[str] = Field(default="/", max_length=255)
    dedup_key: Optional[str] = Field(default=None, max_length=160)


# ==============================================================================
# Public Endpoints
# ==============================================================================
@router.get("/promo-popups/active")
def get_active_promo_popup(
    path: str = Query(default="/", max_length=255),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    if _path_matches(path, DEFAULT_EXCLUDED_PAGES):
        return {"campaign": None}

    campaigns = db.scalars(
        select(PromoCampaign)
        .where(
            PromoCampaign.is_active.is_(True),
            PromoCampaign.status == "active",
        )
        .order_by(PromoCampaign.priority.desc(), PromoCampaign.created_at.desc())
    ).all()

    for c in campaigns:
        if c.start_at:
            s_at = c.start_at if c.start_at.tzinfo else c.start_at.replace(tzinfo=timezone.utc)
            if now < s_at:
                continue
        if c.end_at:
            e_at = c.end_at if c.end_at.tzinfo else c.end_at.replace(tzinfo=timezone.utc)
            if now > e_at:
                continue
        excluded = _parse_json_list(c.excluded_pages_json)
        if excluded and _path_matches(path, excluded):
            continue
        targets = _parse_json_list(c.target_pages_json)
        if targets and not _path_matches(path, targets):
            continue
        return {"campaign": _serialize_campaign(c)}

    return {"campaign": None}


@router.post("/promo-popups/{campaign_id}/events", dependencies=[Depends(rate_limit(60, 60))])
def track_promo_popup_event(
    campaign_id: int,
    payload: PromoEventTrackRequest,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    campaign = db.get(PromoCampaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    dedup = payload.dedup_key or f"{campaign_id}:{payload.visitor_id}:{payload.event_type}:{datetime.now(timezone.utc).strftime('%Y-%m-%d')}"
    existing = db.scalar(
        select(PromoCampaignEvent.id).where(
            PromoCampaignEvent.campaign_id == campaign_id,
            PromoCampaignEvent.dedup_key == dedup,
        )
    )
    if existing:
        return {"recorded": False, "deduplicated": True}

    ev = PromoCampaignEvent(
        campaign_id=campaign_id,
        event_type=payload.event_type,
        visitor_id=payload.visitor_id.strip()[:80],
        user_id=current_user.id if current_user else None,
        page_path=(payload.page_path or "/")[:255],
        dedup_key=dedup[:160],
    )
    db.add(ev)
    db.commit()
    return {"recorded": True, "deduplicated": False}


# ==============================================================================
# Admin Endpoints (RBAC Protected)
# ==============================================================================
@router.get("/admin/promo-popups")
def admin_list_promo_campaigns(
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    ensure_default_draft_campaign(db)
    db.commit()
    campaigns = db.scalars(
        select(PromoCampaign).order_by(PromoCampaign.priority.desc(), PromoCampaign.created_at.desc())
    ).all()
    items = [_serialize_campaign(c, analytics=_compute_campaign_analytics(db, c.id)) for c in campaigns]
    return {"items": items, "total": len(items)}


@router.post("/admin/promo-popups", status_code=status.HTTP_201_CREATED)
def admin_create_promo_campaign(
    payload: PromoCampaignCreate,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    cta_url = _sanitize_cta_url(payload.cta_url)
    if payload.start_at and payload.end_at and payload.end_at <= payload.start_at:
        raise HTTPException(status_code=400, detail="End date must be after start date.")

    campaign = PromoCampaign(
        campaign_code=f"IH-PROMO-{uuid.uuid4().hex[:6].upper()}",
        name=payload.name.strip(),
        label=payload.label.strip(),
        headline=payload.headline.strip(),
        description=payload.description.strip(),
        highlights_json=json.dumps([h.strip() for h in payload.highlights if h.strip()]),
        cta_text=payload.cta_text.strip(),
        cta_url=cta_url,
        primary_image_url=payload.primary_image_url.strip() if payload.primary_image_url else None,
        gallery_images_json=json.dumps([g.strip() for g in payload.gallery_images if g.strip()]),
        is_representative_imagery=payload.is_representative_imagery,
        start_at=payload.start_at,
        end_at=payload.end_at,
        target_pages_json=json.dumps(payload.target_pages),
        excluded_pages_json=json.dumps(payload.excluded_pages or DEFAULT_EXCLUDED_PAGES),
        priority=payload.priority,
        status="active" if payload.is_active else "draft",
        is_active=payload.is_active,
        created_by_user_id=current_user.id,
    )
    db.add(campaign)
    db.flush()
    log_audit(
        db,
        user_id=current_user.id,
        action="admin.promo_campaign.create",
        entity_type="promo_campaign",
        entity_id=campaign.id,
        details=f"Created promo campaign {campaign.campaign_code} (active={campaign.is_active})",
    )
    db.commit()
    db.refresh(campaign)
    return _serialize_campaign(campaign, analytics=_compute_campaign_analytics(db, campaign.id))


@router.put("/admin/promo-popups/{campaign_id}")
def admin_update_promo_campaign(
    campaign_id: int,
    payload: PromoCampaignUpdate,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    campaign = db.get(PromoCampaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found.")

    if payload.name is not None:
        campaign.name = payload.name.strip()
    if payload.label is not None:
        campaign.label = payload.label.strip()
    if payload.headline is not None:
        campaign.headline = payload.headline.strip()
    if payload.description is not None:
        campaign.description = payload.description.strip()
    if payload.highlights is not None:
        campaign.highlights_json = json.dumps([h.strip() for h in payload.highlights if h.strip()])
    if payload.cta_text is not None:
        campaign.cta_text = payload.cta_text.strip()
    if payload.cta_url is not None:
        campaign.cta_url = _sanitize_cta_url(payload.cta_url)
    if payload.primary_image_url is not None:
        campaign.primary_image_url = payload.primary_image_url.strip() or None
    if payload.gallery_images is not None:
        campaign.gallery_images_json = json.dumps([g.strip() for g in payload.gallery_images if g.strip()])
    if payload.is_representative_imagery is not None:
        campaign.is_representative_imagery = payload.is_representative_imagery
    if payload.start_at is not None:
        campaign.start_at = payload.start_at
    if payload.end_at is not None:
        campaign.end_at = payload.end_at
    if payload.target_pages is not None:
        campaign.target_pages_json = json.dumps(payload.target_pages)
    if payload.excluded_pages is not None:
        campaign.excluded_pages_json = json.dumps(payload.excluded_pages)
    if payload.priority is not None:
        campaign.priority = payload.priority
    if payload.is_active is not None:
        campaign.is_active = payload.is_active
        campaign.status = "active" if payload.is_active else "paused"
    if payload.status is not None:
        campaign.status = payload.status
        campaign.is_active = payload.status == "active"

    log_audit(
        db,
        user_id=current_user.id,
        action="admin.promo_campaign.update",
        entity_type="promo_campaign",
        entity_id=campaign.id,
        details=f"Updated promo campaign {campaign.campaign_code} (status={campaign.status})",
    )
    db.commit()
    db.refresh(campaign)
    return _serialize_campaign(campaign, analytics=_compute_campaign_analytics(db, campaign.id))


@router.delete("/admin/promo-popups/{campaign_id}")
def admin_delete_promo_campaign(
    campaign_id: int,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    campaign = db.get(PromoCampaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    code = campaign.campaign_code
    db.delete(campaign)
    log_audit(
        db,
        user_id=current_user.id,
        action="admin.promo_campaign.delete",
        entity_type="promo_campaign",
        entity_id=campaign_id,
        details=f"Deleted promo campaign {code}",
    )
    db.commit()
    return {"deleted": True, "id": campaign_id}


@router.get("/admin/promo-popups/{campaign_id}/analytics")
def admin_promo_campaign_analytics(
    campaign_id: int,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    campaign = db.get(PromoCampaign, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    return {
        "campaign_id": campaign.id,
        "campaign_code": campaign.campaign_code,
        "name": campaign.name,
        "analytics": _compute_campaign_analytics(db, campaign.id),
    }


@router.post("/admin/promo-popups/upload-image")
async def admin_upload_promo_image(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    data = await file.read()
    ext = _validate_image_bytes(data, file.content_type or "")
    filename = f"promo_{uuid.uuid4().hex[:14]}{ext}"

    # Write disk cache copy + persistent DB BYTEA copy
    promo_dir = Path(settings.UPLOAD_DIR) / "promo"
    promo_dir.mkdir(parents=True, exist_ok=True)
    try:
        (promo_dir / filename).write_bytes(data)
    except Exception:
        pass

    media = StoredMedia(
        category="promo",
        filename=filename,
        original_filename=(file.filename or filename)[:255],
        mime_type=file.content_type or "image/jpeg",
        size_bytes=len(data),
        image_data=data,
        is_private=False,
        uploaded_by_user_id=current_user.id,
    )
    db.add(media)
    db.commit()
    return {
        "url": f"/uploads/promo/{filename}",
        "filename": filename,
        "mime_type": media.mime_type,
        "size_bytes": media.size_bytes,
    }
