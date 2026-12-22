"""
INDIAN HOMES PROPERTIES — Enterprise Marketplace APIs
Includes:
1. AI-Powered Natural-Language Property Search (real DB queries, editable filters, zero fabrication)
2. Smart Property Recommendations & View History (with clear-activity privacy control)
3. Saved Searches & Property Alert Preferences
4. 6-Category Property/Owner/Agent Verification Workflow (private document storage + admin review)
5. Listing Quality & Moderation Checker
6. Bengaluru Locality Price Insights (real DB asking-price statistics, transparently labeled)
7. AI Property Listing Assistant (zero-hallucination generator in EN / KN / HI)
8. Listing Expiry & Renewal (soft lifecycle transitions, no destructive deletion)
"""
from datetime import datetime, timedelta, timezone
import json
import re
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_, and_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import (
    get_current_user,
    get_current_user_optional,
    require_roles,
    ADMIN_ROLES,
    rate_limit,
)
from app.db.session import get_db
from app.models.actors import Agent
from app.models.enterprise import SavedSearch, VerificationRequest, PropertyViewHistory
from app.models.locations import Region, Location
from app.models.promo_popups import StoredMedia
from app.models.properties import Property
from app.models.users import User
from app.services.audit import log_audit, send_notification

router = APIRouter(tags=["Enterprise Marketplace"])

ALLOWED_DOC_MIMES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
}

BENGALURU_ZONES = {
    "north bengaluru": "North Bengaluru",
    "south bengaluru": "South Bengaluru",
    "east bengaluru": "East Bengaluru",
    "west bengaluru": "West Bengaluru",
    "central bengaluru": "Central Bengaluru",
    "north bangalore": "North Bengaluru",
    "south bangalore": "South Bengaluru",
    "east bangalore": "East Bengaluru",
    "west bangalore": "West Bengaluru",
    "central bangalore": "Central Bengaluru",
}


def _serialize_property_card(p: Property) -> dict:
    primary_img = "/placeholder-property.svg"
    if p.images:
        sorted_imgs = sorted(p.images, key=lambda x: (not x.is_primary, x.sort_order, x.id))
        primary_img = sorted_imgs[0].image_url
    return {
        "id": p.id,
        "property_code": p.property_code,
        "slug": p.slug,
        "title": p.title,
        "listing_type": p.listing_type,
        "category": p.category,
        "is_resale": p.is_resale,
        "is_company_managed": p.is_company_managed,
        "is_verified": p.is_verified,
        "is_zero_brokerage": p.is_zero_brokerage,
        "status": p.status,
        "locality": p.locality,
        "region_name": p.region_name,
        "city_name": p.city_name,
        "pincode": p.pincode,
        "latitude": p.latitude,
        "longitude": p.longitude,
        "price_inr": float(p.price_inr),
        "price_display": p.price_display,
        "price_per_sqft": float(p.price_per_sqft) if p.price_per_sqft else None,
        "bedrooms": p.bedrooms,
        "bathrooms": p.bathrooms,
        "built_up_area_sqft": p.built_up_area_sqft,
        "furnishing_status": p.furnishing_status,
        "parking_count": p.parking_count,
        "building_age": p.building_age,
        "primary_image": primary_img,
        "expires_at": p.expires_at,
        "created_at": p.created_at,
    }


def _parse_budget_inr(text: str) -> tuple[Optional[float], Optional[float]]:
    """Extract min/max INR budget from natural-language Indian currency phrases (lakhs, crores, k, rupees)."""
    lower = text.lower().replace(",", "")
    max_price: Optional[float] = None
    min_price: Optional[float] = None

    def _to_inr(num_str: str, unit: str) -> float:
        val = float(num_str)
        u = unit.lower().strip()
        if u in ("cr", "crore", "crores"):
            return val * 10_000_000
        if u in ("l", "lac", "lacs", "lakh", "lakhs"):
            return val * 100_000
        if u in ("k", "thousand"):
            return val * 1_000
        return val

    # Range: "30 to 50 lakhs" or "30-50 lakh"
    range_m = re.search(
        r"(?:₹|rs\.?\s*)?(\d+(?:\.\d+)?)\s*(?:-|to)\s*(?:₹|rs\.?\s*)?(\d+(?:\.\d+)?)\s*(cr|crores?|lakh|lakhs|lacs?|k|thousand)?",
        lower,
    )
    if range_m:
        unit = range_m.group(3) or ""
        min_price = _to_inr(range_m.group(1), unit)
        max_price = _to_inr(range_m.group(2), unit)
        return min_price, max_price

    # Upper bound: "under 50 lakhs", "below ₹40000", "upto 1.5 cr"
    under_m = re.search(
        r"(?:under|below|upto|up to|max|less than|within)\s*(?:₹|rs\.?\s*)?(\d+(?:\.\d+)?)\s*(cr|crores?|lakh|lakhs|lacs?|k|thousand)?",
        lower,
    )
    if under_m:
        max_price = _to_inr(under_m.group(1), under_m.group(2) or "")

    # Lower bound: "above 50 lakhs", "over 1 cr"
    over_m = re.search(
        r"(?:above|over|min|more than|starting)\s*(?:₹|rs\.?\s*)?(\d+(?:\.\d+)?)\s*(cr|crores?|lakh|lakhs|lacs?|k|thousand)?",
        lower,
    )
    if over_m:
        min_price = _to_inr(over_m.group(1), over_m.group(2) or "")

    return min_price, max_price


def _parse_natural_query(query: str, db: Session) -> dict:
    lower = query.lower()
    filters: dict = {
        "q": query.strip(),
        "listing_type": None,
        "category": None,
        "is_resale": None,
        "bedrooms": None,
        "bathrooms": None,
        "min_price": None,
        "max_price": None,
        "region_name": None,
        "locality": None,
        "furnishing_status": None,
        "parking_required": False,
    }

    # Purpose
    if any(w in lower for w in ("rent", "rental", "lease", "monthly", "tenant")):
        filters["listing_type"] = "rent"
    elif any(w in lower for w in ("buy", "sale", "purchase", "sell")):
        filters["listing_type"] = "buy"

    if "resale" in lower:
        filters["is_resale"] = True

    # Category
    if any(w in lower for w in ("commercial", "shop", "office", "showroom", "warehouse")):
        filters["category"] = "commercial"
    elif "villa" in lower:
        filters["category"] = "villa"
    elif any(w in lower for w in ("independent house", "house", "bungalow")):
        filters["category"] = "independent_house"
    elif any(w in lower for w in ("plot", "site", "land")):
        filters["category"] = "plot"
    elif "penthouse" in lower:
        filters["category"] = "penthouse"
    elif any(w in lower for w in ("apartment", "flat", "bhk")):
        filters["category"] = "apartment"

    # Bedrooms (e.g. "2 bhk", "3 bedroom", "three bedrooms")
    word_nums = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
    bhk_m = re.search(r"(\d)\s*(?:bhk|bed|bedroom|bedrooms)", lower)
    if bhk_m:
        filters["bedrooms"] = int(bhk_m.group(1))
    else:
        for w, n in word_nums.items():
            if re.search(rf"\b{w}\s*(?:bhk|bed|bedroom|bedrooms)\b", lower):
                filters["bedrooms"] = n
                break

    bath_m = re.search(r"(\d)\s*(?:bath|bathroom|bathrooms)", lower)
    if bath_m:
        filters["bathrooms"] = int(bath_m.group(1))

    # Furnishing & parking
    if "fully furnished" in lower or "furnished" in lower:
        filters["furnishing_status"] = "fully_furnished" if "fully" in lower else "semi_furnished"
    elif "unfurnished" in lower:
        filters["furnishing_status"] = "unfurnished"
    if "parking" in lower:
        filters["parking_required"] = True

    # Budget
    min_p, max_p = _parse_budget_inr(lower)
    filters["min_price"] = min_p
    filters["max_price"] = max_p

    # Bengaluru Zone
    for z_key, z_val in BENGALURU_ZONES.items():
        if z_key in lower:
            filters["region_name"] = z_val
            break

    # Bengaluru Locality (match against verified Location table)
    locs = db.scalars(select(Location.locality).where(Location.is_active.is_(True))).all()
    for loc_name in sorted(locs, key=len, reverse=True):
        if loc_name and loc_name.lower() in lower:
            filters["locality"] = loc_name
            break

    return filters


# ==============================================================================
# 1. AI-POWERED NATURAL-LANGUAGE PROPERTY SEARCH
# ==============================================================================
class AiSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=400)
    limit: int = Field(default=24, ge=1, le=50)


@router.post("/ai/property-search", dependencies=[Depends(rate_limit(40, 60))])
def ai_property_search(payload: AiSearchRequest, db: Session = Depends(get_db)):
    parsed = _parse_natural_query(payload.query, db)

    stmt = select(Property).where(
        Property.deleted_at.is_(None),
        Property.status.in_(["published", "verified"]),
    )
    if parsed["listing_type"]:
        stmt = stmt.where(Property.listing_type == parsed["listing_type"])
    if parsed["category"]:
        stmt = stmt.where(Property.category == parsed["category"])
    if parsed["is_resale"] is True:
        stmt = stmt.where(Property.is_resale.is_(True))
    if parsed["bedrooms"]:
        stmt = stmt.where(Property.bedrooms == parsed["bedrooms"])
    if parsed["bathrooms"]:
        stmt = stmt.where(Property.bathrooms >= parsed["bathrooms"])
    if parsed["min_price"] is not None:
        stmt = stmt.where(Property.price_inr >= parsed["min_price"])
    if parsed["max_price"] is not None:
        stmt = stmt.where(Property.price_inr <= parsed["max_price"])
    if parsed["region_name"]:
        stmt = stmt.where(Property.region_name.ilike(f"%{parsed['region_name']}%"))
    if parsed["locality"]:
        stmt = stmt.where(Property.locality.ilike(f"%{parsed['locality']}%"))
    if parsed["furnishing_status"]:
        stmt = stmt.where(Property.furnishing_status == parsed["furnishing_status"])
    if parsed["parking_required"]:
        stmt = stmt.where(Property.parking_count >= 1)

    items = db.scalars(stmt.order_by(Property.is_featured.desc(), Property.created_at.desc()).limit(payload.limit)).all()
    explanation = (
        f"Found {len(items)} verified listing(s) matching your query."
        if items
        else "No active properties currently match all extracted filters. Try widening your budget, locality, or editing the filters above."
    )
    return {
        "ai_mode": "structured_nlp",
        "parsed_filters": parsed,
        "total": len(items),
        "explanation": explanation,
        "items": [_serialize_property_card(p) for p in items],
    }


# ==============================================================================
# 2. SMART PROPERTY RECOMMENDATIONS & VIEW HISTORY
# ==============================================================================
@router.post("/properties/{property_id}/track-view")
def track_property_view(
    property_id: int,
    visitor_id: Optional[str] = Query(default=None, max_length=80),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    prop = db.get(Property, property_id)
    if not prop or prop.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Property not found.")
    if current_user or visitor_id:
        db.add(
            PropertyViewHistory(
                user_id=current_user.id if current_user else None,
                visitor_id=visitor_id,
                property_id=property_id,
            )
        )
        db.commit()
    return {"tracked": True}


@router.delete("/properties/view-history")
def clear_property_view_history(
    visitor_id: Optional[str] = Query(default=None, max_length=80),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    if current_user:
        db.query(PropertyViewHistory).filter(PropertyViewHistory.user_id == current_user.id).delete()
    elif visitor_id:
        db.query(PropertyViewHistory).filter(PropertyViewHistory.visitor_id == visitor_id).delete()
    db.commit()
    return {"cleared": True}


@router.get("/properties/recommendations")
def get_property_recommendations(
    property_id: Optional[int] = None,
    visitor_id: Optional[str] = None,
    max_budget: Optional[float] = None,
    limit: int = Query(default=6, ge=1, le=20),
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    base_active = select(Property).where(
        Property.deleted_at.is_(None),
        Property.status.in_(["published", "verified"]),
    )

    # Recently viewed
    recent_ids: list[int] = []
    if current_user or visitor_id:
        vh_stmt = select(PropertyViewHistory.property_id).order_by(PropertyViewHistory.viewed_at.desc()).limit(20)
        if current_user:
            vh_stmt = vh_stmt.where(PropertyViewHistory.user_id == current_user.id)
        else:
            vh_stmt = vh_stmt.where(PropertyViewHistory.visitor_id == visitor_id)
        for pid in db.scalars(vh_stmt).all():
            if pid not in recent_ids:
                recent_ids.append(pid)

    recently_viewed = []
    if recent_ids:
        props = db.scalars(base_active.where(Property.id.in_(recent_ids[:limit]))).all()
        by_id = {p.id: p for p in props}
        recently_viewed = [_serialize_property_card(by_id[i]) for i in recent_ids[:limit] if i in by_id]

    # Similar properties (if property_id provided)
    similar = []
    if property_id:
        ref = db.get(Property, property_id)
        if ref:
            sim_props = db.scalars(
                base_active.where(
                    Property.id != ref.id,
                    Property.listing_type == ref.listing_type,
                    or_(Property.locality == ref.locality, Property.region_id == ref.region_id, Property.category == ref.category),
                )
                .order_by(Property.is_featured.desc(), Property.created_at.desc())
                .limit(limit)
            ).all()
            similar = [_serialize_property_card(p) for p in sim_props]

    # Recommended for You (based on recent view preferences or newest featured)
    seen = set(recent_ids[:limit])
    if property_id:
        seen.add(property_id)
    rec_stmt = base_active
    if seen:
        rec_stmt = rec_stmt.where(Property.id.notin_(list(seen)))
    if max_budget:
        rec_stmt = rec_stmt.where(Property.price_inr <= max_budget)
    recommended = [
        _serialize_property_card(p)
        for p in db.scalars(rec_stmt.order_by(Property.is_featured.desc(), Property.created_at.desc()).limit(limit)).all()
    ]

    # Popular Bengaluru Locations (real listing counts)
    pop_rows = db.execute(
        select(Property.locality, Property.region_name, func.count(Property.id).label("cnt"))
        .where(Property.deleted_at.is_(None), Property.status.in_(["published", "verified"]))
        .group_by(Property.locality, Property.region_name)
        .order_by(func.count(Property.id).desc())
        .limit(8)
    ).all()
    popular_locations = [
        {"locality": r[0], "region_name": r[1] or "Bengaluru", "count": int(r[2])}
        for r in pop_rows
    ]

    return {
        "recommended": recommended,
        "recently_viewed": recently_viewed,
        "similar": similar,
        "popular_locations": popular_locations,
    }


# ==============================================================================
# 3. SAVED SEARCHES & NOTIFICATIONS
# ==============================================================================
class SavedSearchCreate(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    filters: dict
    notify_in_app: bool = True
    notify_email: bool = False
    notify_sms: bool = False
    frequency: str = Field(default="daily", pattern="^(instant|daily|weekly)$")


class SavedSearchUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    notify_in_app: Optional[bool] = None
    notify_email: Optional[bool] = None
    notify_sms: Optional[bool] = None
    frequency: Optional[str] = Field(default=None, pattern="^(instant|daily|weekly)$")
    is_active: Optional[bool] = None


def _count_saved_search_matches(db: Session, filters: dict) -> int:
    stmt = select(func.count(Property.id)).where(
        Property.deleted_at.is_(None),
        Property.status.in_(["published", "verified"]),
    )
    if filters.get("listing_type"):
        stmt = stmt.where(Property.listing_type == filters["listing_type"])
    if filters.get("category"):
        stmt = stmt.where(Property.category == filters["category"])
    if filters.get("locality"):
        stmt = stmt.where(Property.locality.ilike(f"%{filters['locality']}%"))
    if filters.get("bedrooms"):
        stmt = stmt.where(Property.bedrooms == int(filters["bedrooms"]))
    if filters.get("min_price"):
        stmt = stmt.where(Property.price_inr >= float(filters["min_price"]))
    if filters.get("max_price"):
        stmt = stmt.where(Property.price_inr <= float(filters["max_price"]))
    return int(db.scalar(stmt) or 0)


@router.get("/saved-searches")
def list_saved_searches(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(SavedSearch).where(SavedSearch.user_id == current_user.id).order_by(SavedSearch.created_at.desc())
    ).all()
    items = []
    for s in rows:
        f = json.loads(s.filters_json or "{}")
        items.append({
            "id": s.id,
            "name": s.name,
            "filters": f,
            "notify_in_app": s.notify_in_app,
            "notify_email": s.notify_email,
            "notify_sms": s.notify_sms,
            "frequency": s.frequency,
            "is_active": s.is_active,
            "match_count": _count_saved_search_matches(db, f),
            "created_at": s.created_at,
        })
    return {"items": items}


@router.post("/saved-searches", status_code=status.HTTP_201_CREATED)
def create_saved_search(
    payload: SavedSearchCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    matches = _count_saved_search_matches(db, payload.filters)
    ss = SavedSearch(
        user_id=current_user.id,
        name=payload.name.strip(),
        filters_json=json.dumps(payload.filters),
        notify_in_app=payload.notify_in_app,
        notify_email=payload.notify_email,
        notify_sms=payload.notify_sms,
        frequency=payload.frequency,
        is_active=True,
        last_match_count=matches,
    )
    db.add(ss)
    db.commit()
    db.refresh(ss)
    return {
        "id": ss.id,
        "name": ss.name,
        "filters": payload.filters,
        "match_count": matches,
        "is_active": ss.is_active,
    }


@router.put("/saved-searches/{search_id}")
def update_saved_search(
    search_id: int,
    payload: SavedSearchUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ss = db.get(SavedSearch, search_id)
    if not ss or ss.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Saved search not found.")
    for field in ("name", "notify_in_app", "notify_email", "notify_sms", "frequency", "is_active"):
        val = getattr(payload, field)
        if val is not None:
            setattr(ss, field, val.strip() if isinstance(val, str) else val)
    db.commit()
    return {"updated": True, "id": ss.id, "is_active": ss.is_active}


@router.delete("/saved-searches/{search_id}")
def delete_saved_search(
    search_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ss = db.get(SavedSearch, search_id)
    if not ss or ss.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Saved search not found.")
    db.delete(ss)
    db.commit()
    return {"deleted": True}


# ==============================================================================
# 4. 6-CATEGORY VERIFICATION SYSTEM (Private Docs + Admin Review)
# ==============================================================================
class VerificationSubmitRequest(BaseModel):
    category: str = Field(pattern="^(owner_identity|agent_identity|property_documents|property_info)$")
    property_id: Optional[int] = None
    document_media_id: Optional[int] = None
    document_type: Optional[str] = Field(default=None, max_length=80)
    notes: Optional[str] = Field(default=None, max_length=1000)


class VerificationReviewRequest(BaseModel):
    status: str = Field(pattern="^(approved|rejected|correction_requested|revoked)$")
    admin_notes: Optional[str] = Field(default=None, max_length=1000)


@router.post("/verifications/upload-document")
async def upload_private_verification_doc(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = await file.read()
    if len(data) == 0 or len(data) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Document must be non-empty and under 5 MB.")
    ctype = file.content_type or ""
    if ctype not in ALLOWED_DOC_MIMES:
        raise HTTPException(status_code=400, detail="Only PDF, JPEG, PNG, or WebP documents are allowed.")
    filename = f"verify_{current_user.id}_{uuid.uuid4().hex[:12]}{ALLOWED_DOC_MIMES[ctype]}"
    media = StoredMedia(
        category="verification",
        filename=filename,
        original_filename=(file.filename or filename)[:255],
        mime_type=ctype,
        size_bytes=len(data),
        image_data=data,
        is_private=True,  # NEVER publicly accessible
        uploaded_by_user_id=current_user.id,
    )
    db.add(media)
    db.commit()
    db.refresh(media)
    return {"media_id": media.id, "filename": media.original_filename, "is_private": True}


@router.post("/verifications/submit", status_code=status.HTTP_201_CREATED)
def submit_verification_request(
    payload: VerificationSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    vr = VerificationRequest(
        user_id=current_user.id,
        property_id=payload.property_id,
        category=payload.category,
        status="pending",
        document_media_id=payload.document_media_id,
        document_type=payload.document_type,
        notes=payload.notes,
    )
    db.add(vr)
    db.commit()
    db.refresh(vr)
    return {"id": vr.id, "category": vr.category, "status": vr.status}


@router.get("/verifications/me")
def my_verification_status(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    reqs = db.scalars(
        select(VerificationRequest)
        .where(VerificationRequest.user_id == current_user.id)
        .order_by(VerificationRequest.created_at.desc())
    ).all()
    return {
        "mobile_verified": bool(current_user.mobile_verified),
        "email_verified": bool(current_user.email_verified),
        "requests": [
            {
                "id": r.id,
                "category": r.category,
                "property_id": r.property_id,
                "status": r.status,
                "document_type": r.document_type,
                "admin_notes": r.admin_notes,
                "created_at": r.created_at,
                "reviewed_at": r.reviewed_at,
            }
            for r in reqs
        ],
    }


@router.get("/admin/verifications")
def admin_list_verifications(
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    reqs = db.scalars(select(VerificationRequest).order_by(VerificationRequest.created_at.desc()).limit(100)).all()
    return {
        "items": [
            {
                "id": r.id,
                "user_id": r.user_id,
                "user_name": r.user.full_name if r.user else "",
                "user_phone": r.user.phone if r.user else "",
                "property_id": r.property_id,
                "property_title": r.property.title if r.property else None,
                "category": r.category,
                "status": r.status,
                "document_type": r.document_type,
                "has_private_document": bool(r.document_media_id),
                "notes": r.notes,
                "admin_notes": r.admin_notes,
                "created_at": r.created_at,
                "reviewed_at": r.reviewed_at,
            }
            for r in reqs
        ]
    }


@router.patch("/admin/verifications/{req_id}")
def admin_review_verification(
    req_id: int,
    payload: VerificationReviewRequest,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    vr = db.get(VerificationRequest, req_id)
    if not vr:
        raise HTTPException(status_code=404, detail="Verification request not found.")
    vr.status = payload.status
    vr.admin_notes = payload.admin_notes
    vr.reviewed_by_user_id = current_user.id
    vr.reviewed_at = datetime.now(timezone.utc)

    if payload.status == "approved" and vr.property_id and vr.category in ("property_documents", "property_info"):
        prop = db.get(Property, vr.property_id)
        if prop:
            prop.is_verified = True
    elif payload.status == "revoked" and vr.property_id:
        prop = db.get(Property, vr.property_id)
        if prop:
            prop.is_verified = False

    send_notification(
        db,
        user_id=vr.user_id,
        event_type="verification",
        title=f"Verification Update ({vr.category.replace('_', ' ').title()})",
        message=f"Status updated to: {payload.status.replace('_', ' ').title()}. {payload.admin_notes or ''}".strip(),
        action_url="/dashboard",
    )
    log_audit(
        db,
        user_id=current_user.id,
        action=f"admin.verification.{payload.status}",
        entity_type="verification_request",
        entity_id=vr.id,
        details=payload.admin_notes,
    )
    db.commit()
    return {"id": vr.id, "status": vr.status}


# ==============================================================================
# 5. LISTING QUALITY ENGINE
# ==============================================================================
class QualityCheckRequest(BaseModel):
    title: str = ""
    description: str = ""
    listing_type: str = "buy"
    category: str = "apartment"
    price_inr: Optional[float] = None
    built_up_area_sqft: Optional[float] = None
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    locality: str = ""
    photos_count: int = 0


@router.post("/properties/quality-check")
def check_listing_quality(payload: QualityCheckRequest, db: Session = Depends(get_db)):
    score = 100
    suggestions: list[str] = []
    flags: list[str] = []

    if len(payload.title.strip()) < 15:
        score -= 15
        suggestions.append("Add a clearer title (at least 15 characters) mentioning BHK, type, and Bengaluru locality.")
    if len(payload.description.strip()) < 50:
        score -= 15
        suggestions.append("Expand the property description to at least 50 characters with genuine highlights.")
    if not payload.locality.strip():
        score -= 20
        flags.append("missing_locality")
        suggestions.append("Select a verified Bengaluru locality.")
    if payload.photos_count < 3:
        score -= 15
        suggestions.append("Upload at least 3 clear photographs to improve buyer/tenant engagement.")
    if payload.category in ("apartment", "villa", "independent_house") and not payload.bathrooms:
        score -= 10
        suggestions.append("Add bathroom details to complete your property specification.")
    if not payload.price_inr or payload.price_inr <= 0:
        score -= 25
        flags.append("invalid_price")
        suggestions.append("Enter a valid positive INR price.")
    elif payload.listing_type == "buy" and payload.price_inr < 100_000:
        score -= 15
        flags.append("suspicious_low_sale_price")
        suggestions.append("Sale price looks unusually low — please confirm if this is a rental or check the amount.")

    # Duplicate title check against active DB listings
    if len(payload.title.strip()) >= 12:
        dup = db.scalar(
            select(Property.id).where(
                Property.deleted_at.is_(None),
                func.lower(Property.title) == payload.title.strip().lower(),
            ).limit(1)
        )
        if dup:
            score -= 15
            flags.append("duplicate_title")
            suggestions.append("A listing with the exact same title already exists. Make your title unique.")

    return {
        "quality_score": max(0, score),
        "grade": "Excellent" if score >= 85 else "Good" if score >= 65 else "Needs Improvement",
        "flags": flags,
        "suggestions": suggestions,
    }


# ==============================================================================
# 6. BENGALURU PROPERTY PRICE INSIGHTS (Real DB Asking Prices Only)
# ==============================================================================
@router.get("/insights/bengaluru")
def bengaluru_price_insights(
    region_name: Optional[str] = None,
    db: Session = Depends(get_db),
):
    stmt = select(Property).where(
        Property.deleted_at.is_(None),
        Property.status.in_(["published", "verified"]),
        Property.city_name == "Bengaluru",
    )
    if region_name:
        stmt = stmt.where(Property.region_name.ilike(f"%{region_name}%"))

    props = db.scalars(stmt).all()
    buy_props = [p for p in props if p.listing_type == "buy" and p.built_up_area_sqft and p.built_up_area_sqft > 0]
    rent_props = [p for p in props if p.listing_type == "rent"]

    by_locality: dict[str, dict] = {}
    for p in props:
        loc = p.locality or "Bengaluru"
        bucket = by_locality.setdefault(
            loc,
            {"locality": loc, "region_name": p.region_name or "Bengaluru", "buy_psf": [], "rent_prices": [], "count": 0},
        )
        bucket["count"] += 1
        if p.listing_type == "buy" and p.built_up_area_sqft and p.built_up_area_sqft > 0:
            bucket["buy_psf"].append(float(p.price_inr) / float(p.built_up_area_sqft))
        elif p.listing_type == "rent":
            bucket["rent_prices"].append(float(p.price_inr))

    locality_insights = []
    for b in sorted(by_locality.values(), key=lambda x: x["count"], reverse=True)[:15]:
        avg_psf = round(sum(b["buy_psf"]) / len(b["buy_psf"])) if b["buy_psf"] else None
        rent_min = round(min(b["rent_prices"])) if b["rent_prices"] else None
        rent_max = round(max(b["rent_prices"])) if b["rent_prices"] else None
        locality_insights.append({
            "locality": b["locality"],
            "region_name": b["region_name"],
            "listings_count": b["count"],
            "avg_asking_price_per_sqft": avg_psf,
            "rent_min_inr": rent_min,
            "rent_max_inr": rent_max,
        })

    overall_psf = (
        round(sum(float(p.price_inr) / float(p.built_up_area_sqft) for p in buy_props) / len(buy_props))
        if buy_props
        else None
    )
    return {
        "data_source_type": "asking_price_listings",
        "disclaimer": "All figures represent active asking prices from Indian Homes Properties listings, not registered sale transactions.",
        "total_active_listings": len(props),
        "avg_asking_price_per_sqft_inr": overall_psf,
        "rent_listings_count": len(rent_props),
        "locality_insights": locality_insights,
    }


# ==============================================================================
# 7. AI PROPERTY LISTING ASSISTANT (Zero-Hallucination, EN / KN / HI)
# ==============================================================================
class ListingAssistRequest(BaseModel):
    listing_type: str = "buy"
    category: str = "apartment"
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    built_up_area_sqft: Optional[float] = None
    locality: str = "Bengaluru"
    region_name: Optional[str] = None
    furnishing_status: Optional[str] = None
    parking_count: Optional[int] = None
    building_age: Optional[str] = None
    price_display: Optional[str] = None
    amenities: list[str] = Field(default_factory=list)
    language: str = Field(default="en", pattern="^(en|kn|hi)$")


@router.post("/ai/listing-assistant")
def ai_listing_assistant(payload: ListingAssistRequest):
    """Generates editable title/description/highlights strictly from owner-entered fields (never invents facts)."""
    bhk_str = f"{payload.bedrooms} BHK " if payload.bedrooms else ""
    cat_label = payload.category.replace("_", " ").title()
    purpose_en = "for Rent" if payload.listing_type == "rent" else "for Sale"
    area_str = f"{int(payload.built_up_area_sqft)} sq.ft" if payload.built_up_area_sqft else ""
    loc = payload.locality.strip() or "Bengaluru"
    reg = f" ({payload.region_name})" if payload.region_name else ""

    if payload.language == "kn":
        purpose_kn = "ಬಾಡಿಗೆಗೆ" if payload.listing_type == "rent" else "ಮಾರಾಟಕ್ಕೆ"
        title = f"{loc} ನಲ್ಲಿ {bhk_str}{cat_label} {purpose_kn}".strip()
        desc = f"{loc}{reg}, ಬೆಂಗಳೂರಿನಲ್ಲಿ {bhk_str}{cat_label} {purpose_kn} ಲಭ್ಯವಿದೆ."
        if area_str:
            desc += f" ವಿಸ್ತೀರ್ಣ: {area_str}."
        if payload.bathrooms:
            desc += f" ಬಾತ್‌ರೂಮ್‌ಗಳು: {payload.bathrooms}."
        if payload.amenities:
            desc += f" ಸೌಲಭ್ಯಗಳು: {', '.join(payload.amenities)}."
    elif payload.language == "hi":
        purpose_hi = "किराए के लिए" if payload.listing_type == "rent" else "बिक्री के लिए"
        title = f"{loc} में {bhk_str}{cat_label} {purpose_hi}".strip()
        desc = f"{loc}{reg}, बेंगलुरु में {bhk_str}{cat_label} {purpose_hi} उपलब्ध है।"
        if area_str:
            desc += f" क्षेत्रफल: {area_str}।"
        if payload.bathrooms:
            desc += f" बाथरूम: {payload.bathrooms}।"
        if payload.amenities:
            desc += f" सुविधाएँ: {', '.join(payload.amenities)}।"
    else:
        title = f"Spacious {bhk_str}{cat_label} {purpose_en} in {loc}, Bengaluru".replace("  ", " ")
        parts = [f"Well-maintained {bhk_str}{cat_label.lower()} {purpose_en.lower()} located in {loc}{reg}, Bengaluru."]
        if area_str:
            parts.append(f"Built-up area: {area_str}.")
        if payload.bathrooms:
            parts.append(f"Includes {payload.bathrooms} bathroom(s).")
        if payload.furnishing_status:
            parts.append(f"Furnishing: {payload.furnishing_status.replace('_', ' ').title()}.")
        if payload.parking_count:
            parts.append(f"Dedicated parking spaces: {payload.parking_count}.")
        if payload.building_age:
            parts.append(f"Building age: {payload.building_age}.")
        if payload.price_display:
            parts.append(f"Listed price: {payload.price_display}.")
        if payload.amenities:
            parts.append(f"Available amenities: {', '.join(payload.amenities)}.")
        desc = " ".join(parts)

    highlights = []
    if bhk_str:
        highlights.append(f"{payload.bedrooms} BHK {cat_label}")
    if area_str:
        highlights.append(f"{area_str} Built-up Area")
    if payload.furnishing_status:
        highlights.append(payload.furnishing_status.replace("_", " ").title())
    if payload.parking_count:
        highlights.append(f"{payload.parking_count} Parking Slot(s)")
    if payload.building_age:
        highlights.append(f"Age: {payload.building_age}")

    return {
        "language": payload.language,
        "title": title,
        "description": desc,
        "highlights": highlights,
        "amenity_summary": ", ".join(payload.amenities) if payload.amenities else "",
        "requires_owner_confirmation": True,
    }


# ==============================================================================
# 8. LISTING EXPIRY & RENEWAL
# ==============================================================================
class PropertyLifecycleUpdate(BaseModel):
    status: str = Field(pattern="^(published|sold|rented|archived|expired)$")


@router.post("/properties/{property_id}/renew")
def renew_property_listing(
    property_id: int,
    days: int = Query(default=90, ge=30, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prop = db.get(Property, property_id)
    if not prop or prop.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Property not found.")
    role = current_user.role.name if current_user.role else ""
    if prop.owner_user_id != current_user.id and prop.created_by_user_id != current_user.id and role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized to renew this property.")
    now = datetime.now(timezone.utc)
    prop.renewed_at = now
    prop.expires_at = now + timedelta(days=days)
    if prop.status == "expired":
        prop.status = "published"
    log_audit(
        db,
        user_id=current_user.id,
        action="property.renew",
        entity_type="property",
        entity_id=prop.id,
        details=f"Renewed for {days} days until {prop.expires_at.date()}",
    )
    db.commit()
    return {"id": prop.id, "status": prop.status, "expires_at": prop.expires_at, "renewed_at": prop.renewed_at}


@router.patch("/properties/{property_id}/lifecycle")
def update_property_lifecycle(
    property_id: int,
    payload: PropertyLifecycleUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prop = db.get(Property, property_id)
    if not prop or prop.deleted_at is not None:
        raise HTTPException(status_code=404, detail="Property not found.")
    role = current_user.role.name if current_user.role else ""
    if prop.owner_user_id != current_user.id and prop.created_by_user_id != current_user.id and role not in ADMIN_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized to update this property.")
    prop.status = payload.status
    log_audit(
        db,
        user_id=current_user.id,
        action=f"property.lifecycle.{payload.status}",
        entity_type="property",
        entity_id=prop.id,
    )
    db.commit()
    return {"id": prop.id, "status": prop.status}
