from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
import jwt

from app.db.session import get_db
from app.core.security import (
    hash_password,
    verify_password,
    normalize_email,
    normalize_phone,
    phone_lookup_variants,
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_secure_token,
)
from app.core.deps import get_current_user, rate_limit
from app.core.config import settings
from app.models.users import User, Role, UserProfile, UserSession
from app.models.actors import Agent, Owner, Buyer, Tenant, Builder
from app.schemas.schemas import (
    UserRegister,
    UserLogin,
    TokenResponse,
    UserOut,
    RefreshTokenRequest,
    PasswordResetRequest,
    PasswordResetConfirm,
    ProfileUpdate,
)
from app.services.audit import log_audit, send_notification

router = APIRouter(prefix="/auth", tags=["Authentication"])

PUBLIC_REGISTRATION_ROLES = {"buyer", "owner", "agent", "builder", "tenant", "advertiser"}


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
        is_suspended=user.is_suspended,
        is_demo=user.is_demo,
        created_at=user.created_at,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(rate_limit(20, 60))])
def register(payload: UserRegister, request: Request, db: Session = Depends(get_db)):
    role_name = payload.role.lower().strip()
    if role_name not in PUBLIC_REGISTRATION_ROLES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Public registration only supports roles: {', '.join(sorted(PUBLIC_REGISTRATION_ROLES))}",
        )

    norm_email = normalize_email(payload.email)
    norm_phone = normalize_phone(payload.phone)

    existing_email = db.scalar(select(User).where(func.lower(func.trim(User.email)) == norm_email))
    existing_phone = None
    if norm_phone:
        variants = phone_lookup_variants(norm_phone)
        existing_phone = db.scalar(select(User).where(User.phone.in_(variants)))

    if existing_email and existing_phone:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Both email and mobile number are already associated with an account.",
        )
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists. Please log in.",
        )
    if existing_phone:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This mobile number is already registered.",
        )

    role = db.scalar(select(Role).where(Role.name == role_name))
    if not role:
        role = Role(name=role_name, display_name=role_name.replace("_", " ").title())
        db.add(role)
        db.flush()

    user = User(
        email=norm_email,
        full_name=payload.full_name.strip(),
        phone=norm_phone,
        password_hash=hash_password(payload.password),
        role_id=role.id,
        email_verification_token=generate_secure_token(24),
        is_verified=False,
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

        access_token = create_access_token(str(user.id), role.name)
        refresh_token = create_refresh_token(str(user.id), role.name)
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

        send_notification(
            db,
            user_id=user.id,
            event_type="welcome",
            title="Welcome to INDIAN HOMES",
            message=f"Hello {user.full_name}, your {role.display_name} account is ready. Please verify your email.",
            action_url="/dashboard",
        )
        log_audit(
            db,
            user_id=user.id,
            action="user.register",
            entity_type="user",
            entity_id=user.id,
            details=f"Registered as {role.name}",
            ip_address=request.client.host if request.client else None,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address or mobile number already exists. Please log in.",
        )
    db.refresh(user)
    return TokenResponse(access_token=access_token, refresh_token=refresh_token, user=serialize_user(user))


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(rate_limit(30, 60))])
def login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    norm_email = normalize_email(payload.email)
    user = db.scalar(select(User).where(func.lower(func.trim(User.email)) == norm_email, User.deleted_at.is_(None)))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if user.is_suspended or not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your account is suspended or inactive")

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


@router.post("/otp/send", dependencies=[Depends(rate_limit(10, 60))])
def send_mobile_otp(phone: str, db: Session = Depends(get_db)):
    import random
    from app.models.marketplace import PhoneOTP

    cleaned = phone.strip()
    if len(cleaned) < 8:
        raise HTTPException(status_code=400, detail="Valid mobile number is required")
    code = f"{random.randint(100000, 999999)}"
    otp = PhoneOTP(
        phone=cleaned,
        otp_code=code,
        is_verified=False,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )
    db.add(otp)
    db.commit()
    resp = {"phone": cleaned, "message": "OTP sent successfully (valid for 10 minutes)."}
    if settings.APP_ENV != "production":
        resp["dev_otp_preview"] = code
    return resp


@router.post("/otp/verify")
def verify_mobile_otp(phone: str, otp_code: str, db: Session = Depends(get_db)):
    from app.models.marketplace import PhoneOTP

    cleaned = phone.strip()
    rec = db.scalar(
        select(PhoneOTP)
        .where(PhoneOTP.phone == cleaned, PhoneOTP.otp_code == otp_code.strip())
        .order_by(PhoneOTP.created_at.desc())
    )
    if not rec:
        raise HTTPException(status_code=400, detail="Invalid OTP code")
    exp = rec.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="OTP has expired")
    rec.is_verified = True
    db.commit()
    return {"verified": True, "phone": cleaned}
