"""OTP-Only Authentication & SMS Webhook API routes (/api/v1/otp/* and /api/v1/sms/*)."""

from datetime import datetime, timedelta, timezone
import hmac
import json
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user_optional, rate_limit, verify_csrf_if_cookie_auth, ACCESS_COOKIE_NAME
from app.core.security import (
    decode_token,
    is_valid_indian_mobile,
    mask_phone,
    normalize_email,
    normalize_phone,
    phone_lookup_variants,
)
from app.db.session import get_db
from app.models.actors import Agent, Builder, Buyer, Owner, Tenant
from app.models.users import Role, User, UserProfile
from app.otp.engine import OtpEngine
from app.otp.exceptions import OtpEngineError
from app.otp.sessions import create_user_session, revoke_other_sessions, serialize_user
from app.schemas.schemas import OtpResendRequest, OtpSendRequest, OtpSendResponse, OtpVerifyRequest
from app.services.audit import log_audit, send_notification
from app.sms.sms_service import SmsService

router = APIRouter(tags=["OTP Authentication"])

# Public self-registration roles (admin and super_admin are strictly forbidden here)
PUBLIC_REGISTRATION_ROLES = {"buyer", "owner", "agent", "builder", "tenant", "advertiser"}


def _error_response(status_code: int, code: str, detail: str, extra: Optional[dict[str, Any]] = None) -> JSONResponse:
    body: dict[str, Any] = {"detail": detail, "code": code}
    if extra:
        body.update(extra)
    return JSONResponse(status_code=status_code, content=body)


def _find_user_by_mobile(db: Session, norm_mobile: str) -> Optional[User]:
    variants = phone_lookup_variants(norm_mobile)
    return db.scalar(
        select(User).where(
            (User.normalized_mobile == norm_mobile) | User.phone.in_(variants),
            User.deleted_at.is_(None),
        )
    )


def _client_ip(request: Request) -> Optional[str]:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return request.client.host if request.client else None


def _require_recent_auth(request: Request, current_user: Optional[User]) -> tuple[User, Optional[str]]:
    """Require an authenticated session with recent OTP verification for sensitive actions."""
    if not current_user:
        raise OtpEngineError(
            status_code=401,
            code="AUTH_REQUIRED",
            detail="Please sign in to change your mobile number.",
        )
    # Enforce CSRF if authenticated via cookie
    has_bearer = bool(request.headers.get("authorization"))
    if not has_bearer and request.cookies.get(ACCESS_COOKIE_NAME):
        verify_csrf_if_cookie_auth(request, from_cookie=True)

    token = None
    auth_hdr = request.headers.get("authorization") or ""
    if auth_hdr.lower().startswith("bearer "):
        token = auth_hdr[7:].strip()
    elif request.cookies.get(ACCESS_COOKIE_NAME):
        token = request.cookies.get(ACCESS_COOKIE_NAME)

    sid = None
    if token:
        try:
            payload = decode_token(token)
            sid = payload.get("sid")
            auth_time = payload.get("auth_time") or payload.get("iat")
            if auth_time:
                age = datetime.now(timezone.utc).timestamp() - float(auth_time)
                if age > settings.RECENT_AUTH_MINUTES * 60:
                    raise OtpEngineError(
                        status_code=403,
                        code="REAUTH_REQUIRED",
                        detail="For your security, please log in again before changing your mobile number.",
                    )
        except OtpEngineError:
            raise
        except Exception:
            pass
    return current_user, sid


@router.post("/otp/send", response_model=OtpSendResponse, dependencies=[Depends(rate_limit(30, 60))])
def send_otp(
    payload: OtpSendRequest,
    request: Request,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Send a 6-digit SMS OTP for login, new customer registration, or mobile number change."""
    if not is_valid_indian_mobile(payload.mobile, payload.country_code):
        return _error_response(
            400,
            "INVALID_MOBILE",
            "Please enter a valid 10-digit Indian mobile number (+91).",
        )
    norm_mobile = normalize_phone(payload.mobile, "+91")
    if not norm_mobile:
        return _error_response(400, "INVALID_MOBILE", "Please enter a valid 10-digit Indian mobile number (+91).")

    engine = OtpEngine()
    ip_addr = _client_ip(request)
    user_agent = request.headers.get("user-agent")
    existing_user = _find_user_by_mobile(db, norm_mobile)

    challenge_user_id: Optional[int] = None
    challenge_payload: Optional[dict[str, Any]] = None

    if payload.purpose == "login":
        if not existing_user:
            engine.log_auth_event(
                db,
                event_type="otp.login_account_not_found",
                status="failure",
                normalized_mobile=norm_mobile,
                ip_address=ip_addr,
                user_agent=user_agent,
            )
            db.commit()
            return _error_response(
                404,
                "ACCOUNT_NOT_FOUND",
                "No account is registered with this mobile number. Please create a free account.",
            )
        if settings.is_production and existing_user.is_demo:
            return _error_response(
                403,
                "ACCOUNT_SUSPENDED",
                "Demo accounts are disabled in production. Please use your own mobile number.",
            )
        if existing_user.is_suspended or not existing_user.is_active or existing_user.account_status == "suspended":
            return _error_response(
                403,
                "ACCOUNT_SUSPENDED",
                "Your account is suspended or inactive. Please contact support.",
            )
        if not existing_user.mobile_verified:
            engine.log_auth_event(
                db,
                event_type="otp.login_unverified_legacy_mobile",
                status="blocked",
                user_id=existing_user.id,
                normalized_mobile=norm_mobile,
                ip_address=ip_addr,
                user_agent=user_agent,
            )
            db.commit()
            return _error_response(
                403,
                "ACCOUNT_RECOVERY_REQUIRED",
                "This legacy account does not have a verified mobile number yet. Please contact support for verified account recovery.",
            )
        challenge_user_id = existing_user.id

    elif payload.purpose == "register":
        if existing_user:
            return _error_response(
                409,
                "ACCOUNT_EXISTS",
                "An account already exists with this mobile number. Please log in instead.",
            )
        full_name = (payload.full_name or "").strip()
        if len(full_name) < 2:
            return _error_response(400, "VALIDATION_ERROR", "Please enter your full name (at least 2 characters).")
        if not payload.terms_accepted:
            return _error_response(
                400,
                "TERMS_REQUIRED",
                "Please accept the Terms and Conditions and Privacy Policy to register.",
            )
        role_name = (payload.role or "buyer").lower().strip()
        if role_name not in PUBLIC_REGISTRATION_ROLES:
            return _error_response(
                400,
                "VALIDATION_ERROR",
                f"Public registration only supports customer roles: {', '.join(sorted(PUBLIC_REGISTRATION_ROLES))}.",
            )
        norm_email = normalize_email(str(payload.email)) if payload.email else None
        if norm_email:
            email_dup = db.scalar(
                select(User).where(
                    (func.lower(func.trim(User.email)) == norm_email) | (User.normalized_email == norm_email),
                    User.deleted_at.is_(None),
                )
            )
            if email_dup:
                return _error_response(
                    409,
                    "EMAIL_IN_USE",
                    "This email address is already associated with another account.",
                )
        challenge_payload = {
            "full_name": full_name,
            "email": norm_email,
            "role": role_name,
            "terms_accepted": True,
            "terms_version": (payload.terms_version or "2026.1")[:30],
        }

    elif payload.purpose == "change_mobile":
        authed_user, current_sid = _require_recent_auth(request, current_user)
        if existing_user and existing_user.id != authed_user.id:
            return _error_response(
                409,
                "MOBILE_IN_USE",
                "This mobile number is already registered to another account.",
            )
        if authed_user.normalized_mobile == norm_mobile:
            return _error_response(
                400,
                "VALIDATION_ERROR",
                "The new mobile number must be different from your current mobile number.",
            )
        challenge_user_id = authed_user.id
        challenge_payload = {"keep_session_id": current_sid}

    result = engine.create_and_send(
        db,
        normalized_mobile=norm_mobile,
        purpose=payload.purpose,
        user_id=challenge_user_id,
        ip_address=ip_addr,
        user_agent=user_agent,
        payload=challenge_payload,
    )
    return OtpSendResponse(**result)


@router.post("/otp/resend", response_model=OtpSendResponse, dependencies=[Depends(rate_limit(20, 60))])
def resend_otp(
    payload: OtpResendRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """Resend an OTP for an existing challenge subject to 60-second cooldown and max resend limits."""
    engine = OtpEngine()
    result = engine.resend(
        db,
        request_id=payload.request_id,
        ip_address=_client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    return OtpSendResponse(**result)


@router.post("/otp/verify", dependencies=[Depends(rate_limit(30, 60))])
def verify_otp(
    payload: OtpVerifyRequest,
    request: Request,
    response: Response,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Atomically verify OTP and complete login, registration, or mobile number change."""
    engine = OtpEngine()
    ip_addr = _client_ip(request)
    user_agent = request.headers.get("user-agent")

    challenge = engine.verify(
        db,
        request_id=payload.request_id,
        otp_code=payload.otp,
        ip_address=ip_addr,
        user_agent=user_agent,
    )

    now = datetime.now(timezone.utc)
    ctx: dict[str, Any] = {}
    if challenge.payload_json:
        try:
            ctx = json.loads(challenge.payload_json)
        except Exception:
            ctx = {}

    if challenge.purpose == "register":
        # Double-check duplicate mobile inside the transaction before creating account
        existing = _find_user_by_mobile(db, challenge.normalized_mobile)
        if existing:
            db.commit()
            return _error_response(
                409,
                "ACCOUNT_EXISTS",
                "An account already exists with this mobile number. Please log in instead.",
            )

        role_name = str(ctx.get("role") or "buyer").lower().strip()
        if role_name not in PUBLIC_REGISTRATION_ROLES:
            role_name = "buyer"

        role = db.scalar(select(Role).where(Role.name == role_name))
        if not role:
            role = Role(name=role_name, display_name=role_name.replace("_", " ").title())
            db.add(role)
            db.flush()

        norm_email = ctx.get("email")
        user = User(
            email=norm_email,
            normalized_email=norm_email,
            full_name=str(ctx.get("full_name") or "Customer").strip(),
            phone=challenge.normalized_mobile,
            normalized_mobile=challenge.normalized_mobile,
            password_hash=None,  # OTP-only account; no password required
            role_id=role.id,
            is_active=True,
            is_verified=True,
            email_verified=False,
            mobile_verified=True,
            account_status="active",
            terms_version=str(ctx.get("terms_version") or "2026.1"),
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

            challenge.user_id = user.id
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
                action="user.otp_register",
                entity_type="user",
                entity_id=user.id,
                details=f"Registered via mobile OTP as {role.name}",
                ip_address=ip_addr,
            )
            session_bundle = create_user_session(db, user=user, request=request, response=response)
            db.commit()
        except IntegrityError:
            db.rollback()
            return _error_response(
                409,
                "ACCOUNT_EXISTS",
                "An account already exists with these details. Please log in instead.",
            )

        return {
            "authenticated": True,
            "purpose": "register",
            "is_new_user": True,
            "user": serialize_user(user),
            "access_token": session_bundle["access_token"],
            "refresh_token": session_bundle["refresh_token"],
            "token_type": "bearer",
            "expires_in": session_bundle["expires_in"],
            "redirect_to": "/dashboard",
            "message": "Your mobile number is verified and your account has been created!",
        }

    if challenge.purpose == "login":
        user = db.get(User, challenge.user_id) if challenge.user_id else _find_user_by_mobile(db, challenge.normalized_mobile)
        if not user or user.deleted_at is not None:
            db.commit()
            return _error_response(404, "ACCOUNT_NOT_FOUND", "Account not found.")
        if settings.is_production and user.is_demo:
            db.commit()
            return _error_response(403, "ACCOUNT_SUSPENDED", "Demo accounts are disabled in production.")
        if user.is_suspended or not user.is_active or user.account_status == "suspended":
            db.commit()
            return _error_response(403, "ACCOUNT_SUSPENDED", "Your account is suspended or inactive.")

        user.mobile_verified = True
        user.is_verified = True
        user.normalized_mobile = user.normalized_mobile or challenge.normalized_mobile
        user.last_login_at = now

        log_audit(
            db,
            user_id=user.id,
            action="user.otp_login",
            entity_type="user",
            entity_id=user.id,
            details=f"Logged in via mobile OTP ({mask_phone(challenge.normalized_mobile)})",
            ip_address=ip_addr,
        )
        session_bundle = create_user_session(db, user=user, request=request, response=response)
        db.commit()

        return {
            "authenticated": True,
            "purpose": "login",
            "is_new_user": False,
            "user": serialize_user(user),
            "access_token": session_bundle["access_token"],
            "refresh_token": session_bundle["refresh_token"],
            "token_type": "bearer",
            "expires_in": session_bundle["expires_in"],
            "redirect_to": "/dashboard",
            "message": "Login successful. Welcome back to Indian Homes Properties!",
        }

    if challenge.purpose == "change_mobile":
        if not current_user or current_user.id != challenge.user_id:
            db.commit()
            return _error_response(401, "AUTH_REQUIRED", "Authenticated session does not match mobile change request.")
        dup = _find_user_by_mobile(db, challenge.normalized_mobile)
        if dup and dup.id != current_user.id:
            db.commit()
            return _error_response(409, "MOBILE_IN_USE", "This mobile number is already registered to another account.")

        old_mobile_masked = mask_phone(current_user.phone)
        current_user.phone = challenge.normalized_mobile
        current_user.normalized_mobile = challenge.normalized_mobile
        current_user.mobile_verified = True
        current_user.is_verified = True

        # Revoke all OTHER sessions so stolen sessions cannot persist after mobile change
        keep_sid = ctx.get("keep_session_id")
        revoked_count = revoke_other_sessions(db, user_id=current_user.id, keep_session_id=keep_sid)

        log_audit(
            db,
            user_id=current_user.id,
            action="user.mobile_changed",
            entity_type="user",
            entity_id=current_user.id,
            details=f"Mobile changed from {old_mobile_masked} to {mask_phone(challenge.normalized_mobile)}; revoked {revoked_count} other session(s)",
            ip_address=ip_addr,
        )
        engine.log_auth_event(
            db,
            event_type="user.mobile_changed",
            status="success",
            user_id=current_user.id,
            normalized_mobile=challenge.normalized_mobile,
            ip_address=ip_addr,
            user_agent=user_agent,
            request_id=challenge.request_id,
            details={"revoked_other_sessions": revoked_count},
        )
        db.commit()
        return {
            "authenticated": True,
            "purpose": "change_mobile",
            "user": serialize_user(current_user),
            "message": "Your mobile number has been verified and updated successfully.",
        }

    return _error_response(400, "INVALID_PURPOSE", "Unsupported OTP purpose.")


@router.post("/sms/webhooks/{provider}")
async def sms_delivery_webhook(
    provider: str,
    request: Request,
    secret: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    """Receive SMS provider delivery report (DLR) callbacks and update sms_delivery_logs."""
    expected_secret = (settings.SMS_WEBHOOK_SECRET or "").strip()
    if expected_secret:
        provided = (request.headers.get("X-Webhook-Secret") or secret or "").strip()
        if not provided or not hmac.compare_digest(provided, expected_secret):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook signature.")

    try:
        payload = await request.json()
    except Exception:
        payload = {}

    sms_service = SmsService()
    callbacks_processed = 0
    items = payload if isinstance(payload, list) else [payload]
    for item in items:
        if isinstance(item, dict):
            cb = sms_service.handle_delivery_callback(db, provider_name=provider, payload=item)
            if cb:
                callbacks_processed += 1
    db.commit()
    return {"received": True, "processed": callbacks_processed}
