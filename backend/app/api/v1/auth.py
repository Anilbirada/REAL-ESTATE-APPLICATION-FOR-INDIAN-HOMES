"""Session, Profile, and Retired Legacy Auth endpoints (/api/v1/auth/*).

All user authentication is OTP-only via /api/v1/otp/send, /api/v1/otp/verify, /api/v1/otp/resend.
Legacy email/password login, password registration, and password reset endpoints return 410 Gone.
"""

from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
import jwt
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import (
    ACCESS_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    get_current_user,
    rate_limit,
    verify_csrf_if_cookie_auth,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    is_valid_indian_mobile,
    mask_phone,
    normalize_email,
    normalize_phone,
    phone_lookup_variants,
    validate_password_strength,
    verify_password,
)
from app.db.session import get_db
from app.models.actors import Agent, Builder, Buyer, Owner, Tenant
from app.models.users import Role, User, UserProfile, UserSession
from app.otp.engine import OtpEngine
from app.otp.sessions import (
    clear_auth_cookies,
    create_user_session,
    revoke_all_user_sessions,
    serialize_user,
    set_auth_cookies,
)
from app.schemas.schemas import (
    PasswordLoginRequest,
    PasswordRegisterRequest,
    ProfileUpdate,
    RefreshTokenRequest,
)
from app.services.audit import log_audit, send_notification
from app.sms.provider_factory import is_sms_provider_configured

PUBLIC_REGISTRATION_ROLES = {"buyer", "owner", "agent", "builder", "tenant", "advertiser"}

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _client_ip(request: Request) -> Optional[str]:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return request.client.host if request.client else None


def _retired_password_response() -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_410_GONE,
        content={
            "detail": "Password-based authentication has been retired. Please sign in using your mobile number and 6-digit OTP.",
            "code": "PASSWORD_AUTH_DISABLED",
        },
    )


@router.post("/refresh")
def refresh_token(
    request: Request,
    response: Response,
    payload: Optional[RefreshTokenRequest] = None,
    db: Session = Depends(get_db),
):
    """Rotate refresh token and issue a fresh short-lived access token.

    Supports both HttpOnly refresh cookie (with CSRF check) and JSON body refresh_token.
    Implements reuse detection: reusing an already-rotated token outside the grace window
    revokes the entire session.
    """
    cookie_token = request.cookies.get(REFRESH_COOKIE_NAME)
    body_token = payload.refresh_token if payload and payload.refresh_token else None
    raw_token = body_token or cookie_token
    from_cookie = bool(cookie_token and not body_token)

    if from_cookie:
        verify_csrf_if_cookie_auth(request, from_cookie=True)

    if not raw_token:
        clear_auth_cookies(response)
        return JSONResponse(
            status_code=401,
            content={"detail": "Refresh token missing.", "code": "SESSION_EXPIRED"},
        )

    try:
        decoded = decode_token(raw_token)
        if decoded.get("type") != "refresh":
            raise ValueError("Invalid token type")
        jti = decoded["jti"]
        user_id = int(decoded["sub"])
    except jwt.ExpiredSignatureError:
        clear_auth_cookies(response)
        return JSONResponse(
            status_code=401,
            content={"detail": "Session expired. Please log in again.", "code": "SESSION_EXPIRED"},
        )
    except (jwt.PyJWTError, ValueError, KeyError):
        clear_auth_cookies(response)
        return JSONResponse(
            status_code=401,
            content={"detail": "Invalid refresh token.", "code": "SESSION_EXPIRED"},
        )

    now = datetime.now(timezone.utc)
    session = db.scalar(select(UserSession).where(UserSession.refresh_jti == jti))

    if not session:
        # Check if this is a replay of an already-rotated token (prev_refresh_jti)
        prior_session = db.scalar(select(UserSession).where(UserSession.prev_refresh_jti == jti))
        if prior_session:
            within_grace = (
                prior_session.rotated_at is not None
                and (now - _as_utc(prior_session.rotated_at)).total_seconds() <= settings.REFRESH_REUSE_GRACE_SECONDS
                and not prior_session.is_revoked
            )
            if not within_grace:
                # Token reuse outside grace window => revoke session immediately
                prior_session.is_revoked = True
                prior_session.revoked_at = now
                OtpEngine.log_auth_event(
                    db,
                    event_type="session.refresh_reuse_detected",
                    status="blocked",
                    user_id=prior_session.user_id,
                    ip_address=_client_ip(request),
                    user_agent=request.headers.get("user-agent"),
                )
                db.commit()
                clear_auth_cookies(response)
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Session revoked due to token reuse. Please log in again.", "code": "SESSION_REVOKED"},
                )
            session = prior_session
        else:
            clear_auth_cookies(response)
            return JSONResponse(
                status_code=401,
                content={"detail": "Session revoked or not found.", "code": "SESSION_REVOKED"},
            )

    if session.is_revoked or _as_utc(session.expires_at) < now:
        clear_auth_cookies(response)
        return JSONResponse(
            status_code=401,
            content={"detail": "Session expired or revoked.", "code": "SESSION_REVOKED"},
        )
    if session.absolute_expires_at and _as_utc(session.absolute_expires_at) < now:
        session.is_revoked = True
        session.revoked_at = now
        db.commit()
        clear_auth_cookies(response)
        return JSONResponse(
            status_code=401,
            content={"detail": "Maximum session lifetime reached. Please log in again.", "code": "SESSION_EXPIRED"},
        )

    user = db.get(User, user_id)
    if not user or user.deleted_at is not None or user.is_suspended or not user.is_active:
        session.is_revoked = True
        session.revoked_at = now
        db.commit()
        clear_auth_cookies(response)
        return JSONResponse(
            status_code=403,
            content={"detail": "Account unavailable.", "code": "ACCOUNT_SUSPENDED"},
        )

    role_name = user.role.name if user.role else "buyer"
    auth_ts = int(_as_utc(session.auth_time).timestamp()) if session.auth_time else int(now.timestamp())
    new_access = create_access_token(
        str(user.id),
        role_name,
        session_id=session.session_id,
        auth_time=auth_ts,
    )
    new_refresh = create_refresh_token(str(user.id), role_name, session_id=session.session_id)
    new_r = decode_token(new_refresh)

    session.prev_refresh_jti = session.refresh_jti
    session.refresh_jti = new_r["jti"]
    session.rotated_at = now
    session.last_used_at = now
    session.expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    db.commit()

    set_auth_cookies(response, access_token=new_access, refresh_token=new_refresh)
    return {
        "authenticated": True,
        "access_token": new_access,
        "refresh_token": new_refresh,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": serialize_user(user),
    }


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    payload: Optional[RefreshTokenRequest] = None,
    db: Session = Depends(get_db),
):
    """Revoke the current session and clear auth cookies. Succeeds even if access token expired."""
    now = datetime.now(timezone.utc)
    revoked_user_id: Optional[int] = None

    # 1. Try revoking via refresh token (body or cookie)
    refresh_raw = (payload.refresh_token if payload and payload.refresh_token else None) or request.cookies.get(REFRESH_COOKIE_NAME)
    if refresh_raw:
        try:
            decoded = decode_token(refresh_raw)
            jti = decoded.get("jti")
            sid = decoded.get("sid")
            sess = None
            if sid:
                sess = db.scalar(select(UserSession).where(UserSession.session_id == sid))
            if not sess and jti:
                sess = db.scalar(select(UserSession).where(UserSession.refresh_jti == jti))
            if sess:
                sess.is_revoked = True
                sess.revoked_at = now
                revoked_user_id = sess.user_id
        except jwt.PyJWTError:
            pass

    # 2. Also try revoking via access token (Bearer or cookie)
    auth_hdr = request.headers.get("authorization") or ""
    access_raw = auth_hdr[7:].strip() if auth_hdr.lower().startswith("bearer ") else request.cookies.get(ACCESS_COOKIE_NAME)
    if access_raw:
        try:
            decoded = decode_token(access_raw)
            sid = decoded.get("sid")
            if sid:
                sess = db.scalar(select(UserSession).where(UserSession.session_id == sid))
                if sess:
                    sess.is_revoked = True
                    sess.revoked_at = now
                    revoked_user_id = sess.user_id
            elif decoded.get("sub") and revoked_user_id is None:
                revoked_user_id = int(decoded["sub"])
        except (jwt.PyJWTError, ValueError):
            pass

    clear_auth_cookies(response)
    if revoked_user_id:
        log_audit(
            db,
            user_id=revoked_user_id,
            action="user.logout",
            entity_type="user",
            entity_id=revoked_user_id,
            ip_address=_client_ip(request),
        )
        OtpEngine.log_auth_event(
            db,
            event_type="session.logout",
            status="success",
            user_id=revoked_user_id,
            ip_address=_client_ip(request),
            user_agent=request.headers.get("user-agent"),
        )
    db.commit()
    return {"message": "Logged out successfully."}


@router.post("/logout-all")
def logout_all(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke all active sessions for the current user across all devices."""
    count = revoke_all_user_sessions(db, user_id=current_user.id)
    clear_auth_cookies(response)
    log_audit(
        db,
        user_id=current_user.id,
        action="user.logout_all",
        entity_type="user",
        entity_id=current_user.id,
        details=f"Revoked {count} active session(s)",
        ip_address=_client_ip(request),
    )
    OtpEngine.log_auth_event(
        db,
        event_type="session.logout_all",
        status="success",
        user_id=current_user.id,
        normalized_mobile=current_user.normalized_mobile,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        details={"revoked_sessions": count},
    )
    db.commit()
    return {"message": "Logged out from all devices.", "revoked_sessions": count}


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
def update_me(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.phone is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Mobile number cannot be changed directly. Please use the OTP-verified mobile number change flow.",
        )

    if payload.full_name:
        current_user.full_name = payload.full_name.strip()

    if payload.email is not None:
        norm_email = normalize_email(str(payload.email))
        dup = db.scalar(
            select(User).where(
                (func.lower(func.trim(User.email)) == norm_email) | (User.normalized_email == norm_email),
                User.id != current_user.id,
                User.deleted_at.is_(None),
            )
        )
        if dup:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This email address is already in use.")
        if norm_email != current_user.normalized_email:
            current_user.email = norm_email
            current_user.normalized_email = norm_email
            current_user.email_verified = False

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


def _auth_mode() -> str:
    mode = (settings.AUTH_MODE or "otp").strip().lower()
    return "password" if mode == "password" else "otp"


@router.get("/mode")
def get_auth_mode():
    """Public auth mode discovery so frontend adapts automatically without rebuilds."""
    return {
        "auth_mode": _auth_mode(),
        "sms_configured": is_sms_provider_configured(),
    }


@router.post("/register", dependencies=[Depends(rate_limit(20, 60))])
def register_with_password(
    request: Request,
    response: Response,
    raw_body: dict[str, Any] = Body(default_factory=dict),
    db: Session = Depends(get_db),
):
    """Temporary free Mobile + Password registration (active ONLY when AUTH_MODE=password)."""
    if _auth_mode() != "password":
        return _retired_password_response()

    try:
        payload = PasswordRegisterRequest.model_validate(raw_body)
    except ValidationError as exc:
        msg = "; ".join(e.get("msg", "Invalid field") for e in exc.errors())
        raise HTTPException(status_code=400, detail=msg)

    if not payload.terms_accepted:
        raise HTTPException(status_code=400, detail="Please accept the Terms and Conditions and Privacy Policy.")
    if payload.confirm_password is not None and payload.password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Password and Confirm Password do not match.")

    pw_ok, pw_err = validate_password_strength(payload.password)
    if not pw_ok:
        raise HTTPException(status_code=400, detail=pw_err)

    role_name = (payload.role or "buyer").lower().strip()
    if role_name not in PUBLIC_REGISTRATION_ROLES:
        raise HTTPException(
            status_code=400,
            detail=f"Public registration only supports customer roles: {', '.join(sorted(PUBLIC_REGISTRATION_ROLES))}.",
        )

    if not is_valid_indian_mobile(payload.mobile, payload.country_code):
        raise HTTPException(status_code=400, detail="Please enter a valid 10-digit Indian mobile number (+91).")
    norm_mobile = normalize_phone(payload.mobile, "+91")
    if not norm_mobile:
        raise HTTPException(status_code=400, detail="Please enter a valid mobile number.")

    variants = phone_lookup_variants(norm_mobile)
    if db.scalar(select(User).where((User.normalized_mobile == norm_mobile) | User.phone.in_(variants), User.deleted_at.is_(None))):
        raise HTTPException(status_code=409, detail="An account already exists with this mobile number. Please log in instead.")

    norm_email = normalize_email(str(payload.email)) if payload.email else None
    if norm_email:
        if db.scalar(
            select(User).where(
                (func.lower(func.trim(User.email)) == norm_email) | (User.normalized_email == norm_email),
                User.deleted_at.is_(None),
            )
        ):
            raise HTTPException(status_code=409, detail="This email address is already registered.")

    role = db.scalar(select(Role).where(Role.name == role_name))
    if not role:
        role = Role(name=role_name, display_name=role_name.replace("_", " ").title())
        db.add(role)
        db.flush()

    now = datetime.now(timezone.utc)
    ip_addr = _client_ip(request)
    user = User(
        email=norm_email,
        normalized_email=norm_email,
        full_name=payload.full_name.strip(),
        phone=norm_mobile,
        normalized_mobile=norm_mobile,
        password_hash=hash_password(payload.password),
        role_id=role.id,
        is_active=True,
        is_verified=True,
        email_verified=False,
        mobile_verified=False,
        account_status="active",
        terms_version=(payload.terms_version or "2026.1")[:30],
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
            message=f"Hello {user.full_name}, your {role.display_name} account is active.",
            action_url="/dashboard",
        )
        log_audit(
            db,
            user_id=user.id,
            action="user.password_register",
            entity_type="user",
            entity_id=user.id,
            details=f"Registered via temporary password mode as {role.name}",
            ip_address=ip_addr,
        )
        session_bundle = create_user_session(db, user=user, request=request, response=response)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account already exists with these details.")

    return {
        "authenticated": True,
        "is_new_user": True,
        "user": serialize_user(user),
        "access_token": session_bundle["access_token"],
        "refresh_token": session_bundle["refresh_token"],
        "token_type": "bearer",
        "expires_in": session_bundle["expires_in"],
        "redirect_to": "/dashboard",
        "message": "Account created successfully! Welcome to Indian Homes Properties.",
    }


@router.post("/login", dependencies=[Depends(rate_limit(20, 60))])
def login_with_password(
    request: Request,
    response: Response,
    raw_body: dict[str, Any] = Body(default_factory=dict),
    db: Session = Depends(get_db),
):
    """Temporary free Mobile + Password login (active ONLY when AUTH_MODE=password)."""
    if _auth_mode() != "password":
        return _retired_password_response()

    try:
        payload = PasswordLoginRequest.model_validate(raw_body)
    except ValidationError as exc:
        msg = "; ".join(e.get("msg", "Invalid field") for e in exc.errors())
        raise HTTPException(status_code=400, detail=msg)

    if not is_valid_indian_mobile(payload.mobile, payload.country_code):
        raise HTTPException(status_code=400, detail="Please enter a valid 10-digit Indian mobile number (+91).")
    norm_mobile = normalize_phone(payload.mobile, "+91")
    if not norm_mobile:
        raise HTTPException(status_code=400, detail="Please enter a valid mobile number.")

    variants = phone_lookup_variants(norm_mobile)
    user = db.scalar(
        select(User).where((User.normalized_mobile == norm_mobile) | User.phone.in_(variants), User.deleted_at.is_(None))
    )
    ip_addr = _client_ip(request)
    if not user or not user.password_hash or not verify_password(payload.password, user.password_hash):
        OtpEngine.log_auth_event(
            db,
            event_type="user.password_login_failed",
            status="failure",
            user_id=user.id if user else None,
            normalized_mobile=norm_mobile,
            ip_address=ip_addr,
            user_agent=request.headers.get("user-agent"),
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid mobile number or password.")

    if settings.is_production and user.is_demo:
        raise HTTPException(status_code=403, detail="Demo accounts are disabled in production.")
    if user.is_suspended or not user.is_active or user.account_status == "suspended":
        raise HTTPException(status_code=403, detail="Your account is suspended or inactive.")

    user.last_login_at = datetime.now(timezone.utc)
    log_audit(
        db,
        user_id=user.id,
        action="user.password_login",
        entity_type="user",
        entity_id=user.id,
        details=f"Logged in via temporary password mode ({mask_phone(norm_mobile)})",
        ip_address=ip_addr,
    )
    session_bundle = create_user_session(db, user=user, request=request, response=response)
    db.commit()

    return {
        "authenticated": True,
        "is_new_user": False,
        "user": serialize_user(user),
        "access_token": session_bundle["access_token"],
        "refresh_token": session_bundle["refresh_token"],
        "token_type": "bearer",
        "expires_in": session_bundle["expires_in"],
        "redirect_to": "/dashboard",
        "message": "Login successful. Welcome back to Indian Homes Properties!",
    }


# --- Retired Password Authentication Endpoints (410 Gone) ---
@router.api_route("/login/verify-otp", methods=["POST"])
@router.api_route("/login/resend-otp", methods=["POST"])
@router.api_route("/register/initiate", methods=["POST"])
@router.api_route("/register/verify-email", methods=["POST"])
@router.api_route("/register/verify-mobile", methods=["POST"])
@router.api_route("/register/resend-otp", methods=["POST"])
@router.api_route("/register/update-contact", methods=["POST"])
@router.api_route("/otp-login/send", methods=["POST"])
@router.api_route("/otp-login/verify", methods=["POST"])
@router.api_route("/password-reset/request", methods=["POST"])
@router.api_route("/password-reset/confirm", methods=["POST"])
@router.api_route("/forgot-password/methods", methods=["GET"])
@router.api_route("/forgot-password/send-otp", methods=["POST"])
@router.api_route("/forgot-password/verify-otp", methods=["POST"])
@router.api_route("/forgot-password/reset-password", methods=["POST"])
@router.api_route("/forgot-password/otp/send", methods=["POST"])
@router.api_route("/forgot-password/otp/verify", methods=["POST"])
@router.api_route("/forgot-password/reset", methods=["POST"])
def retired_password_endpoint():
    return _retired_password_response()
