"""
INDIAN HOMES PROPERTIES — Short-Term Stay & Hourly/Daily Booking API
Supports:
- Strict Bengaluru-only Short-Term Stay search & discovery
- Hourly & Daily server-side authoritative pricing calculator
- Real-time room availability & overlap conflict protection
- Authenticated booking creation, Razorpay HMAC-SHA256 payment verification & webhook verification
- Customer booking history (/my-bookings) & cancellation
- Owner stay & room management (/owner/stays)
- Admin & SuperAdmin moderation & analytics (/admin/short-term-stays)
"""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import math
import re
import uuid
from pathlib import Path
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
    STAFF_ROLES,
    rate_limit,
)
from app.core.security import normalize_phone
from app.db.session import get_db
from app.models.auth_otp import OtpChallenge
from app.models.locations import City, Region, Location
from app.models.promo_popups import StoredMedia
from app.models.short_term_stays import (
    ShortTermStay,
    ShortTermRoom,
    ShortTermBooking,
    ShortTermPaymentEvent,
)
from app.models.users import User, Role
from app.services.audit import log_audit, send_notification

router = APIRouter(tags=["Short-Term Stays"])


# ==============================================================================
# Pydantic Schemas
# ==============================================================================
class PriceCalcRequest(BaseModel):
    room_id: Optional[int] = None
    booking_mode: str = Field(pattern="^(hourly|daily)$")
    check_in_at: datetime
    check_out_at: datetime
    guests_count: int = Field(default=1, ge=1, le=20)
    rooms_allocation: Optional[list[int]] = None  # e.g. [2, 3] -> Room 1 (2 guests), Room 2 (3 guests), max 3 per room


class BookingRequestCreate(BaseModel):
    stay_id: int
    room_id: Optional[int] = None
    booking_mode: str = Field(pattern="^(hourly|daily)$")
    check_in_at: datetime
    check_out_at: datetime
    guests_count: int = Field(default=1, ge=1, le=20)
    rooms_allocation: Optional[list[int]] = None
    payment_method: str = Field(default="pay_at_property", pattern="^(online|pay_at_property)$")
    guest_name: str = Field(min_length=2, max_length=150)
    guest_phone: str = Field(min_length=8, max_length=30)
    guest_email: Optional[str] = Field(default=None, max_length=255)
    special_requests: Optional[str] = Field(default=None, max_length=1000)
    promo_campaign_id: Optional[int] = None
    visitor_id: Optional[str] = Field(default=None, max_length=80)
    otp_challenge_id: Optional[int] = None


class BookingCreateRequest(BaseModel):
    stay_id: int
    room_id: Optional[int] = None
    booking_mode: str = Field(pattern="^(hourly|daily)$")
    check_in_at: datetime
    check_out_at: datetime
    guests_count: int = Field(default=1, ge=1, le=20)
    guest_name: str = Field(min_length=2, max_length=150)
    guest_phone: str = Field(min_length=8, max_length=30)
    guest_email: Optional[str] = Field(default=None, max_length=255)
    special_requests: Optional[str] = Field(default=None, max_length=1000)


class PaymentVerifyRequest(BaseModel):
    razorpay_order_id: str = Field(min_length=4, max_length=120)
    razorpay_payment_id: str = Field(min_length=4, max_length=120)
    razorpay_signature: Optional[str] = Field(default=None, max_length=200)


class BookingCancelRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)


class StayRoomInput(BaseModel):
    room_name: str = Field(min_length=2, max_length=150)
    room_type: str = Field(default="deluxe", max_length=60)
    max_guests: int = Field(default=2, ge=1, le=20)
    hourly_rate_inr: float = Field(gt=0)
    daily_rate_inr: float = Field(gt=0)
    total_units: int = Field(default=1, ge=1, le=50)


class OwnerStayCreateRequest(BaseModel):
    title: str = Field(min_length=5, max_length=255)
    description: str = Field(min_length=20, max_length=4000)
    stay_type: str = Field(
        default="serviced_apartment",
        pattern="^(serviced_apartment|studio|boutique_room|villa_stay|guest_suite|homestay)$",
    )
    state_name: str = Field(default="Karnataka")
    city_name: str = Field(default="Bengaluru")
    region_id: Optional[int] = None
    location_id: Optional[int] = None
    locality: str = Field(default="", max_length=150)
    address: str = Field(min_length=5, max_length=500)
    pincode: str = Field(default="", max_length=12)
    hourly_rate_inr: float = Field(gt=0)
    daily_rate_inr: float = Field(gt=0)
    min_hours: int = Field(default=2, ge=2, le=24)
    cleaning_fee_inr: float = Field(default=300, ge=0)
    max_guests: int = Field(default=2, ge=1, le=20)
    bedrooms: int = Field(default=1, ge=0, le=15)
    bathrooms: int = Field(default=1, ge=1, le=15)
    check_in_time: str = Field(default="12:00 PM", max_length=20)
    check_out_time: str = Field(default="11:00 AM", max_length=20)
    amenities: list[str] = Field(default_factory=list)
    house_rules: Optional[str] = None
    images: list[str] = Field(default_factory=list)
    rooms: list[StayRoomInput] = Field(default_factory=list)


class OwnerStayUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=5, max_length=255)
    description: Optional[str] = Field(default=None, min_length=10, max_length=4000)
    hourly_rate_inr: Optional[float] = Field(default=None, gt=0)
    daily_rate_inr: Optional[float] = Field(default=None, gt=0)
    cleaning_fee_inr: Optional[float] = Field(default=None, ge=0)
    max_guests: Optional[int] = Field(default=None, ge=1, le=20)
    status: Optional[str] = Field(default=None, pattern="^(published|archived)$")


class AdminStayModerateRequest(BaseModel):
    action: str = Field(pattern="^(approve|verify|suspend|reject|toggle_featured)$")
    reason: Optional[str] = None


class AdminBookingStatusUpdate(BaseModel):
    action: str = Field(pattern="^(confirm|reject|cancel|complete)$")
    admin_notes: Optional[str] = Field(default=None, max_length=1000)


class AdminRoomUpdate(BaseModel):
    room_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    room_type: Optional[str] = Field(default=None, max_length=60)
    max_guests: Optional[int] = Field(default=None, ge=1, le=20)
    hourly_rate_inr: Optional[float] = Field(default=None, gt=0)
    daily_rate_inr: Optional[float] = Field(default=None, gt=0)
    total_units: Optional[int] = Field(default=None, ge=1, le=50)
    is_active: Optional[bool] = None
    supported_durations: Optional[list[str]] = None
    bathroom_info: Optional[str] = Field(default=None, max_length=255)
    images: Optional[list[str]] = None


# ==============================================================================
# Helpers
# ==============================================================================
def _slugify(text: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return f"{base}-{uuid.uuid4().hex[:6]}"


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_json_list(raw: Optional[str]) -> list:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except Exception:
        return []


def _serialize_room(room: ShortTermRoom) -> dict:
    return {
        "id": room.id,
        "stay_id": room.stay_id,
        "room_name": room.room_name,
        "room_type": room.room_type,
        "max_guests": room.max_guests,
        "hourly_rate_inr": float(room.hourly_rate_inr),
        "daily_rate_inr": float(room.daily_rate_inr),
        "total_units": room.total_units,
        "is_active": room.is_active,
        "supported_durations": _parse_json_list(room.supported_durations_json),
        "images": _parse_json_list(room.images_json),
        "bathroom_info": room.bathroom_info,
    }


def _serialize_stay(stay: ShortTermStay, include_details: bool = False) -> dict:
    images = _parse_json_list(stay.images_json)
    primary = stay.primary_image or (images[0] if images else "/placeholder-property.svg")
    data = {
        "id": stay.id,
        "stay_code": stay.stay_code,
        "slug": stay.slug,
        "title": stay.title,
        "stay_type": stay.stay_type,
        "state_name": stay.state_name,
        "city_name": stay.city_name,
        "region_id": stay.region_id,
        "region_name": stay.region_name,
        "location_id": stay.location_id,
        "locality": stay.locality,
        "pincode": stay.pincode,
        "latitude": stay.latitude,
        "longitude": stay.longitude,
        "hourly_rate_inr": float(stay.hourly_rate_inr),
        "daily_rate_inr": float(stay.daily_rate_inr),
        "min_hours": max(2, int(stay.min_hours or 2)),
        "cleaning_fee_inr": float(stay.cleaning_fee_inr),
        "security_deposit_inr": float(stay.security_deposit_inr or 0),
        "tax_rate_pct": stay.tax_rate_pct,
        "supported_durations": _parse_json_list(stay.supported_durations_json) or ["2 Hours", "3 Hours", "6 Hours", "8 Hours", "12 Hours", "Full Day", "Overnight"],
        "cancellation_policy": stay.cancellation_policy or "Free cancellation up to 6 hours before check-in.",
        "bathroom_info": stay.bathroom_info or f"{stay.bathrooms} Attached Modern Bathroom(s)",
        "max_guests": stay.max_guests,
        "bedrooms": stay.bedrooms,
        "bathrooms": stay.bathrooms,
        "check_in_time": stay.check_in_time,
        "check_out_time": stay.check_out_time,
        "status": stay.status,
        "is_featured": stay.is_featured,
        "is_verified": stay.is_verified and not stay.is_demo,
        "is_instant_book": stay.is_instant_book,
        "is_demo": stay.is_demo,
        "rating": stay.rating,
        "review_count": stay.review_count,
        "primary_image": primary,
        "images": images,
        "amenities": _parse_json_list(stay.amenities_json),
        "rooms": [_serialize_room(r) for r in stay.rooms if r.is_active],
        "created_at": stay.created_at,
    }
    if include_details:
        data.update(
            {
                "description": stay.description,
                "address": stay.address,
                "house_rules": stay.house_rules,
                "host_name": stay.owner_user.full_name if stay.owner_user else "Indian Homes Hospitality",
            }
        )
    return data


def _serialize_booking(b: ShortTermBooking, include_guest_contact: bool = False) -> dict:
    data = {
        "id": b.id,
        "booking_code": b.booking_code,
        "stay_id": b.stay_id,
        "stay_title": b.stay.title if b.stay else "",
        "stay_slug": b.stay.slug if b.stay else "",
        "stay_locality": b.stay.locality if b.stay else "",
        "stay_image": b.stay.primary_image if b.stay else "/placeholder-property.svg",
        "room_id": b.room_id,
        "room_name": b.room.room_name if b.room else "",
        "booking_mode": b.booking_mode,
        "check_in_at": b.check_in_at,
        "check_out_at": b.check_out_at,
        "duration_hours": b.duration_hours,
        "duration_days": b.duration_days,
        "guests_count": b.guests_count,
        "base_amount_inr": float(b.base_amount_inr),
        "cleaning_fee_inr": float(b.cleaning_fee_inr),
        "tax_amount_inr": float(b.tax_amount_inr),
        "total_amount_inr": float(b.total_amount_inr),
        "status": b.status,
        "booking_flow": b.booking_flow,
        "promo_campaign_id": b.promo_campaign_id,
        "admin_notes": b.admin_notes,
        "payment_status": b.payment_status,
        "payment_provider": b.payment_provider,
        "razorpay_order_id": b.razorpay_order_id,
        "razorpay_payment_id": b.razorpay_payment_id,
        "cancellation_reason": b.cancellation_reason,
        "confirmed_at": b.confirmed_at,
        "cancelled_at": b.cancelled_at,
        "created_at": b.created_at,
    }
    if include_guest_contact:
        data["guest_name"] = b.guest_name
        data["guest_phone"] = b.guest_phone
        data["guest_email"] = b.guest_email
        data["special_requests"] = b.special_requests

    # STRICT BACKEND RULE: Owner/Agent contact visible ONLY AFTER booking confirmation
    is_confirmed = b.status in ("confirmed", "checked_in", "completed")
    if is_confirmed and b.stay:
        owner = b.stay.owner_user
        data["host_contact_unlocked"] = True
        data["host_name"] = owner.full_name if owner else "Indian Homes Hospitality Desk"
        data["host_phone"] = owner.phone if owner and owner.phone else "+91 80 4123 4567"
        data["property_address"] = b.stay.address
        data["check_in_instructions"] = f"Check-in: {b.stay.check_in_time}. Present booking reference {b.booking_code} and valid Govt ID."
    else:
        data["host_contact_unlocked"] = False
        data["host_name"] = None
        data["host_phone"] = None
        data["property_address"] = None
        data["check_in_instructions"] = "Owner/Agent contact & exact check-in instructions unlock automatically after booking confirmation."
    return data


def _count_overlapping_bookings(
    db: Session,
    *,
    room_id: int,
    check_in: datetime,
    check_out: datetime,
    exclude_booking_id: Optional[int] = None,
) -> int:
    """Count active bookings overlapping [check_in, check_out). Pending holds expire after 15 mins."""
    hold_cutoff = datetime.now(timezone.utc) - timedelta(minutes=15)
    active_cond = or_(
        ShortTermBooking.status.in_(["confirmed", "checked_in"]),
        and_(
            ShortTermBooking.status == "pending_payment",
            ShortTermBooking.created_at >= hold_cutoff,
        ),
    )
    stmt = select(func.count(ShortTermBooking.id)).where(
        ShortTermBooking.room_id == room_id,
        active_cond,
        ShortTermBooking.check_in_at < check_out,
        ShortTermBooking.check_out_at > check_in,
    )
    if exclude_booking_id:
        stmt = stmt.where(ShortTermBooking.id != exclude_booking_id)
    return db.scalar(stmt) or 0


GUEST_TIER_RATES_INR = {1: 299.0, 2: 499.0, 3: 699.0}


def _compute_tiered_rooms_breakdown(rooms_allocation: list[int], multiplier: int) -> tuple[list[dict], float, int]:
    """Calculate independent per-room tiered pricing (1=₹299, 2=₹499, 3=₹699; max 3 guests/room)."""
    if not rooms_allocation or len(rooms_allocation) > 10:
        raise HTTPException(status_code=400, detail="Please select between 1 and 10 rooms.")
    breakdown: list[dict] = []
    total_base = 0.0
    total_guests = 0
    for idx, g_count in enumerate(rooms_allocation, start=1):
        if g_count < 1 or g_count > 3:
            raise HTTPException(status_code=400, detail=f"Room {idx} must have between 1 and 3 guests.")
        unit_rate = GUEST_TIER_RATES_INR[g_count]
        room_total = round(unit_rate * multiplier, 2)
        breakdown.append({
            "room_number": idx,
            "guests": g_count,
            "rate_per_unit_inr": unit_rate,
            "multiplier": multiplier,
            "room_subtotal_inr": room_total,
        })
        total_base += room_total
        total_guests += g_count
    return breakdown, round(total_base, 2), total_guests


def _compute_pricing(
    stay: ShortTermStay,
    room: ShortTermRoom,
    booking_mode: str,
    check_in: datetime,
    check_out: datetime,
    rooms_allocation: Optional[list[int]] = None,
) -> dict:
    ci = _to_utc(check_in)
    co = _to_utc(check_out)
    if co <= ci:
        raise HTTPException(status_code=400, detail="Check-out time must be after check-in time.")

    delta_seconds = (co - ci).total_seconds()
    duration_hours = 0
    duration_days = 0

    if booking_mode == "hourly":
        hours = math.ceil(delta_seconds / 3600.0)
        effective_min_hours = max(2, int(stay.min_hours or 2))
        if delta_seconds < effective_min_hours * 3600 or hours < effective_min_hours:
            raise HTTPException(
                status_code=400,
                detail=f"Minimum hourly booking duration is {effective_min_hours} hours. Please select at least {effective_min_hours} hours.",
            )
        if hours > 24:
            raise HTTPException(
                status_code=400,
                detail="Hourly bookings cannot exceed 24 hours. Please switch to Daily booking mode.",
            )
        duration_hours = int(hours)
        if rooms_allocation:
            room_breakdown, base_amount, total_guests = _compute_tiered_rooms_breakdown(rooms_allocation, duration_hours)
        else:
            room_breakdown = []
            total_guests = 1
            base_amount = round(float(room.hourly_rate_inr) * duration_hours, 2)
    else:
        days = max(1, math.ceil(delta_seconds / 86400.0))
        if days > 30:
            raise HTTPException(status_code=400, detail="Short-term daily stays cannot exceed 30 days.")
        duration_days = int(days)
        if rooms_allocation:
            room_breakdown, base_amount, total_guests = _compute_tiered_rooms_breakdown(rooms_allocation, duration_days)
        else:
            room_breakdown = []
            total_guests = 1
            base_amount = round(float(room.daily_rate_inr) * duration_days, 2)

    cleaning_fee = round(float(stay.cleaning_fee_inr or 0), 2)
    taxable = base_amount + cleaning_fee
    tax_amount = round(taxable * (float(stay.tax_rate_pct or 12.0) / 100.0), 2)
    total_amount = round(taxable + tax_amount, 2)

    return {
        "booking_mode": booking_mode,
        "duration_hours": duration_hours,
        "duration_days": duration_days,
        "rooms_count": len(rooms_allocation) if rooms_allocation else 1,
        "total_guests": total_guests if rooms_allocation else None,
        "room_breakdown": room_breakdown,
        "unit_rate_inr": float(room.hourly_rate_inr if booking_mode == "hourly" else room.daily_rate_inr),
        "base_amount_inr": base_amount,
        "cleaning_fee_inr": cleaning_fee,
        "tax_rate_pct": stay.tax_rate_pct,
        "tax_amount_inr": tax_amount,
        "total_amount_inr": total_amount,
    }


# ==============================================================================
# PUBLIC DISCOVERY, AVAILABILITY & PRICING
# ==============================================================================
@router.get("/short-term-stays")
def list_short_term_stays(
    q: Optional[str] = None,
    region_id: Optional[int] = None,
    region_slug: Optional[str] = None,
    location_id: Optional[int] = None,
    locality: Optional[str] = None,
    stay_type: Optional[str] = None,
    booking_mode: Optional[str] = None,
    duration_package: Optional[str] = None,
    check_in_at: Optional[datetime] = None,
    check_out_at: Optional[datetime] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    guests: Optional[int] = None,
    featured: Optional[bool] = None,
    only_available: bool = False,
    sort_by: str = Query(default="featured", pattern="^(featured|price_asc|price_desc|rating|newest)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    stmt = select(ShortTermStay).where(
        ShortTermStay.deleted_at.is_(None),
        ShortTermStay.city_name == "Bengaluru",
        ShortTermStay.status == "published",
    )
    if settings.is_production:
        stmt = stmt.where(ShortTermStay.is_demo.is_(False))
    if q and q.strip():
        term = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                ShortTermStay.title.ilike(term),
                ShortTermStay.locality.ilike(term),
                ShortTermStay.region_name.ilike(term),
                ShortTermStay.description.ilike(term),
                ShortTermStay.stay_code.ilike(term),
            )
        )
    if region_id is not None:
        stmt = stmt.where(ShortTermStay.region_id == region_id)
    elif region_slug:
        reg = db.scalar(select(Region).where(Region.slug == region_slug.lower()))
        if reg:
            stmt = stmt.where(ShortTermStay.region_id == reg.id)
    if location_id is not None:
        stmt = stmt.where(ShortTermStay.location_id == location_id)
    if locality and locality.strip():
        stmt = stmt.where(ShortTermStay.locality.ilike(f"%{locality.strip()}%"))
    if stay_type:
        stmt = stmt.where(ShortTermStay.stay_type == stay_type)
    if guests is not None:
        stmt = stmt.where(ShortTermStay.max_guests >= guests)
    if featured is True:
        stmt = stmt.where(ShortTermStay.is_featured.is_(True))

    rate_col = ShortTermStay.hourly_rate_inr if booking_mode == "hourly" else ShortTermStay.daily_rate_inr
    if min_price is not None:
        stmt = stmt.where(rate_col >= min_price)
    if max_price is not None:
        stmt = stmt.where(rate_col <= max_price)

    if sort_by == "price_asc":
        stmt = stmt.order_by(rate_col.asc())
    elif sort_by == "price_desc":
        stmt = stmt.order_by(rate_col.desc())
    elif sort_by == "rating":
        stmt = stmt.order_by(ShortTermStay.rating.desc())
    elif sort_by == "newest":
        stmt = stmt.order_by(ShortTermStay.created_at.desc())
    else:
        stmt = stmt.order_by(ShortTermStay.is_featured.desc(), ShortTermStay.rating.desc())

    all_matching = db.scalars(stmt).all()

    # Optional duration package & real-time window availability filter
    ci = _to_utc(check_in_at) if check_in_at else None
    co = _to_utc(check_out_at) if check_out_at else None
    filtered_items = []
    available_durations_set: set[str] = set()

    for stay in all_matching:
        s_dict = _serialize_stay(stay)
        for dur in s_dict["supported_durations"]:
            available_durations_set.add(dur)
        if duration_package and duration_package not in s_dict["supported_durations"]:
            continue
        if ci and co and co > ci:
            avail_units_total = 0
            for r in stay.rooms:
                if not r.is_active:
                    continue
                if guests and r.max_guests < guests:
                    continue
                ov = _count_overlapping_bookings(db, room_id=r.id, check_in=ci, check_out=co)
                avail_units_total += max(0, r.total_units - ov)
            s_dict["available_for_slot"] = avail_units_total > 0
            s_dict["available_units_for_slot"] = avail_units_total
            if only_available and avail_units_total <= 0:
                continue
        else:
            s_dict["available_for_slot"] = any(r.is_active and r.total_units > 0 for r in stay.rooms)
            s_dict["available_units_for_slot"] = sum(r.total_units for r in stay.rooms if r.is_active)
        filtered_items.append(s_dict)

    total = len(filtered_items)
    start_idx = (page - 1) * page_size
    paged_items = filtered_items[start_idx : start_idx + page_size]

    return {
        "items": paged_items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
        "available_durations": sorted(available_durations_set),
    }


# ==============================================================================
# CUSTOMER BOOKINGS (placed before /{id_or_slug} so routes never shadow)
# ==============================================================================
@router.post(
    "/short-term-stays/booking-requests",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit(10, 60))],
)
def create_short_term_booking_request(
    payload: BookingRequestCreate,
    request: Request,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """
    Approved Short-Term Stay Booking Request workflow (Manual Confirmation, no mandatory Razorpay):
    - Logged-in verified users reuse their verified account.
    - Guest users must verify their mobile via real SMS OTP (OtpChallenge verified_at != None).
    - Status becomes 'awaiting_confirmation'; does NOT permanently block room until admin confirms.
    - Still rejects slots that are already fully confirmed.
    """
    actor_user = current_user
    if not actor_user:
        norm_phone = normalize_phone(payload.guest_phone, "+91")
        if not norm_phone:
            raise HTTPException(status_code=400, detail="Valid 10-digit Indian mobile number is required.")
        if not payload.otp_challenge_id:
            raise HTTPException(
                status_code=401,
                detail="Please sign in or verify your mobile number via OTP to submit a booking request.",
            )
        challenge = db.get(OtpChallenge, payload.otp_challenge_id)
        if (
            not challenge
            or challenge.status != "verified"
            or not challenge.verified_at
            or challenge.normalized_mobile != norm_phone
        ):
            raise HTTPException(status_code=401, detail="Valid verified mobile OTP is required.")

        # Attach or create guest customer account for verified mobile
        actor_user = db.scalar(
            select(User).where((User.normalized_mobile == norm_phone) | (User.phone == norm_phone))
        )
        if not actor_user:
            buyer_role = db.scalar(select(Role).where(Role.name == "buyer"))
            actor_user = User(
                full_name=payload.guest_name.strip(),
                phone=norm_phone,
                normalized_mobile=norm_phone,
                role_id=buyer_role.id if buyer_role else 1,
                is_active=True,
                is_verified=True,
                mobile_verified=True,
                account_status="active",
            )
            db.add(actor_user)
            db.flush()

    stay = db.scalar(
        select(ShortTermStay).where(
            ShortTermStay.id == payload.stay_id,
            ShortTermStay.deleted_at.is_(None),
            ShortTermStay.status == "published",
        )
    )
    if not stay:
        raise HTTPException(status_code=404, detail="Short-term stay not found or unavailable.")

    room = None
    if payload.room_id:
        room = db.scalar(
            select(ShortTermRoom).where(
                ShortTermRoom.id == payload.room_id,
                ShortTermRoom.stay_id == stay.id,
                ShortTermRoom.is_active.is_(True),
            )
        )
    elif stay.rooms:
        room = next((r for r in stay.rooms if r.is_active), None)
    if not room:
        raise HTTPException(status_code=400, detail="No active room found for this stay.")

    if payload.guests_count > room.max_guests:
        raise HTTPException(
            status_code=400,
            detail=f"Selected room '{room.room_name}' allows a maximum of {room.max_guests} guests.",
        )

    ci = _to_utc(payload.check_in_at)
    co = _to_utc(payload.check_out_at)
    pricing = _compute_pricing(stay, room, payload.booking_mode, ci, co, rooms_allocation=payload.rooms_allocation)
    effective_guests = pricing["total_guests"] if payload.rooms_allocation else payload.guests_count
    rooms_needed = len(payload.rooms_allocation) if payload.rooms_allocation else 1

    # Check if room is already fully booked by CONFIRMED bookings
    confirmed_overlap = _count_overlapping_bookings(db, room_id=room.id, check_in=ci, check_out=co)
    if confirmed_overlap + rooms_needed > room.total_units:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Selected room is already confirmed for this time slot or lacks sufficient units. Please choose another slot or room.",
        )

    booking = ShortTermBooking(
        booking_code=f"IH-REQ-{uuid.uuid4().hex[:6].upper()}",
        stay_id=stay.id,
        room_id=room.id,
        customer_user_id=actor_user.id,
        booking_mode=payload.booking_mode,
        check_in_at=ci,
        check_out_at=co,
        duration_hours=pricing["duration_hours"],
        duration_days=pricing["duration_days"],
        guests_count=effective_guests,
        base_amount_inr=pricing["base_amount_inr"],
        cleaning_fee_inr=pricing["cleaning_fee_inr"],
        tax_amount_inr=pricing["tax_amount_inr"],
        total_amount_inr=pricing["total_amount_inr"],
        guest_name=payload.guest_name.strip(),
        guest_phone=payload.guest_phone.strip(),
        guest_email=payload.guest_email.strip() if payload.guest_email else None,
        special_requests=payload.special_requests,
        status="awaiting_confirmation",
        booking_flow="request",
        promo_campaign_id=payload.promo_campaign_id,
        visitor_id=payload.visitor_id,
        payment_status="unpaid",  # Never auto-mark pay_at_property as paid
        payment_provider="razorpay" if payload.payment_method == "online" else "pay_at_property",
    )
    db.add(booking)
    db.flush()

    send_notification(
        db,
        user_id=actor_user.id,
        event_type="short_term_stay",
        title="Short-Term Stay Request Submitted",
        message=f"Your booking request {booking.booking_code} for {stay.title} ({room.room_name}) is Awaiting Confirmation.",
        action_url="/my-bookings",
    )
    log_audit(
        db,
        user_id=actor_user.id,
        action="short_term_booking.request_submit",
        entity_type="short_term_booking",
        entity_id=booking.id,
        details=f"Request {booking.booking_code} submitted for {stay.stay_code} (promo_campaign={payload.promo_campaign_id})",
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(booking)

    return {
        "booking": _serialize_booking(booking, include_guest_contact=True),
        "status_label": "Awaiting Confirmation",
        "message": "Booking request submitted. Our hospitality team will verify availability and confirm shortly.",
    }


@router.get("/short-term-stays/my-bookings")
def my_short_term_bookings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = db.scalars(
        select(ShortTermBooking)
        .where(ShortTermBooking.customer_user_id == current_user.id)
        .order_by(ShortTermBooking.created_at.desc())
    ).all()
    return [_serialize_booking(b, include_guest_contact=True) for b in rows]


@router.post("/short-term-stays/bookings", status_code=status.HTTP_201_CREATED, dependencies=[Depends(rate_limit(20, 60))])
def create_short_term_booking(
    payload: BookingCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stay = db.scalar(
        select(ShortTermStay).where(
            ShortTermStay.id == payload.stay_id,
            ShortTermStay.deleted_at.is_(None),
            ShortTermStay.status == "published",
        )
    )
    if not stay:
        raise HTTPException(status_code=404, detail="Short-term stay not found or unavailable.")

    room = None
    if payload.room_id:
        room = db.scalar(
            select(ShortTermRoom).where(
                ShortTermRoom.id == payload.room_id,
                ShortTermRoom.stay_id == stay.id,
                ShortTermRoom.is_active.is_(True),
            )
        )
    elif stay.rooms:
        room = next((r for r in stay.rooms if r.is_active), None)
    if not room:
        raise HTTPException(status_code=400, detail="No active room found for this stay.")

    if payload.guests_count > room.max_guests:
        raise HTTPException(
            status_code=400,
            detail=f"Selected room '{room.room_name}' allows a maximum of {room.max_guests} guests.",
        )

    ci = _to_utc(payload.check_in_at)
    co = _to_utc(payload.check_out_at)
    pricing = _compute_pricing(stay, room, payload.booking_mode, ci, co)

    # STRICT CONCURRENCY & OVERLAP CONFLICT PROTECTION
    overlapping = _count_overlapping_bookings(db, room_id=room.id, check_in=ci, check_out=co)
    if overlapping >= room.total_units:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Selected room is already booked for this time slot. Please choose another slot or room.",
        )

    provider = settings.PAYMENT_PROVIDER or "razorpay_test"
    order_id = f"order_{uuid.uuid4().hex[:14]}"

    booking = ShortTermBooking(
        booking_code=f"IH-BK-{uuid.uuid4().hex[:6].upper()}",
        stay_id=stay.id,
        room_id=room.id,
        customer_user_id=current_user.id,
        booking_mode=payload.booking_mode,
        check_in_at=ci,
        check_out_at=co,
        duration_hours=pricing["duration_hours"],
        duration_days=pricing["duration_days"],
        guests_count=payload.guests_count,
        base_amount_inr=pricing["base_amount_inr"],
        cleaning_fee_inr=pricing["cleaning_fee_inr"],
        tax_amount_inr=pricing["tax_amount_inr"],
        total_amount_inr=pricing["total_amount_inr"],
        guest_name=payload.guest_name.strip(),
        guest_phone=payload.guest_phone.strip(),
        guest_email=payload.guest_email.strip() if payload.guest_email else None,
        special_requests=payload.special_requests,
        status="pending_payment",
        payment_status="unpaid",
        payment_provider=provider,
        razorpay_order_id=order_id,
    )
    db.add(booking)
    db.flush()

    log_audit(
        db,
        user_id=current_user.id,
        action="short_term_booking.create",
        entity_type="short_term_booking",
        entity_id=booking.id,
        details=f"Created {booking.booking_code} ({payload.booking_mode}) for stay {stay.stay_code}, total=₹{pricing['total_amount_inr']}",
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(booking)

    return {
        "booking": _serialize_booking(booking, include_guest_contact=True),
        "payment_order": {
            "provider": provider,
            "sandbox_mode": provider == "razorpay_test" or not bool(settings.RAZORPAY_KEY_SECRET),
            "razorpay_key_id": settings.RAZORPAY_KEY_ID,
            "razorpay_order_id": order_id,
            "amount_paise": int(round(pricing["total_amount_inr"] * 100)),
            "currency": "INR",
        },
    }


@router.post("/short-term-stays/bookings/{booking_id}/verify-payment")
def verify_short_term_booking_payment(
    booking_id: int,
    payload: PaymentVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = db.get(ShortTermBooking, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found.")
    role = current_user.role.name if current_user.role else ""
    if booking.customer_user_id != current_user.id and role not in STAFF_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized to verify this booking.")
    if booking.status == "cancelled":
        raise HTTPException(status_code=400, detail="Cannot confirm payment for a cancelled booking.")
    if booking.razorpay_order_id != payload.razorpay_order_id:
        raise HTTPException(status_code=400, detail="Payment order ID mismatch.")

    # Verify HMAC-SHA256 signature if live Razorpay secret is configured; otherwise require explicit sandbox mode
    is_live_provider = settings.PAYMENT_PROVIDER == "razorpay"
    sig_verified = False
    if settings.RAZORPAY_KEY_SECRET:
        expected = hmac.new(
            settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
            f"{payload.razorpay_order_id}|{payload.razorpay_payment_id}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if not payload.razorpay_signature or not hmac.compare_digest(expected, payload.razorpay_signature):
            raise HTTPException(status_code=400, detail="Invalid Razorpay payment signature.")
        sig_verified = True
    elif is_live_provider:
        raise HTTPException(
            status_code=503,
            detail="Live payment gateway secret (RAZORPAY_KEY_SECRET) is not configured.",
        )
    else:
        # Sandbox / test mode verification
        if not payload.razorpay_payment_id.startswith("pay_"):
            raise HTTPException(status_code=400, detail="Invalid sandbox payment ID format (must start with pay_).")
        sig_verified = True

    # Re-check overlap conflict before confirming
    overlapping = _count_overlapping_bookings(
        db,
        room_id=booking.room_id,
        check_in=_to_utc(booking.check_in_at),
        check_out=_to_utc(booking.check_out_at),
        exclude_booking_id=booking.id,
    )
    if booking.room and overlapping >= booking.room.total_units:
        raise HTTPException(status_code=409, detail="Room slot is no longer available.")

    booking.status = "confirmed"
    booking.payment_status = "paid"
    booking.razorpay_payment_id = payload.razorpay_payment_id
    booking.razorpay_signature = payload.razorpay_signature
    booking.confirmed_at = datetime.now(timezone.utc)

    db.add(
        ShortTermPaymentEvent(
            booking_id=booking.id,
            provider=booking.payment_provider,
            event_type="payment.verified",
            external_event_id=payload.razorpay_payment_id,
            amount_inr=float(booking.total_amount_inr),
            signature_verified=sig_verified,
            payload_json=json.dumps({"order_id": payload.razorpay_order_id, "payment_id": payload.razorpay_payment_id}),
        )
    )
    send_notification(
        db,
        user_id=booking.customer_user_id,
        event_type="short_term_booking_confirmed",
        title=f"Booking Confirmed: {booking.booking_code}",
        message=f"Your stay at {booking.stay.title if booking.stay else 'Bengaluru Stay'} is confirmed.",
        action_url="/my-bookings",
    )
    log_audit(
        db,
        user_id=current_user.id,
        action="short_term_booking.payment_verified",
        entity_type="short_term_booking",
        entity_id=booking.id,
        details=f"Verified payment {payload.razorpay_payment_id} for {booking.booking_code}",
    )
    db.commit()
    db.refresh(booking)
    return {
        "confirmed": True,
        "message": "Payment verified and booking confirmed!",
        "booking": _serialize_booking(booking, include_guest_contact=True),
    }


@router.post("/short-term-stays/bookings/{booking_id}/cancel")
def cancel_short_term_booking(
    booking_id: int,
    payload: BookingCancelRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = db.get(ShortTermBooking, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found.")
    role = current_user.role.name if current_user.role else ""
    is_stay_owner = bool(booking.stay and booking.stay.owner_user_id == current_user.id)
    if booking.customer_user_id != current_user.id and not is_stay_owner and role not in STAFF_ROLES:
        raise HTTPException(status_code=403, detail="Not authorized to cancel this booking.")
    if booking.status in {"cancelled", "completed"}:
        raise HTTPException(status_code=400, detail=f"Booking is already {booking.status}.")

    booking.status = "cancelled"
    booking.cancellation_reason = payload.reason or "Cancelled by user"
    booking.cancelled_at = datetime.now(timezone.utc)
    if booking.payment_status == "paid":
        booking.payment_status = "refunded"

    log_audit(
        db,
        user_id=current_user.id,
        action="short_term_booking.cancel",
        entity_type="short_term_booking",
        entity_id=booking.id,
        details=booking.cancellation_reason,
    )
    db.commit()
    db.refresh(booking)
    return _serialize_booking(booking, include_guest_contact=True)


@router.post("/short-term-stays/webhooks/razorpay")
async def razorpay_short_term_webhook(request: Request, db: Session = Depends(get_db)):
    if not settings.RAZORPAY_WEBHOOK_SECRET:
        raise HTTPException(status_code=503, detail="RAZORPAY_WEBHOOK_SECRET is not configured.")
    raw_body = await request.body()
    signature = request.headers.get("X-Razorpay-Signature") or ""
    expected = hmac.new(
        settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    if not signature or not hmac.compare_digest(expected, signature):
        raise HTTPException(status_code=400, detail="Invalid webhook signature.")

    body = json.loads(raw_body.decode("utf-8"))
    event_type = body.get("event", "unknown")
    pay_entity = ((body.get("payload") or {}).get("payment") or {}).get("entity") or {}
    order_id = pay_entity.get("order_id")
    payment_id = pay_entity.get("id")
    booking = db.scalar(select(ShortTermBooking).where(ShortTermBooking.razorpay_order_id == order_id)) if order_id else None

    if booking and event_type == "payment.captured" and booking.status == "pending_payment":
        booking.status = "confirmed"
        booking.payment_status = "paid"
        booking.razorpay_payment_id = payment_id
        booking.confirmed_at = datetime.now(timezone.utc)

    db.add(
        ShortTermPaymentEvent(
            booking_id=booking.id if booking else None,
            provider="razorpay",
            event_type=event_type,
            external_event_id=payment_id,
            amount_inr=float(pay_entity.get("amount", 0)) / 100.0,
            signature_verified=True,
            payload_json=raw_body.decode("utf-8")[:2000],
        )
    )
    db.commit()
    return {"received": True, "event": event_type}


# ==============================================================================
# OWNER STAY MANAGEMENT (/owner/stays)
# ==============================================================================
@router.get("/short-term-stays/owner/stays")
def owner_list_stays(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    role = current_user.role.name if current_user.role else ""
    stmt = select(ShortTermStay).where(ShortTermStay.deleted_at.is_(None))
    if role not in STAFF_ROLES:
        stmt = stmt.where(ShortTermStay.owner_user_id == current_user.id)
    stays = db.scalars(stmt.order_by(ShortTermStay.created_at.desc())).all()
    stay_ids = [s.id for s in stays]
    bookings = (
        db.scalars(
            select(ShortTermBooking)
            .where(ShortTermBooking.stay_id.in_(stay_ids))
            .order_by(ShortTermBooking.created_at.desc())
            .limit(50)
        ).all()
        if stay_ids
        else []
    )
    return {
        "stays": [_serialize_stay(s, include_details=True) for s in stays],
        "bookings": [_serialize_booking(b, include_guest_contact=True) for b in bookings],
    }


@router.post("/short-term-stays/owner/stays", status_code=status.HTTP_201_CREATED)
def owner_create_stay(
    payload: OwnerStayCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.state_name.strip().lower() != "karnataka" or payload.city_name.strip().lower() != "bengaluru":
        raise HTTPException(
            status_code=400,
            detail="INDIAN HOMES Short-Term Stays are exclusively available in Bengaluru, Karnataka.",
        )

    blr = db.scalar(select(City).where(City.slug == "bengaluru", City.is_active.is_(True)))
    loc: Optional[Location] = None
    if payload.location_id:
        loc = db.scalar(select(Location).where(Location.id == payload.location_id, Location.is_active.is_(True)))
    elif payload.locality.strip():
        loc = db.scalar(
            select(Location).where(func.lower(Location.locality) == payload.locality.strip().lower(), Location.is_active.is_(True))
        )
    if not loc:
        raise HTTPException(status_code=400, detail="Please select a valid verified Bengaluru locality.")

    reg = db.get(Region, payload.region_id or loc.region_id)
    if not reg or (payload.region_id and loc.region_id != payload.region_id):
        raise HTTPException(status_code=400, detail="Invalid Bengaluru zone and locality combination.")

    images = payload.images or [
        "https://images.unsplash.com/photo-1522708323590-d24dbb6b0267?auto=format&fit=crop&w=1200&q=80"
    ]
    stay = ShortTermStay(
        stay_code=f"IH-STS-{uuid.uuid4().hex[:6].upper()}",
        slug=_slugify(f"{payload.title}-{loc.locality}-bengaluru"),
        title=payload.title.strip(),
        description=payload.description.strip(),
        stay_type=payload.stay_type,
        state_name="Karnataka",
        city_name="Bengaluru",
        region_id=reg.id,
        region_name=reg.name,
        location_id=loc.id,
        locality=loc.locality,
        address=payload.address.strip(),
        pincode=payload.pincode.strip() or loc.pincode,
        latitude=loc.latitude,
        longitude=loc.longitude,
        hourly_rate_inr=payload.hourly_rate_inr,
        daily_rate_inr=payload.daily_rate_inr,
        min_hours=payload.min_hours,
        cleaning_fee_inr=payload.cleaning_fee_inr,
        tax_rate_pct=12.0,
        max_guests=payload.max_guests,
        bedrooms=payload.bedrooms,
        bathrooms=payload.bathrooms,
        check_in_time=payload.check_in_time,
        check_out_time=payload.check_out_time,
        amenities_json=json.dumps(payload.amenities),
        house_rules=payload.house_rules,
        images_json=json.dumps(images),
        primary_image=images[0],
        owner_user_id=current_user.id,
        status="published",
        is_instant_book=True,
        is_demo=False,
    )
    db.add(stay)
    db.flush()

    rooms_to_create = payload.rooms or [
        StayRoomInput(
            room_name="Standard Suite",
            room_type="deluxe",
            max_guests=payload.max_guests,
            hourly_rate_inr=payload.hourly_rate_inr,
            daily_rate_inr=payload.daily_rate_inr,
            total_units=1,
        )
    ]
    for r in rooms_to_create:
        db.add(
            ShortTermRoom(
                stay_id=stay.id,
                room_name=r.room_name,
                room_type=r.room_type,
                max_guests=r.max_guests,
                hourly_rate_inr=r.hourly_rate_inr,
                daily_rate_inr=r.daily_rate_inr,
                total_units=r.total_units,
                is_active=True,
            )
        )

    log_audit(
        db,
        user_id=current_user.id,
        action="short_term_stay.create",
        entity_type="short_term_stay",
        entity_id=stay.id,
        details=f"Created Bengaluru Short-Term Stay {stay.stay_code} in {loc.locality}",
    )
    db.commit()
    db.refresh(stay)
    return _serialize_stay(stay, include_details=True)


@router.put("/short-term-stays/owner/stays/{stay_id}")
def owner_update_stay(
    stay_id: int,
    payload: OwnerStayUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    stay = db.scalar(select(ShortTermStay).where(ShortTermStay.id == stay_id, ShortTermStay.deleted_at.is_(None)))
    if not stay:
        raise HTTPException(status_code=404, detail="Stay not found.")
    role = current_user.role.name if current_user.role else ""
    if stay.owner_user_id != current_user.id and role not in STAFF_ROLES:
        raise HTTPException(status_code=403, detail="You do not own this stay.")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(stay, k, v)
    log_audit(db, user_id=current_user.id, action="short_term_stay.update", entity_type="short_term_stay", entity_id=stay.id)
    db.commit()
    db.refresh(stay)
    return _serialize_stay(stay, include_details=True)


# ==============================================================================
# ADMIN & SUPERADMIN MANAGEMENT (/admin/short-term-stays)
# ==============================================================================
@router.get("/admin/short-term-stays")
def admin_short_term_stays_dashboard(
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    stays = db.scalars(
        select(ShortTermStay).where(ShortTermStay.deleted_at.is_(None)).order_by(ShortTermStay.created_at.desc())
    ).all()
    bookings = db.scalars(
        select(ShortTermBooking).order_by(ShortTermBooking.created_at.desc()).limit(100)
    ).all()

    total_revenue = sum(float(b.total_amount_inr) for b in bookings if b.payment_status == "paid")
    stats = {
        "total_stays": len(stays),
        "published_stays": sum(1 for s in stays if s.status == "published"),
        "pending_stays": sum(1 for s in stays if s.status == "pending_approval"),
        "suspended_stays": sum(1 for s in stays if s.status == "suspended"),
        "total_rooms": sum(len(s.rooms) for s in stays),
        "active_rooms": sum(sum(1 for r in s.rooms if r.is_active) for s in stays),
        "total_bookings": len(bookings),
        "awaiting_confirmation": sum(1 for b in bookings if b.status in ("awaiting_confirmation", "request_submitted")),
        "confirmed_bookings": sum(1 for b in bookings if b.status == "confirmed"),
        "rejected_bookings": sum(1 for b in bookings if b.status == "rejected"),
        "cancelled_bookings": sum(1 for b in bookings if b.status == "cancelled"),
        "completed_bookings": sum(1 for b in bookings if b.status == "completed"),
        "hourly_bookings": sum(1 for b in bookings if b.booking_mode == "hourly"),
        "daily_bookings": sum(1 for b in bookings if b.booking_mode == "daily"),
        "total_revenue_inr": round(total_revenue, 2),
    }

    serialized_bookings = []
    for b in bookings:
        item = _serialize_booking(b, include_guest_contact=True)
        if b.status in ("awaiting_confirmation", "request_submitted"):
            pending_ov = db.scalar(
                select(func.count(ShortTermBooking.id)).where(
                    ShortTermBooking.room_id == b.room_id,
                    ShortTermBooking.id != b.id,
                    ShortTermBooking.status.in_(["awaiting_confirmation", "request_submitted"]),
                    ShortTermBooking.check_in_at < b.check_out_at,
                    ShortTermBooking.check_out_at > b.check_in_at,
                )
            ) or 0
            item["overlapping_pending_count"] = int(pending_ov)
        else:
            item["overlapping_pending_count"] = 0
        serialized_bookings.append(item)

    log_audit(
        db,
        user_id=current_user.id,
        action="admin.view_short_term_stays",
        entity_type="short_term_stay",
        details=f"Viewed {len(stays)} stays and {len(bookings)} bookings",
    )
    db.commit()
    return {
        "stats": stats,
        "stays": [_serialize_stay(s, include_details=True) for s in stays],
        "bookings": serialized_bookings,
    }


@router.patch("/admin/short-term-stays/bookings/{booking_id}/status")
def admin_update_booking_status(
    booking_id: int,
    payload: AdminBookingStatusUpdate,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    """Admin confirm / reject / cancel / complete a Short-Term Stay booking request with atomic overlap check."""
    booking = db.get(ShortTermBooking, booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found.")
    room = db.get(ShortTermRoom, booking.room_id)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found.")

    now = datetime.now(timezone.utc)
    if payload.action == "confirm":
        if not room.is_active:
            raise HTTPException(status_code=400, detail="Cannot confirm booking: room is currently disabled.")
        overlapping = _count_overlapping_bookings(
            db,
            room_id=room.id,
            check_in=_to_utc(booking.check_in_at),
            check_out=_to_utc(booking.check_out_at),
            exclude_booking_id=booking.id,
        )
        if overlapping >= room.total_units:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Double-booking prevented: room already has confirmed booking(s) for this time slot.",
            )
        booking.status = "confirmed"
        booking.confirmed_at = now
        notif_title = "Short-Term Stay Confirmed"
        notif_msg = f"Your booking {booking.booking_code} has been CONFIRMED."
    elif payload.action == "reject":
        booking.status = "rejected"
        booking.rejected_at = now
        notif_title = "Short-Term Stay Request Declined"
        notif_msg = f"Your booking request {booking.booking_code} could not be confirmed."
    elif payload.action == "cancel":
        booking.status = "cancelled"
        booking.cancelled_at = now
        booking.cancellation_reason = payload.admin_notes or "Cancelled by Admin"
        notif_title = "Short-Term Stay Cancelled"
        notif_msg = f"Your booking {booking.booking_code} has been cancelled."
    else:
        booking.status = "completed"
        notif_title = "Short-Term Stay Completed"
        notif_msg = f"Thank you for staying with us ({booking.booking_code})."

    if payload.admin_notes is not None:
        booking.admin_notes = payload.admin_notes.strip()

    send_notification(
        db,
        user_id=booking.customer_user_id,
        event_type="short_term_stay",
        title=notif_title,
        message=notif_msg,
        action_url="/my-bookings",
    )
    log_audit(
        db,
        user_id=current_user.id,
        action=f"admin.short_term_booking.{payload.action}",
        entity_type="short_term_booking",
        entity_id=booking.id,
        details=payload.admin_notes,
    )
    db.commit()
    db.refresh(booking)
    return _serialize_booking(booking, include_guest_contact=True)


@router.post("/admin/short-term-stays", status_code=status.HTTP_201_CREATED)
def admin_create_short_term_stay(
    payload: OwnerStayCreateRequest,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    """Admin-only direct creation of a verified, published Short-Term Stay in Bengaluru."""
    if payload.city_name.strip().lower() not in ("bengaluru", "bangalore"):
        raise HTTPException(status_code=400, detail="Short-Term Stays are restricted to Bengaluru only.")
    region_name = None
    if payload.region_id:
        reg = db.get(Region, payload.region_id)
        region_name = reg.name if reg else None
    locality_name = payload.locality.strip()
    pincode_val = payload.pincode.strip()
    if payload.location_id:
        loc = db.get(Location, payload.location_id)
        if loc:
            locality_name = locality_name or loc.locality
            pincode_val = pincode_val or (loc.pincode or "560001")
            if not region_name and loc.region_id:
                reg = db.get(Region, loc.region_id)
                region_name = reg.name if reg else None

    stay = ShortTermStay(
        stay_code=f"IH-STS-{uuid.uuid4().hex[:6].upper()}",
        slug=_slugify(payload.title),
        title=payload.title.strip(),
        description=payload.description.strip(),
        stay_type=payload.stay_type,
        state_name="Karnataka",
        city_name="Bengaluru",
        region_id=payload.region_id,
        region_name=region_name,
        location_id=payload.location_id,
        locality=locality_name or "Bengaluru",
        address=payload.address.strip(),
        pincode=pincode_val or "560001",
        hourly_rate_inr=payload.hourly_rate_inr,
        daily_rate_inr=payload.daily_rate_inr,
        min_hours=payload.min_hours,
        cleaning_fee_inr=payload.cleaning_fee_inr,
        max_guests=payload.max_guests,
        bedrooms=payload.bedrooms,
        bathrooms=payload.bathrooms,
        check_in_time=payload.check_in_time,
        check_out_time=payload.check_out_time,
        amenities_json=json.dumps(payload.amenities),
        house_rules=payload.house_rules,
        images_json=json.dumps(payload.images),
        primary_image=payload.images[0] if payload.images else None,
        owner_user_id=current_user.id,
        status="published",
        is_verified=True,
        is_demo=False,
    )
    db.add(stay)
    db.flush()

    rooms_in = payload.rooms or [
        StayRoomInput(
            room_name=f"{payload.title[:40]} — Standard Room",
            room_type="deluxe",
            max_guests=payload.max_guests,
            hourly_rate_inr=payload.hourly_rate_inr,
            daily_rate_inr=payload.daily_rate_inr,
            total_units=1,
        )
    ]
    for r in rooms_in:
        db.add(
            ShortTermRoom(
                stay_id=stay.id,
                room_name=r.room_name.strip(),
                room_type=r.room_type,
                max_guests=r.max_guests,
                hourly_rate_inr=r.hourly_rate_inr,
                daily_rate_inr=r.daily_rate_inr,
                total_units=r.total_units,
                is_active=True,
            )
        )
    log_audit(
        db,
        user_id=current_user.id,
        action="admin.short_term_stay.create",
        entity_type="short_term_stay",
        entity_id=stay.id,
        details=f"Admin created stay {stay.stay_code}",
    )
    db.commit()
    db.refresh(stay)
    return _serialize_stay(stay, include_details=True)


@router.put("/admin/short-term-stays/rooms/{room_id}")
def admin_update_short_term_room(
    room_id: int,
    payload: AdminRoomUpdate,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    room = db.get(ShortTermRoom, room_id)
    if not room:
        raise HTTPException(status_code=404, detail="Room not found.")
    if payload.room_name is not None:
        room.room_name = payload.room_name.strip()
    if payload.room_type is not None:
        room.room_type = payload.room_type
    if payload.max_guests is not None:
        room.max_guests = payload.max_guests
    if payload.hourly_rate_inr is not None:
        room.hourly_rate_inr = payload.hourly_rate_inr
    if payload.daily_rate_inr is not None:
        room.daily_rate_inr = payload.daily_rate_inr
    if payload.total_units is not None:
        room.total_units = payload.total_units
    if payload.is_active is not None:
        room.is_active = payload.is_active
    if payload.supported_durations is not None:
        room.supported_durations_json = json.dumps(payload.supported_durations)
    if payload.bathroom_info is not None:
        room.bathroom_info = payload.bathroom_info.strip()
    if payload.images is not None:
        room.images_json = json.dumps(payload.images)
    db.commit()
    db.refresh(room)
    return _serialize_room(room)


@router.post("/admin/short-term-stays/{stay_id}/upload-image")
async def admin_upload_stay_image(
    stay_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    stay = db.get(ShortTermStay, stay_id)
    if not stay:
        raise HTTPException(status_code=404, detail="Short-term stay not found.")
    data = await file.read()
    from app.api.v1.promo_popups import _validate_image_bytes
    ext = _validate_image_bytes(data, file.content_type or "")
    filename = f"stay_{stay_id}_{uuid.uuid4().hex[:10]}{ext}"

    stay_dir = Path(settings.UPLOAD_DIR) / "stays"
    stay_dir.mkdir(parents=True, exist_ok=True)
    try:
        (stay_dir / filename).write_bytes(data)
    except Exception:
        pass

    media = StoredMedia(
        category="stay",
        filename=filename,
        original_filename=(file.filename or filename)[:255],
        mime_type=file.content_type or "image/jpeg",
        size_bytes=len(data),
        image_data=data,
        is_private=False,
        uploaded_by_user_id=current_user.id,
    )
    db.add(media)
    url = f"/uploads/stays/{filename}"
    imgs = _parse_json_list(stay.images_json)
    imgs.append(url)
    stay.images_json = json.dumps(imgs)
    if not stay.primary_image:
        stay.primary_image = url
    db.commit()
    return {"url": url, "images": imgs}


@router.post("/admin/short-term-stays/{stay_id}/moderate")
def admin_moderate_stay(
    stay_id: int,
    payload: AdminStayModerateRequest,
    current_user: User = Depends(require_roles(*ADMIN_ROLES)),
    db: Session = Depends(get_db),
):
    stay = db.scalar(select(ShortTermStay).where(ShortTermStay.id == stay_id, ShortTermStay.deleted_at.is_(None)))
    if not stay:
        raise HTTPException(status_code=404, detail="Short-term stay not found.")
    if payload.action == "approve":
        stay.status = "published"
    elif payload.action == "verify":
        stay.is_verified = True
        stay.status = "published"
    elif payload.action == "suspend":
        stay.status = "suspended"
    elif payload.action == "reject":
        stay.status = "rejected"
    elif payload.action == "toggle_featured":
        stay.is_featured = not stay.is_featured

    log_audit(
        db,
        user_id=current_user.id,
        action=f"admin.short_term_stay.{payload.action}",
        entity_type="short_term_stay",
        entity_id=stay.id,
        details=payload.reason,
    )
    db.commit()
    db.refresh(stay)
    return _serialize_stay(stay, include_details=True)


# ==============================================================================
# PUBLIC STAY DETAIL, PRICING & AVAILABILITY (placed after static routes)
# ==============================================================================
@router.get("/short-term-stays/{id_or_slug}")
def get_short_term_stay_detail(id_or_slug: str, db: Session = Depends(get_db)):
    if id_or_slug.isdigit():
        stay = db.scalar(
            select(ShortTermStay).where(ShortTermStay.id == int(id_or_slug), ShortTermStay.deleted_at.is_(None))
        )
    else:
        stay = db.scalar(
            select(ShortTermStay).where(ShortTermStay.slug == id_or_slug, ShortTermStay.deleted_at.is_(None))
        )
    if not stay:
        raise HTTPException(status_code=404, detail="Short-term stay not found.")
    return _serialize_stay(stay, include_details=True)


@router.post("/short-term-stays/{stay_id}/calculate-price")
def calculate_short_term_stay_price(
    stay_id: int,
    payload: PriceCalcRequest,
    db: Session = Depends(get_db),
):
    stay = db.scalar(select(ShortTermStay).where(ShortTermStay.id == stay_id, ShortTermStay.deleted_at.is_(None)))
    if not stay:
        raise HTTPException(status_code=404, detail="Short-term stay not found.")

    room = None
    if payload.room_id:
        room = db.scalar(select(ShortTermRoom).where(ShortTermRoom.id == payload.room_id, ShortTermRoom.stay_id == stay.id))
    elif stay.rooms:
        room = next((r for r in stay.rooms if r.is_active), None)
    if not room:
        raise HTTPException(status_code=400, detail="No active room found.")

    pricing = _compute_pricing(
        stay, room, payload.booking_mode, payload.check_in_at, payload.check_out_at, rooms_allocation=payload.rooms_allocation
    )
    overlapping = _count_overlapping_bookings(
        db,
        room_id=room.id,
        check_in=_to_utc(payload.check_in_at),
        check_out=_to_utc(payload.check_out_at),
    )
    available_units = max(0, room.total_units - overlapping)
    return {
        **pricing,
        "room_id": room.id,
        "room_name": room.room_name,
        "available": available_units > 0,
        "available_units": available_units,
        "total_units": room.total_units,
    }


@router.get("/short-term-stays/{stay_id}/availability")
def check_short_term_stay_availability(
    stay_id: int,
    check_in_at: datetime,
    check_out_at: datetime,
    db: Session = Depends(get_db),
):
    stay = db.scalar(select(ShortTermStay).where(ShortTermStay.id == stay_id, ShortTermStay.deleted_at.is_(None)))
    if not stay:
        raise HTTPException(status_code=404, detail="Short-term stay not found.")
    ci = _to_utc(check_in_at)
    co = _to_utc(check_out_at)
    if co <= ci:
        raise HTTPException(status_code=400, detail="check_out_at must be after check_in_at.")

    rooms_status = []
    for r in stay.rooms:
        if not r.is_active:
            continue
        overlapping = _count_overlapping_bookings(db, room_id=r.id, check_in=ci, check_out=co)
        avail = max(0, r.total_units - overlapping)
        rooms_status.append(
            {
                "room_id": r.id,
                "room_name": r.room_name,
                "total_units": r.total_units,
                "booked_units": overlapping,
                "available_units": avail,
                "available": avail > 0,
            }
        )
    return {
        "stay_id": stay.id,
        "check_in_at": ci,
        "check_out_at": co,
        "any_available": any(x["available"] for x in rooms_status),
        "rooms": rooms_status,
    }
