from collections import defaultdict
import time
from typing import Callable, Optional
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.core.security import decode_token
from app.models.users import User

bearer_scheme = HTTPBearer(auto_error=False)

# Role constants
ROLE_SUPER_ADMIN = "super_admin"
ROLE_ADMIN = "admin"
ROLE_PROPERTY_MANAGER = "property_manager"
ROLE_SALES_MANAGER = "sales_manager"
ROLE_AGENT = "agent"
ROLE_BUILDER = "builder"
ROLE_OWNER = "owner"
ROLE_BUYER = "buyer"
ROLE_TENANT = "tenant"

ADMIN_ROLES = {ROLE_SUPER_ADMIN, ROLE_ADMIN}
STAFF_ROLES = {ROLE_SUPER_ADMIN, ROLE_ADMIN, ROLE_PROPERTY_MANAGER, ROLE_SALES_MANAGER}
LISTING_MANAGER_ROLES = {ROLE_SUPER_ADMIN, ROLE_ADMIN, ROLE_PROPERTY_MANAGER, ROLE_AGENT, ROLE_BUILDER, ROLE_OWNER}
CRM_ROLES = {ROLE_SUPER_ADMIN, ROLE_ADMIN, ROLE_SALES_MANAGER, ROLE_AGENT}

# Simple sliding-window in-memory rate limiter (Redis-compatible fallback)
_rate_buckets: dict[str, list[float]] = defaultdict(list)


def rate_limit(max_requests: int = 60, window_seconds: int = 60):
    def _limiter(request: Request):
        client_ip = request.client.host if request.client else "unknown"
        key = f"{client_ip}:{request.url.path}"
        now = time.time()
        window_start = now - window_seconds
        bucket = [ts for ts in _rate_buckets[key] if ts > window_start]
        if len(bucket) >= max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please try again shortly.",
            )
        bucket.append(now)
        _rate_buckets[key] = bucket

    return _limiter


def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if not credentials:
        return None
    try:
        payload = decode_token(credentials.credentials)
        if payload.get("type") != "access":
            return None
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        return None
    user = db.get(User, user_id)
    if not user or not user.is_active or user.is_suspended or user.deleted_at is not None:
        return None
    return user


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_token(credentials.credentials)
        if payload.get("type") != "access":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
        user_id = int(payload["sub"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token")

    user = db.get(User, user_id)
    if not user or user.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    if user.is_suspended or not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is suspended or inactive")
    return user


def require_roles(*allowed_roles: str) -> Callable:
    def _checker(current_user: User = Depends(get_current_user)) -> User:
        role_name = current_user.role.name if current_user.role else ""
        if role_name not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {', '.join(allowed_roles)}",
            )
        return current_user

    return _checker
