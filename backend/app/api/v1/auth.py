from collections import defaultdict
from datetime import datetime, timedelta, timezone
import re
import secrets as py_secrets
import time
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select, func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
import jwt

from app.db.session import get_db
from app.core.security import (
    hash_password,
    verify_password,
    normalize_email,
    normalize_phone,
    is_valid_mobile_number,
    phone_lookup_variants,
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_secure_token,
    hash_otp,
    verify_otp_hash,
    mask_email,
    mask_phone,
    validate_password_strength,
)
from app.core.deps import get_current_user, rate_limit
from app.core.config import settings
from app.models.users import User, Role, UserProfile, PendingRegistration, UserSession
from app.models.actors import Agent, Owner, Buyer, Tenant, Builder
from app.models.marketplace import RecoveryOTP
from app.schemas.schemas import (
    UserRegister,
    RegisterInitiateResponse,
    RegisterOtpVerifyRequest,
    RegisterOtpResendRequest,
    RegisterContactUpdateRequest,
    UserLogin,
    LoginChallengeResponse,
    LoginOtpVerifyRequest,
    LoginOtpResendRequest,
    TokenResponse,
    UserOut,
    RefreshTokenRequest,
    PasswordResetRequest,
    PasswordResetConfirm,
    ProfileUpdate,
    MobileOtpSendRequest,
    MobileOtpVerifyRequest,
    OtpOnlySendRequest,
    OtpOnlySendResponse,
    OtpOnlyVerifyRequest,
    MobilePasswordResetConfirm,
    RecoveryOtpSendRequest,
    RecoveryOtpVerifyRequest,
)
from app.services.audit import log_audit, send_notification
from app.services.sms import is_sms_provider_configured, send_sms_otp
from app.services.email import is_email_provider_configured, send_email_otp

router = APIRouter(prefix="/auth", tags=["Authentication"])

PUBLIC_REGISTRATION_ROLES = {"buyer", "owner", "agent", "builder", "tenant", "advertiser"}
DUPLICATE_ACCOUNT_MSG = (
    "An account already exists with these details. Please log in or use Forgot Password to recover your account."
)

# Sliding-window brute-force login tracker: key -> list of failed attempt timestamps
_login_failures: dict[str, list[float]] = defaultdict(list)
LOGIN_MAX_FAILURES = 5
LOGIN_LOCKOUT_SECONDS = 900


def serialize_user(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        role=user.role.name if user.role else "buyer",
        role_display=user.role.display_name if user.role else "Buyer",
        is_active=user.is_active,
        is_verified=user.is_verified,
        email_verified=bool(user.email_verified),
        mobile_verified=bool(user.mobile_verified),
        account_status=user.account_status or "active",
        is_suspended=user.is_suspended,
        is_demo=user.is_demo,
        terms_version=user.terms_version,
        terms_accepted_at=user.terms_accepted_at,
        created_at=user.created_at,
    )


OTP_EXPIRY_MINUTES = 5
OTP_RESEND_COOLDOWN_SECONDS = 60
OTP_MAX_ATTEMPTS = 5
OTP_LOCKOUT_MINUTES = 15
OTP_HOURLY_LIMIT = 8


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _issue_and_send_otp(
    db: Session,
    *,
    channel: str,
    target: str,
    purpose: str,
    user_id: int | None = None,
) -> dict:
    """Generate a 6-digit CSPRNG OTP, store its HMAC hash, and dispatch via real Email/SMS provider."""
    provider_configured = (
        is_email_provider_configured() if channel == "email" else is_sms_provider_configured()
    )
    if not provider_configured:
        label = "Email SMTP" if channel == "email" else "SMS"
        detail = (
            "Mobile OTP service is temporarily unavailable. Please try again later or contact support."
            if settings.APP_ENV == "production" and channel == "sms"
            else f"{label} OTP delivery is not configured. Please configure {label} provider credentials."
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=detail,
        )

    now = datetime.now(timezone.utc)

    # Temporary brute-force lockout check
    locked_rec = db.scalar(
        select(RecoveryOTP)
        .where(
            RecoveryOTP.target == target,
            RecoveryOTP.purpose == purpose,
            RecoveryOTP.locked_until.is_not(None),
        )
        .order_by(RecoveryOTP.created_at.desc())
    )
    if locked_rec and locked_rec.locked_until and _as_utc(locked_rec.locked_until) > now:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please try again later.",
        )

    # 60-second resend cooldown (only count active/used OTPs, never failed-delivery invalidated rows)
    recent = db.scalar(
        select(RecoveryOTP)
        .where(
            RecoveryOTP.target == target,
            RecoveryOTP.purpose == purpose,
            RecoveryOTP.invalidated.is_(False),
        )
        .order_by(RecoveryOTP.created_at.desc())
    )
    if recent and recent.created_at:
        elapsed = (now - _as_utc(recent.created_at)).total_seconds()
        if elapsed < OTP_RESEND_COOLDOWN_SECONDS:
            wait_sec = max(1, int(OTP_RESEND_COOLDOWN_SECONDS - elapsed))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Please wait {wait_sec}s before requesting another OTP.",
            )

    # Hourly OTP generation cap per target+purpose
    one_hour_ago = now - timedelta(hours=1)
    hourly_count = db.scalar(
        select(func.count(RecoveryOTP.id)).where(
            RecoveryOTP.target == target,
            RecoveryOTP.purpose == purpose,
            RecoveryOTP.created_at >= one_hour_ago,
        )
    ) or 0
    if hourly_count >= OTP_HOURLY_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many OTP requests. Please try again later.",
        )

    # Invalidate previous active OTPs for same target+purpose
    prior_otps = db.scalars(
        select(RecoveryOTP).where(
            RecoveryOTP.target == target,
            RecoveryOTP.purpose == purpose,
            RecoveryOTP.is_used.is_(False),
            RecoveryOTP.invalidated.is_(False),
        )
    ).all()
    for prev in prior_otps:
        prev.invalidated = True

    code = f"{100000 + py_secrets.randbelow(900000)}"
    otp_rec = RecoveryOTP(
        user_id=user_id,
        channel=channel,
        target=target,
        otp_hash=hash_otp(code, target, purpose=purpose),
        purpose=purpose,
        attempts_count=0,
        is_used=False,
        invalidated=False,
        expires_at=now + timedelta(minutes=OTP_EXPIRY_MINUTES),
    )
    db.add(otp_rec)
    db.flush()

    if channel == "email":
        delivered, mode = send_email_otp(target, code, purpose=purpose)
    else:
        delivered, mode = send_sms_otp(target, code, purpose=purpose)

    if not delivered:
        otp_rec.invalidated = True
        db.commit()
        if mode == "rate_limited":
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="OTP provider rate limit reached. Please wait and try again.",
            )
        if mode == "timeout":
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="OTP delivery timed out. Please try again.",
            )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to deliver OTP right now. Please try again shortly.",
        )

    return {
        "sent": True,
        "channel": channel,
        "delivery_mode": mode,
        "cooldown_seconds": OTP_RESEND_COOLDOWN_SECONDS,
        "expires_in_seconds": OTP_EXPIRY_MINUTES * 60,
        "message": "OTP sent successfully.",
    }


def _verify_otp_record(
    db: Session,
    *,
    target: str,
    purpose: str,
    otp_code: str,
) -> RecoveryOTP:
    """Verify an OTP hash with 5-minute expiry, 5-attempt lockout, and single-use enforcement."""
    now = datetime.now(timezone.utc)

    locked_rec = db.scalar(
        select(RecoveryOTP)
        .where(
            RecoveryOTP.target == target,
            RecoveryOTP.purpose == purpose,
            RecoveryOTP.locked_until.is_not(None),
        )
        .order_by(RecoveryOTP.created_at.desc())
    )
    if locked_rec and locked_rec.locked_until and _as_utc(locked_rec.locked_until) > now:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please try again later.",
        )

    rec = db.scalar(
        select(RecoveryOTP)
        .where(
            RecoveryOTP.target == target,
            RecoveryOTP.purpose == purpose,
            RecoveryOTP.is_used.is_(False),
            RecoveryOTP.invalidated.is_(False),
        )
        .order_by(RecoveryOTP.created_at.desc())
    )
    if not rec:
        raise HTTPException(status_code=400, detail="No active OTP found. Please request a new OTP.")

    if _as_utc(rec.expires_at) < now:
        rec.invalidated = True
        db.commit()
        raise HTTPException(status_code=400, detail="OTP expired. Please request a new OTP.")

    if rec.attempts_count >= OTP_MAX_ATTEMPTS:
        rec.invalidated = True
        rec.locked_until = now + timedelta(minutes=OTP_LOCKOUT_MINUTES)
        db.commit()
        raise HTTPException(status_code=429, detail="Too many attempts. Please try again later.")

    if not verify_otp_hash(otp_code.strip(), target, rec.otp_hash, purpose=purpose):
        rec.attempts_count += 1
        if rec.attempts_count >= OTP_MAX_ATTEMPTS:
            rec.invalidated = True
            rec.locked_until = now + timedelta(minutes=OTP_LOCKOUT_MINUTES)
            db.commit()
            raise HTTPException(status_code=429, detail="Too many attempts. Please try again later.")
        db.commit()
        remaining = max(0, OTP_MAX_ATTEMPTS - rec.attempts_count)
        raise HTTPException(
            status_code=400,
            detail=f"Invalid OTP. Please try again. ({remaining} attempt(s) remaining)",
        )

    # Atomic single-use update to prevent OTP replay and concurrent verification races
    result = db.execute(
        update(RecoveryOTP)
        .where(
            RecoveryOTP.id == rec.id,
            RecoveryOTP.is_used.is_(False),
            RecoveryOTP.invalidated.is_(False),
        )
        .values(is_used=True, verified_at=now)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=400, detail="OTP has already been used. Please request a new OTP.")
    db.refresh(rec)
    return rec


def _check_duplicate_user(db: Session, norm_email: str | None, norm_phone: str | None) -> None:
    existing_email = None
    if norm_email:
        existing_email = db.scalar(
            select(User).where(
                (func.lower(func.trim(User.email)) == norm_email) | (User.normalized_email == norm_email)
            )
        )
    existing_phone = None
    if norm_phone:
        variants = phone_lookup_variants(norm_phone)
        existing_phone = db.scalar(
            select(User).where(User.phone.in_(variants) | (User.normalized_mobile == norm_phone))
        )
    if existing_email or existing_phone:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=DUPLICATE_ACCOUNT_MSG,
        )


def _finalize_pending_registration(
    db: Session, pending: PendingRegistration, request: Request
) -> dict:
    requires_email = bool(pending.normalized_email)
    ready_to_activate = pending.mobile_verified and (pending.email_verified if requires_email else True)
    if not ready_to_activate:
        db.commit()
        return {
            "verified": True,
            "account_activated": False,
            "email_verified": pending.email_verified,
            "mobile_verified": pending.mobile_verified,
            "message": (
                "Email verification successful."
                if pending.email_verified and not pending.mobile_verified
                else "Mobile verification successful."
            ),
        }

    _check_duplicate_user(db, pending.normalized_email, pending.normalized_mobile)

    role = db.scalar(select(Role).where(Role.name == pending.role_name))
    if not role:
        role = Role(name=pending.role_name, display_name=pending.role_name.replace("_", " ").title())
        db.add(role)
        db.flush()

    user = User(
        email=pending.normalized_email,
        normalized_email=pending.normalized_email,
        full_name=pending.full_name,
        phone=pending.normalized_mobile,
        normalized_mobile=pending.normalized_mobile,
        password_hash=pending.password_hash,
        role_id=role.id,
        is_active=True,
        is_verified=True,
        email_verified=bool(pending.email_verified),
        mobile_verified=True,
        account_status="active",
        terms_version=pending.terms_version,
        terms_accepted_at=pending.terms_accepted_at,
    )
    try:
        db.add(user)
        db.flush()

        db.add(UserProfile(user_id=user.id))
        if pending.role_name == "buyer":
            db.add(Buyer(user_id=user.id))
        elif pending.role_name == "owner":
            db.add(Owner(user_id=user.id))
        elif pending.role_name == "agent":
            db.add(Agent(user_id=user.id, agency_name=f"{user.full_name} Realty"))
        elif pending.role_name == "tenant":
            db.add(Tenant(user_id=user.id))
        elif pending.role_name == "builder":
            slug = f"{user.full_name.lower().replace(' ', '-')}-{user.id}"
            db.add(Builder(user_id=user.id, company_name=f"{user.full_name} Developers", slug=slug))

        send_notification(
            db,
            user_id=user.id,
            event_type="welcome",
            title="Welcome to INDIAN HOMES PROPERTIES",
            message=f"Hello {user.full_name}, your email and mobile number are verified and your {role.display_name} account is active.",
            action_url="/dashboard",
        )
        log_audit(
            db,
            user_id=user.id,
            action="user.register_verified",
            entity_type="user",
            entity_id=user.id,
            details=f"Verified and activated as {role.name}",
            ip_address=request.client.host if request.client else None,
        )
        db.delete(pending)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=DUPLICATE_ACCOUNT_MSG,
        )

    return {
        "verified": True,
        "account_activated": True,
        "email_verified": True,
        "mobile_verified": True,
        "message": "Congratulations! Your account has been successfully verified and created.",
    }


@router.post("/register", response_model=RegisterInitiateResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(rate_limit(20, 60))])
@router.post("/register/initiate", response_model=RegisterInitiateResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(rate_limit(20, 60))])
def register(payload: UserRegister, request: Request, db: Session = Depends(get_db)):
    if not payload.terms_accepted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You must agree to the Terms and Conditions and Privacy Policy before registering.",
        )

    if payload.confirm_password is not None and payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password and Confirm Password do not match.",
        )

    role_name = payload.role.lower().strip()
    if role_name not in PUBLIC_REGISTRATION_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Public registration only supports roles: {', '.join(sorted(PUBLIC_REGISTRATION_ROLES))}",
        )

    pw_ok, pw_err = validate_password_strength(payload.password)
    if not pw_ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=pw_err)

    norm_email = normalize_email(payload.email) if payload.email else None
    if not is_valid_mobile_number(payload.phone, payload.country_code):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please enter a valid 10-digit Indian mobile number or valid international number.",
        )
    norm_phone = normalize_phone(payload.phone, payload.country_code)
    if not norm_phone:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please enter a valid mobile number.")

    _check_duplicate_user(db, norm_email, norm_phone)

    now = datetime.now(timezone.utc)

    # Free Mobile + Password mode (when REQUIRE_SMS_OTP is False)
    if not settings.REQUIRE_SMS_OTP:
        role = db.scalar(select(Role).where(Role.name == role_name))
        if not role:
            role = Role(name=role_name, display_name=role_name.replace("_", " ").title())
            db.add(role)
            db.flush()

        user = User(
            email=norm_email,
            normalized_email=norm_email,
            full_name=payload.full_name.strip(),
            phone=norm_phone,
            normalized_mobile=norm_phone,
            password_hash=hash_password(payload.password),
            role_id=role.id,
            is_active=True,
            is_verified=True,
            email_verified=False,
            mobile_verified=False,
            account_status="active",
            terms_version=payload.terms_version or "2026.1",
            terms_accepted_at=now,
        )
        try:
            db.add(user)
            db.flush()

            db.add(UserProfile(user_id=user.id))
            if role_name == "buyer":
                db.add(Buyer(user_id=user.id))
            elif role_name == "owner":
                db.add(Owner(user_id=user.id))
            elif role_name == "agent":
                db.add(Agent(user_id=user.id, agency_name=f"{user.full_name} Realty"))
            elif role_name == "tenant":
                db.add(Tenant(user_id=user.id))
            elif role_name == "builder":
                slug = f"{user.full_name.lower().replace(' ', '-')}-{user.id}"
                db.add(Builder(user_id=user.id, company_name=f"{user.full_name} Developers", slug=slug))

            send_notification(
                db,
                user_id=user.id,
                event_type="welcome",
                title="Welcome to INDIAN HOMES PROPERTIES",
                message=f"Hello {user.full_name}, your {role.display_name} account is active.",
                action_url="/dashboard",
            )
            log_audit(
                db,
                user_id=user.id,
                action="user.register",
                entity_type="user",
                entity_id=user.id,
                details=f"Registered as {role.name} (password mode)",
                ip_address=request.client.host if request.client else None,
            )
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=DUPLICATE_ACCOUNT_MSG,
            )

        return RegisterInitiateResponse(
            otp_required=False,
            account_activated=True,
            registration_token=None,
            masked_email=mask_email(norm_email) if norm_email else None,
            masked_mobile=mask_phone(norm_phone),
            email_verified=False,
            mobile_verified=False,
            cooldown_seconds=0,
            expires_in_seconds=0,
            message="Congratulations! Your account has been created successfully. You can now log in.",
        )

    # Reuse or replace an incomplete PendingRegistration for this email/phone
    pending_filter = PendingRegistration.normalized_mobile == norm_phone
    if norm_email:
        pending_filter = (PendingRegistration.normalized_email == norm_email) | pending_filter
    existing_pending = db.scalars(select(PendingRegistration).where(pending_filter)).all()
    for p in existing_pending:
        db.delete(p)
    db.flush()

    reg_token = generate_secure_token(32)
    pending = PendingRegistration(
        registration_token=reg_token,
        full_name=payload.full_name.strip(),
        role_name=role_name,
        normalized_email=norm_email,
        normalized_mobile=norm_phone,
        password_hash=hash_password(payload.password),
        terms_version=payload.terms_version or "2026.1",
        terms_accepted_at=now,
        email_verified=False,
        mobile_verified=False,
        expires_at=now + timedelta(minutes=30),
    )
    db.add(pending)
    db.flush()

    # Issue and send OTPs: mobile is always required; email only if provided
    if norm_email:
        _issue_and_send_otp(db, channel="email", target=norm_email, purpose="register_email")
    _issue_and_send_otp(db, channel="sms", target=norm_phone, purpose="register_mobile")
    db.commit()

    return RegisterInitiateResponse(
        registration_token=reg_token,
        masked_email=mask_email(norm_email) if norm_email else None,
        masked_mobile=mask_phone(norm_phone),
        email_verified=False,
        mobile_verified=False,
        cooldown_seconds=OTP_RESEND_COOLDOWN_SECONDS,
        expires_in_seconds=OTP_EXPIRY_MINUTES * 60,
        message=(
            "OTP sent successfully to your email and mobile number."
            if norm_email
            else "OTP sent successfully to your mobile number."
        ),
    )


def _get_active_pending(db: Session, token: str) -> PendingRegistration:
    pending = db.scalar(
        select(PendingRegistration).where(PendingRegistration.registration_token == token)
    )
    if not pending:
        raise HTTPException(status_code=400, detail="Registration session not found or already completed.")
    if _as_utc(pending.expires_at) < datetime.now(timezone.utc):
        db.delete(pending)
        db.commit()
        raise HTTPException(status_code=400, detail="Registration session expired. Please start registration again.")
    return pending


@router.post("/register/verify-email", dependencies=[Depends(rate_limit(20, 60))])
def verify_registration_email(payload: RegisterOtpVerifyRequest, request: Request, db: Session = Depends(get_db)):
    pending = _get_active_pending(db, payload.registration_token)
    if not pending.email_verified:
        _verify_otp_record(
            db,
            target=pending.normalized_email,
            purpose="register_email",
            otp_code=payload.otp_code,
        )
        pending.email_verified = True
        pending.email_verified_at = datetime.now(timezone.utc)
    return _finalize_pending_registration(db, pending, request)


@router.post("/register/verify-mobile", dependencies=[Depends(rate_limit(20, 60))])
def verify_registration_mobile(payload: RegisterOtpVerifyRequest, request: Request, db: Session = Depends(get_db)):
    pending = _get_active_pending(db, payload.registration_token)
    if not pending.mobile_verified:
        _verify_otp_record(
            db,
            target=pending.normalized_mobile,
            purpose="register_mobile",
            otp_code=payload.otp_code,
        )
        pending.mobile_verified = True
        pending.mobile_verified_at = datetime.now(timezone.utc)
    return _finalize_pending_registration(db, pending, request)


@router.post("/register/resend-otp", dependencies=[Depends(rate_limit(15, 60))])
def resend_registration_otp(payload: RegisterOtpResendRequest, db: Session = Depends(get_db)):
    pending = _get_active_pending(db, payload.registration_token)
    if payload.channel == "email":
        if pending.email_verified:
            raise HTTPException(status_code=400, detail="Email is already verified.")
        res = _issue_and_send_otp(db, channel="email", target=pending.normalized_email, purpose="register_email")
    else:
        if pending.mobile_verified:
            raise HTTPException(status_code=400, detail="Mobile number is already verified.")
        res = _issue_and_send_otp(db, channel="sms", target=pending.normalized_mobile, purpose="register_mobile")
    db.commit()
    return res


@router.post("/register/update-contact", dependencies=[Depends(rate_limit(10, 60))])
def update_registration_contact(payload: RegisterContactUpdateRequest, db: Session = Depends(get_db)):
    pending = _get_active_pending(db, payload.registration_token)
    if payload.email:
        if pending.email_verified:
            raise HTTPException(status_code=400, detail="Email is already verified and cannot be changed.")
        norm_email = normalize_email(payload.email)
        _check_duplicate_user(db, norm_email, None)
        pending.normalized_email = norm_email
        _issue_and_send_otp(db, channel="email", target=norm_email, purpose="register_email")
    if payload.phone:
        if pending.mobile_verified:
            raise HTTPException(status_code=400, detail="Mobile number is already verified and cannot be changed.")
        if not is_valid_mobile_number(payload.phone, payload.country_code):
            raise HTTPException(status_code=400, detail="Please enter a valid mobile number.")
        norm_phone = normalize_phone(payload.phone, payload.country_code)
        _check_duplicate_user(db, "", norm_phone)
        pending.normalized_mobile = norm_phone or pending.normalized_mobile
        _issue_and_send_otp(db, channel="sms", target=pending.normalized_mobile, purpose="register_mobile")
    db.commit()
    return {
        "updated": True,
        "masked_email": mask_email(pending.normalized_email),
        "masked_mobile": mask_phone(pending.normalized_mobile),
        "message": "Contact updated and fresh OTP sent successfully.",
    }


@router.post("/login", response_model=LoginChallengeResponse, response_model_exclude_none=True, dependencies=[Depends(rate_limit(30, 60))])
def login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    raw_identifier = (payload.identifier or payload.phone or (str(payload.email) if payload.email else "")).strip()
    if not raw_identifier:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Mobile number or email is required")

    client_ip = request.client.host if request.client else "unknown"
    user = None
    lock_target = ""
    if "@" in raw_identifier:
        norm_email = normalize_email(raw_identifier)
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", norm_email):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please enter a valid email address")
        lock_target = norm_email
        user = db.scalar(select(User).where(func.lower(func.trim(User.email)) == norm_email, User.deleted_at.is_(None)))
    else:
        if not is_valid_mobile_number(raw_identifier, payload.country_code):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please enter a valid mobile number")
        norm_phone = normalize_phone(raw_identifier, payload.country_code)
        if not norm_phone:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please enter a valid mobile number")
        lock_target = norm_phone
        variants = phone_lookup_variants(norm_phone)
        user = db.scalar(select(User).where(User.phone.in_(variants), User.deleted_at.is_(None)))

    lock_key = f"{client_ip}:{lock_target}"
    now_ts = time.time()
    recent_failures = [ts for ts in _login_failures[lock_key] if ts > now_ts - LOGIN_LOCKOUT_SECONDS]
    _login_failures[lock_key] = recent_failures
    if len(recent_failures) >= LOGIN_MAX_FAILURES:
        log_audit(
            db,
            user_id=user.id if user else None,
            action="user.login_locked",
            entity_type="user",
            entity_id=user.id if user else None,
            details="Temporary brute-force lockout triggered",
            ip_address=client_ip,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Please try again in 15 minutes or use Forgot Password.",
        )

    if not user or not verify_password(payload.password, user.password_hash):
        _login_failures[lock_key].append(now_ts)
        log_audit(
            db,
            user_id=user.id if user else None,
            action="user.login_failed",
            entity_type="user",
            entity_id=user.id if user else None,
            details="Invalid credentials",
            ip_address=client_ip,
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid mobile number/email or password")

    if settings.APP_ENV == "production" and user.is_demo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo accounts are disabled in production. Please register or sign in with a customer account.",
        )
    if user.is_suspended or not user.is_active or user.account_status == "suspended":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your account is suspended or inactive")

    _login_failures.pop(lock_key, None)

    # Free Mobile + Password direct login mode (when REQUIRE_SMS_OTP is False)
    if not settings.REQUIRE_SMS_OTP:
        user.last_login_at = datetime.now(timezone.utc)
        role_name = user.role.name if user.role else "buyer"
        access_token = create_access_token(str(user.id), role_name)
        refresh_token = create_refresh_token(str(user.id), role_name)
        r_payload = decode_token(refresh_token)
        db.add(
            UserSession(
                user_id=user.id,
                refresh_jti=r_payload["jti"],
                user_agent=request.headers.get("user-agent", "")[:300],
                ip_address=client_ip,
                expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
            )
        )
        log_audit(
            db,
            user_id=user.id,
            action="user.login",
            entity_type="user",
            entity_id=user.id,
            details="Direct password login",
            ip_address=client_ip,
        )
        db.commit()
        return LoginChallengeResponse(
            otp_required=False,
            challenge_token=None,
            channel=None,
            masked_email=mask_email(user.email) if user.email else None,
            masked_mobile=mask_phone(user.phone),
            email_verified=bool(user.email_verified),
            mobile_verified=bool(user.mobile_verified),
            cooldown_seconds=0,
            expires_in_seconds=0,
            message="Login successful. Welcome to Indian Homes Properties!",
            access_token=access_token,
            refresh_token=refresh_token,
            user=serialize_user(user),
        )

    # Determine verified contact channels (never auto-mark unverified contacts as verified)
    email_verified = bool(user.email_verified)
    mobile_verified = bool(user.mobile_verified)

    if mobile_verified and user.phone:
        default_channel = "sms"
        purpose = "login_otp"
        target = user.normalized_mobile or normalize_phone(user.phone) or user.phone
    elif email_verified and user.email:
        default_channel = "email"
        purpose = "login_otp"
        target = user.normalized_email or normalize_email(user.email)
    else:
        # Legacy existing user with unverified contacts: guide through contact verification OTP
        if user.phone and (is_sms_provider_configured() or not user.email):
            default_channel = "sms"
            purpose = "verify_contact_mobile"
            target = user.normalized_mobile or normalize_phone(user.phone) or user.phone
        else:
            default_channel = "email"
            purpose = "verify_contact_email"
            target = user.normalized_email or normalize_email(user.email or "")

    # If a valid, active, unexpired OTP was just sent within the cooldown window,
    # proceed directly to the OTP screen instead of blocking login with a 429 wait error.
    now_utc = datetime.now(timezone.utc)
    active_recent = db.scalar(
        select(RecoveryOTP)
        .where(
            RecoveryOTP.target == target,
            RecoveryOTP.purpose == purpose,
            RecoveryOTP.is_used.is_(False),
            RecoveryOTP.invalidated.is_(False),
            RecoveryOTP.expires_at > now_utc,
        )
        .order_by(RecoveryOTP.created_at.desc())
    )
    cooldown_sec = OTP_RESEND_COOLDOWN_SECONDS
    otp_message = "OTP sent successfully."
    if active_recent and active_recent.created_at and (now_utc - _as_utc(active_recent.created_at)).total_seconds() < OTP_RESEND_COOLDOWN_SECONDS:
        elapsed = (now_utc - _as_utc(active_recent.created_at)).total_seconds()
        cooldown_sec = max(1, int(OTP_RESEND_COOLDOWN_SECONDS - elapsed))
        otp_message = "An active OTP was already sent. Please enter it below."
    else:
        _issue_and_send_otp(db, channel=default_channel, target=target, purpose=purpose, user_id=user.id)

    challenge_jti = py_secrets.token_hex(16)
    challenge_token = jwt.encode(
        {
            "sub": str(user.id),
            "type": "login_challenge",
            "jti": challenge_jti,
            "exp": int((datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp()),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    log_audit(
        db,
        user_id=user.id,
        action="user.login_otp_sent",
        entity_type="user",
        entity_id=user.id,
        details=f"Channel={default_channel} Purpose={purpose}",
        ip_address=client_ip,
    )
    db.commit()

    return LoginChallengeResponse(
        otp_required=True,
        challenge_token=challenge_token,
        channel=default_channel,
        masked_email=mask_email(user.email) if user.email else None,
        masked_mobile=mask_phone(user.phone),
        email_verified=email_verified,
        mobile_verified=mobile_verified,
        cooldown_seconds=cooldown_sec,
        expires_in_seconds=OTP_EXPIRY_MINUTES * 60,
        message=otp_message,
    )


def _resolve_login_challenge(db: Session, challenge_token: str, channel: str) -> tuple[User, str, str]:
    try:
        decoded = decode_token(challenge_token)
        if decoded.get("type") != "login_challenge":
            raise HTTPException(status_code=401, detail="Invalid login verification session.")
        user_id = int(decoded["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(status_code=401, detail="Login verification session expired. Please sign in again.")

    user = db.get(User, user_id)
    if not user or user.deleted_at is not None or user.is_suspended or not user.is_active:
        raise HTTPException(status_code=403, detail="Account unavailable.")

    if channel == "sms":
        if not user.phone:
            raise HTTPException(status_code=400, detail="No mobile number associated with this account.")
        if user.mobile_verified:
            purpose = "login_otp"
        elif not user.email_verified:
            purpose = "verify_contact_mobile"
        else:
            raise HTTPException(status_code=400, detail="Mobile number is not verified. Please use your verified email.")
        target = user.normalized_mobile or normalize_phone(user.phone) or user.phone
    else:
        if user.email_verified:
            purpose = "login_otp"
        elif not user.mobile_verified:
            purpose = "verify_contact_email"
        else:
            raise HTTPException(status_code=400, detail="Email is not verified. Please use your verified mobile number.")
        target = user.normalized_email or normalize_email(user.email)

    return user, target, purpose


@router.post("/login/resend-otp", dependencies=[Depends(rate_limit(15, 60))])
def resend_login_otp(payload: LoginOtpResendRequest, db: Session = Depends(get_db)):
    user, target, purpose = _resolve_login_challenge(db, payload.challenge_token, payload.channel)
    res = _issue_and_send_otp(db, channel=payload.channel, target=target, purpose=purpose, user_id=user.id)
    db.commit()
    return {
        **res,
        "channel": payload.channel,
    }


@router.post("/login/verify-otp", response_model=TokenResponse, dependencies=[Depends(rate_limit(20, 60))])
def verify_login_otp(payload: LoginOtpVerifyRequest, request: Request, db: Session = Depends(get_db)):
    user, target, purpose = _resolve_login_challenge(db, payload.challenge_token, payload.channel)
    _verify_otp_record(db, target=target, purpose=purpose, otp_code=payload.otp_code)

    if purpose == "verify_contact_email":
        user.email_verified = True
        user.is_verified = True
        user.normalized_email = user.normalized_email or normalize_email(user.email)
    elif purpose == "verify_contact_mobile":
        user.mobile_verified = True
        user.is_verified = True
        user.normalized_mobile = user.normalized_mobile or normalize_phone(user.phone)

    user.last_login_at = datetime.now(timezone.utc)
    role_name = user.role.name if user.role else "buyer"
    access_token = create_access_token(str(user.id), role_name)
    refresh_token = create_refresh_token(str(user.id), role_name)
    r_payload = decode_token(refresh_token)

    db.add(
        UserSession(
            user_id=user.id,
            refresh_jti=r_payload["jti"],
            user_agent=request.headers.get("user-agent", "")[:300],
            ip_address=request.client.host if request.client else None,
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    log_audit(
        db,
        user_id=user.id,
        action="user.login",
        entity_type="user",
        entity_id=user.id,
        details=f"Verified via {payload.channel} ({purpose})",
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, user=serialize_user(user))


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshTokenRequest, db: Session = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token)
        if decoded.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid refresh token")
        jti = decoded["jti"]
        user_id = int(decoded["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    session = db.scalar(select(UserSession).where(UserSession.refresh_jti == jti, UserSession.is_revoked.is_(False)))
    if not session:
        raise HTTPException(status_code=401, detail="Session revoked or not found")

    user = db.get(User, user_id)
    if not user or user.is_suspended or not user.is_active:
        raise HTTPException(status_code=403, detail="Account unavailable")

    session.is_revoked = True
    role_name = user.role.name if user.role else "buyer"
    new_access = create_access_token(str(user.id), role_name)
    new_refresh = create_refresh_token(str(user.id), role_name)
    new_r = decode_token(new_refresh)
    db.add(
        UserSession(
            user_id=user.id,
            refresh_jti=new_r["jti"],
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    db.commit()
    return TokenResponse(access_token=new_access, refresh_token=new_refresh, user=serialize_user(user))


@router.post("/logout")
def logout(
    response: Response,
    payload: RefreshTokenRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload and payload.refresh_token:
        try:
            decoded = decode_token(payload.refresh_token)
            jti = decoded.get("jti")
            if jti:
                session = db.scalar(select(UserSession).where(UserSession.refresh_jti == jti))
                if session:
                    session.is_revoked = True
        except jwt.PyJWTError:
            pass
    else:
        db.execute(
            update(UserSession)
            .where(UserSession.user_id == current_user.id, UserSession.is_revoked.is_(False))
            .values(is_revoked=True)
        )
    response.delete_cookie("ih_refresh_token")
    log_audit(db, user_id=current_user.id, action="user.logout", entity_type="user", entity_id=current_user.id)
    db.commit()
    return {"message": "Logged out successfully"}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == current_user.id))
    buyer = db.scalar(select(Buyer).where(Buyer.user_id == current_user.id))
    agent = db.scalar(select(Agent).where(Agent.user_id == current_user.id))
    return {
        "user": serialize_user(current_user),
        "profile": {
            "bio": profile.bio if profile else None,
            "address": profile.address if profile else None,
            "city": profile.city if profile else None,
            "state": profile.state if profile else None,
            "pincode": profile.pincode if profile else None,
            "kyc_status": profile.kyc_status if profile else "pending",
        },
        "buyer_preferences": {
            "preferred_cities": buyer.preferred_cities,
            "min_budget_inr": float(buyer.min_budget_inr) if buyer.min_budget_inr else None,
            "max_budget_inr": float(buyer.max_budget_inr) if buyer.max_budget_inr else None,
        }
        if buyer
        else None,
        "agent_profile": {
            "id": agent.id,
            "agency_name": agent.agency_name,
            "rera_license_no": agent.rera_license_no,
            "experience_years": agent.experience_years,
            "rating": agent.rating,
            "deals_closed": agent.deals_closed,
            "monthly_target_inr": float(agent.monthly_target_inr),
            "is_verified": agent.is_verified,
        }
        if agent
        else None,
    }


@router.put("/me")
def update_me(payload: ProfileUpdate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.full_name:
        current_user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        norm_phone = normalize_phone(payload.phone)
        if norm_phone:
            variants = phone_lookup_variants(norm_phone)
            dup = db.scalar(select(User).where(User.phone.in_(variants), User.id != current_user.id))
            if dup:
                raise HTTPException(status_code=409, detail="This mobile number is already registered.")
        current_user.phone = norm_phone

    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == current_user.id))
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)
    for field in ("bio", "address", "city", "state", "pincode"):
        val = getattr(payload, field)
        if val is not None:
            setattr(profile, field, val)

    buyer = db.scalar(select(Buyer).where(Buyer.user_id == current_user.id))
    if buyer:
        if payload.preferred_cities is not None:
            buyer.preferred_cities = payload.preferred_cities
        if payload.min_budget_inr is not None:
            buyer.min_budget_inr = payload.min_budget_inr
        if payload.max_budget_inr is not None:
            buyer.max_budget_inr = payload.max_budget_inr

    db.commit()
    return {"message": "Profile updated", "user": serialize_user(current_user)}


@router.post("/verify-email")
def verify_email(token: str, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email_verification_token == token))
    if not user:
        raise HTTPException(status_code=400, detail="Invalid verification token")
    user.is_verified = True
    user.email_verification_token = None
    db.commit()
    return {"message": "Email verified successfully"}


@router.post("/password-reset/request")
def request_password_reset(payload: PasswordResetRequest, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if user:
        user.password_reset_token = generate_secure_token(24)
        user.password_reset_expires = datetime.now(timezone.utc) + timedelta(hours=1)
        db.commit()
    return {"message": "If an account exists for that email, a password reset link has been sent."}


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirm, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.password_reset_token == payload.token))
    if not user or not user.password_reset_expires:
        raise HTTPException(status_code=400, detail="Invalid reset token")
    exp = user.password_reset_expires
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Reset token has expired")
    user.password_hash = hash_password(payload.new_password)
    user.password_reset_token = None
    user.password_reset_expires = None
    db.commit()
    return {"message": "Password updated successfully"}


@router.post("/otp-login/send", response_model=OtpOnlySendResponse, dependencies=[Depends(rate_limit(10, 60))])
@router.post("/otp/send", response_model=OtpOnlySendResponse, dependencies=[Depends(rate_limit(10, 60))])
def otp_only_send(payload: OtpOnlySendRequest, request: Request, db: Session = Depends(get_db)):
    """Production Mobile OTP-Only Authentication — Step 1: Send 6-digit SMS OTP."""
    norm_phone = _resolve_phone_input(payload.phone, payload.country_code)
    variants = phone_lookup_variants(norm_phone)
    user = db.scalar(select(User).where(User.phone.in_(variants), User.deleted_at.is_(None)))

    if user:
        if settings.APP_ENV == "production" and user.is_demo:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Demo accounts are disabled in production. Please use your own mobile number.",
            )
        if user.is_suspended or not user.is_active or user.account_status == "suspended":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your account is suspended or inactive. Please contact support.",
            )

    res = _issue_and_send_otp(
        db,
        channel="sms",
        target=norm_phone,
        purpose="mobile_otp_auth",
        user_id=user.id if user else None,
    )
    log_audit(
        db,
        user_id=user.id if user else None,
        action="user.otp_auth_sent",
        entity_type="user",
        entity_id=user.id if user else None,
        details=f"existing_user={bool(user)} target={mask_phone(norm_phone)}",
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return OtpOnlySendResponse(
        sent=True,
        masked_mobile=mask_phone(norm_phone),
        is_existing_user=bool(user),
        cooldown_seconds=res["cooldown_seconds"],
        expires_in_seconds=res["expires_in_seconds"],
        message="OTP sent successfully to your mobile number.",
    )


@router.post("/otp-login/verify", response_model=TokenResponse, dependencies=[Depends(rate_limit(20, 60))])
@router.post("/otp/verify", response_model=TokenResponse, dependencies=[Depends(rate_limit(20, 60))])
def otp_only_verify(
    payload: OtpOnlyVerifyRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Production Mobile OTP-Only Authentication — Step 2: Verify OTP & issue JWT session."""
    norm_phone = _resolve_phone_input(payload.phone, payload.country_code)
    variants = phone_lookup_variants(norm_phone)
    user = db.scalar(select(User).where(User.phone.in_(variants), User.deleted_at.is_(None)))

    if user:
        if settings.APP_ENV == "production" and user.is_demo:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Demo accounts are disabled in production.",
            )
        if user.is_suspended or not user.is_active or user.account_status == "suspended":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your account is suspended or inactive.",
            )
    else:
        # Validate new user registration fields BEFORE consuming the OTP
        role_name = (payload.role or "buyer").lower().strip()
        if role_name not in PUBLIC_REGISTRATION_ROLES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Public registration only supports roles: {', '.join(sorted(PUBLIC_REGISTRATION_ROLES))}",
            )
        if not payload.full_name or len(payload.full_name.strip()) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please enter your full name to complete registration.",
            )
        if not payload.terms_accepted:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please accept the Terms and Conditions and Privacy Policy to create your account.",
            )

    # Cryptographically verify salted OTP hash with 5-min expiry, attempt lockout, and atomic single-use
    _verify_otp_record(
        db,
        target=norm_phone,
        purpose="mobile_otp_auth",
        otp_code=payload.otp_code,
    )

    now = datetime.now(timezone.utc)
    client_ip = request.client.host if request.client else None

    if user is None:
        role_name = (payload.role or "buyer").lower().strip()
        role = db.scalar(select(Role).where(Role.name == role_name))
        if not role:
            role = Role(name=role_name, display_name=role_name.replace("_", " ").title())
            db.add(role)
            db.flush()

        user = User(
            email=None,
            normalized_email=None,
            full_name=payload.full_name.strip(),
            phone=norm_phone,
            normalized_mobile=norm_phone,
            password_hash=hash_password(generate_secure_token(32)),
            role_id=role.id,
            is_active=True,
            is_verified=True,
            email_verified=False,
            mobile_verified=True,
            account_status="active",
            terms_version=payload.terms_version or "2026.1",
            terms_accepted_at=now,
            last_login_at=now,
        )
        try:
            db.add(user)
            db.flush()

            db.add(UserProfile(user_id=user.id))
            if role_name == "buyer":
                db.add(Buyer(user_id=user.id))
            elif role_name == "owner":
                db.add(Owner(user_id=user.id))
            elif role_name == "agent":
                db.add(Agent(user_id=user.id, agency_name=f"{user.full_name} Realty"))
            elif role_name == "tenant":
                db.add(Tenant(user_id=user.id))
            elif role_name == "builder":
                slug = f"{user.full_name.lower().replace(' ', '-')}-{user.id}"
                db.add(Builder(user_id=user.id, company_name=f"{user.full_name} Developers", slug=slug))

            send_notification(
                db,
                user_id=user.id,
                event_type="welcome",
                title="Welcome to INDIAN HOMES PROPERTIES",
                message=f"Hello {user.full_name}, your mobile number is verified and your {role.display_name} account is active.",
                action_url="/dashboard",
            )
            log_audit(
                db,
                user_id=user.id,
                action="user.otp_register_and_login",
                entity_type="user",
                entity_id=user.id,
                details=f"Registered via mobile OTP as {role.name}",
                ip_address=client_ip,
            )
        except IntegrityError:
            db.rollback()
            # Concurrent registration race: fetch the existing user instead of duplicating
            user = db.scalar(select(User).where(User.phone.in_(variants), User.deleted_at.is_(None)))
            if not user:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=DUPLICATE_ACCOUNT_MSG)
    else:
        user.mobile_verified = True
        user.is_verified = True
        user.normalized_mobile = user.normalized_mobile or norm_phone
        user.last_login_at = now
        log_audit(
            db,
            user_id=user.id,
            action="user.otp_login",
            entity_type="user",
            entity_id=user.id,
            details="Authenticated via mobile OTP",
            ip_address=client_ip,
        )

    role_name = user.role.name if user.role else "buyer"
    access_token = create_access_token(str(user.id), role_name)
    refresh_token = create_refresh_token(str(user.id), role_name)
    r_payload = decode_token(refresh_token)

    db.add(
        UserSession(
            user_id=user.id,
            refresh_jti=r_payload["jti"],
            user_agent=request.headers.get("user-agent", "")[:300],
            ip_address=client_ip,
            expires_at=now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
    )
    db.commit()

    # Set secure HttpOnly refresh cookie alongside JWT response
    response.set_cookie(
        key="ih_refresh_token",
        value=refresh_token,
        httponly=True,
        secure=bool(settings.COOKIE_SECURE or settings.APP_ENV == "production"),
        samesite="lax",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, user=serialize_user(user))


def _resolve_phone_input(phone: str, country_code: str = "+91") -> str:
    raw = (phone or "").strip()
    if not is_valid_mobile_number(raw, country_code):
        raise HTTPException(status_code=400, detail="Please enter a valid mobile number")
    norm = normalize_phone(raw, country_code)
    if not norm:
        raise HTTPException(status_code=400, detail="Please enter a valid mobile number")
    return norm


@router.get("/forgot-password/methods")
def get_recovery_methods():
    return {
        "email_enabled": is_email_provider_configured(),
        "sms_enabled": is_sms_provider_configured(),
    }


def _resolve_recovery_target(
    db: Session, identifier: str, channel: str, country_code: str = "+91"
) -> tuple[str, User | None]:
    raw = (identifier or "").strip()
    if channel == "email" or "@" in raw:
        norm_email = normalize_email(raw)
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", norm_email):
            raise HTTPException(status_code=400, detail="Please enter a valid email address.")
        user = db.scalar(select(User).where(func.lower(func.trim(User.email)) == norm_email, User.deleted_at.is_(None)))
        return norm_email, user

    norm_phone = _resolve_phone_input(raw, country_code)
    variants = phone_lookup_variants(norm_phone)
    user = db.scalar(select(User).where(User.phone.in_(variants), User.deleted_at.is_(None)))
    return norm_phone, user


def _send_recovery_otp_core(
    *,
    db: Session,
    identifier: str,
    channel: str,
    country_code: str,
) -> dict:
    if channel not in {"email", "sms"}:
        raise HTTPException(status_code=400, detail="Recovery channel must be 'email' or 'sms'.")

    provider_configured = (
        is_email_provider_configured() if channel == "email" else is_sms_provider_configured()
    )
    if not provider_configured:
        label = "Email SMTP" if channel == "email" else "SMS"
        raise HTTPException(
            status_code=503,
            detail=f"{label} OTP delivery is not configured. Please configure {label} provider credentials.",
        )

    target, user = _resolve_recovery_target(db, identifier, channel, country_code)

    # Enforce 60-second resend cooldown
    recent = db.scalar(
        select(RecoveryOTP)
        .where(RecoveryOTP.target == target, RecoveryOTP.purpose == "password_reset")
        .order_by(RecoveryOTP.created_at.desc())
    )
    if recent and recent.created_at:
        created = recent.created_at if recent.created_at.tzinfo else recent.created_at.replace(tzinfo=timezone.utc)
        elapsed = (datetime.now(timezone.utc) - created).total_seconds()
        if elapsed < 60:
            wait_sec = int(60 - elapsed)
            raise HTTPException(status_code=429, detail=f"Please wait {wait_sec}s before requesting another OTP.")

    # Only send OTPs to contact details already associated with the account
    if not user:
        return {
            "sent": True,
            "channel": channel,
            "cooldown_seconds": 60,
            "expires_in_seconds": 300,
            "message": "OTP sent successfully.",
        }

    # Invalidate any prior active OTPs for this target
    prior_otps = db.scalars(
        select(RecoveryOTP).where(
            RecoveryOTP.target == target,
            RecoveryOTP.purpose == "password_reset",
            RecoveryOTP.is_used.is_(False),
            RecoveryOTP.invalidated.is_(False),
        )
    ).all()
    for prev in prior_otps:
        prev.invalidated = True

    code = f"{100000 + py_secrets.randbelow(900000)}"
    otp_rec = RecoveryOTP(
        user_id=user.id,
        channel=channel,
        target=target,
        otp_hash=hash_otp(code, target),
        purpose="password_reset",
        attempts_count=0,
        is_used=False,
        invalidated=False,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    )
    db.add(otp_rec)
    db.flush()

    if channel == "email":
        delivered, mode = send_email_otp(target, code, purpose="password_reset")
    else:
        delivered, mode = send_sms_otp(target, code, purpose="password_reset")

    if provider_configured and not delivered:
        otp_rec.invalidated = True
        db.commit()
        raise HTTPException(
            status_code=502,
            detail="Failed to deliver recovery OTP via provider. Please try again shortly.",
        )

    log_audit(db, user_id=user.id, action=f"user.recovery_otp_sent.{channel}", entity_type="user", entity_id=user.id)
    db.commit()

    resp = {
        "sent": True,
        "channel": channel,
        "provider_configured": provider_configured,
        "delivery_mode": mode,
        "cooldown_seconds": 60,
        "expires_in_seconds": 300,
        "message": "OTP sent successfully.",
    }
    return resp


def _verify_recovery_otp_core(
    *,
    db: Session,
    identifier: str,
    channel: str,
    country_code: str,
    otp_code: str,
) -> dict:
    target, user = _resolve_recovery_target(db, identifier, channel, country_code)
    rec = db.scalar(
        select(RecoveryOTP)
        .where(
            RecoveryOTP.target == target,
            RecoveryOTP.purpose == "password_reset",
            RecoveryOTP.is_used.is_(False),
            RecoveryOTP.invalidated.is_(False),
        )
        .order_by(RecoveryOTP.created_at.desc())
    )
    if not rec:
        raise HTTPException(status_code=400, detail="No active OTP found. Please request a new OTP.")

    exp = rec.expires_at if rec.expires_at.tzinfo else rec.expires_at.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        rec.invalidated = True
        db.commit()
        raise HTTPException(status_code=400, detail="OTP expired. Please request a new OTP.")

    if rec.attempts_count >= 5:
        rec.invalidated = True
        db.commit()
        raise HTTPException(status_code=429, detail="Maximum OTP attempts exceeded. Please request a new OTP.")

    if not verify_otp_hash(otp_code.strip(), target, rec.otp_hash):
        rec.attempts_count += 1
        if rec.attempts_count >= 5:
            rec.invalidated = True
        db.commit()
        remaining = max(0, 5 - rec.attempts_count)
        raise HTTPException(status_code=400, detail=f"Invalid OTP. Please try again. ({remaining} attempt(s) remaining)")

    if not user:
        raise HTTPException(status_code=400, detail="Account unavailable for password reset.")

    rec.is_used = True
    reset_token = jwt.encode(
        {
            "sub": str(user.id),
            "purpose": "password_reset",
            "otp_id": rec.id,
            "exp": int((datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp()),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    db.commit()
    return {"verified": True, "reset_token": reset_token}


@router.post("/forgot-password/send-otp", dependencies=[Depends(rate_limit(8, 60))])
def send_recovery_otp(payload: RecoveryOtpSendRequest, db: Session = Depends(get_db)):
    return _send_recovery_otp_core(
        db=db,
        identifier=payload.identifier,
        channel=payload.channel,
        country_code=payload.country_code,
    )


@router.post("/forgot-password/verify-otp", dependencies=[Depends(rate_limit(15, 60))])
def verify_recovery_otp(payload: RecoveryOtpVerifyRequest, db: Session = Depends(get_db)):
    return _verify_recovery_otp_core(
        db=db,
        identifier=payload.identifier,
        channel=payload.channel,
        country_code=payload.country_code,
        otp_code=payload.otp_code,
    )


@router.post("/forgot-password/reset-password")
def reset_password_via_recovery(payload: MobilePasswordResetConfirm, db: Session = Depends(get_db)):
    if payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords do not match.")
    pw_ok, pw_err = validate_password_strength(payload.new_password)
    if not pw_ok:
        raise HTTPException(status_code=400, detail=pw_err)
    try:
        decoded = decode_token(payload.reset_token)
        if decoded.get("purpose") not in {"password_reset", "mobile_password_reset"}:
            raise HTTPException(status_code=400, detail="Invalid reset token.")
        user_id = int(decoded["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(status_code=400, detail="Invalid or expired password reset session.")

    user = db.get(User, user_id)
    if not user or user.deleted_at is not None:
        raise HTTPException(status_code=404, detail="User not found.")

    user.password_hash = hash_password(payload.new_password)
    active_sessions = db.scalars(
        select(UserSession).where(UserSession.user_id == user.id, UserSession.is_revoked.is_(False))
    ).all()
    for sess in active_sessions:
        sess.is_revoked = True

    log_audit(db, user_id=user.id, action="user.password_reset", entity_type="user", entity_id=user.id)
    db.commit()
    return {"message": "Your password has been reset successfully. Please log in using your new password."}


@router.post("/forgot-password/otp/send", dependencies=[Depends(rate_limit(8, 60))])
def send_forgot_password_otp(payload: MobileOtpSendRequest, db: Session = Depends(get_db)):
    return _send_recovery_otp_core(
        db=db,
        identifier=payload.phone,
        channel="sms",
        country_code=payload.country_code,
    )


@router.post("/forgot-password/otp/verify", dependencies=[Depends(rate_limit(15, 60))])
def verify_forgot_password_otp(payload: MobileOtpVerifyRequest, db: Session = Depends(get_db)):
    return _verify_recovery_otp_core(
        db=db,
        identifier=payload.phone,
        channel="sms",
        country_code=payload.country_code,
        otp_code=payload.otp_code,
    )


@router.post("/forgot-password/reset")
def reset_password_via_mobile_otp(payload: MobilePasswordResetConfirm, db: Session = Depends(get_db)):
    return reset_password_via_recovery(payload, db)
