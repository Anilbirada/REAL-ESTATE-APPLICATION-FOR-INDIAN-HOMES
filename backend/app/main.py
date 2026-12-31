import json
import os
import time
import uuid
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text, select, inspect as sa_inspect

from app.core.config import settings
from app.db.session import SessionLocal, get_db, Base, engine
import app.models  # noqa: F401 - register all SQLAlchemy models
from app.api.v1 import auth, otp, locations, properties, crm, bookings, rentals, documents, notifications, admin, ads, short_term_stays, promo_popups, enterprise, property_management, i18n, nri_advanced, executive_crm, nri_portals, homepage
from app.services.ttl_cache import cached_call
from app.api.v1.admin import get_public_site_config
from app.otp.exceptions import OtpEngineError
from app.sms.provider_factory import get_sms_provider_status
from app.services.esign_provider import get_esign_provider_status, get_estamp_provider_status

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="INDIAN HOMES — Enterprise Real Estate Management & Property Marketplace API",
    docs_url=None if settings.APP_ENV == "production" else "/docs",
    redoc_url=None if settings.APP_ENV == "production" else "/redoc",
)

app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _ensure_schema_columns() -> None:
    """Idempotently ensure columns from recent migrations exist on both SQLite and PostgreSQL."""
    is_pg = not settings.DATABASE_URL.startswith("sqlite")
    bool_false = "FALSE" if is_pg else "0"
    blob_type = "BYTEA" if is_pg else "BLOB"
    ts_type = "TIMESTAMPTZ" if is_pg else "DATETIME"

    required: dict[str, list[tuple[str, str]]] = {
        "users": [
            ("email_verified", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
            ("mobile_verified", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
            ("account_status", "VARCHAR(30) NOT NULL DEFAULT 'active'"),
            ("normalized_email", "VARCHAR(255)"),
            ("normalized_mobile", "VARCHAR(25)"),
        ],
        "user_profiles": [
            ("preferred_language", "VARCHAR(16) NOT NULL DEFAULT 'en-IN'"),
        ],
        "property_management_cases": [
            ("overseas_address", "TEXT"),
            ("overseas_phone", "VARCHAR(40)"),
            ("auto_approve_budget_inr", "NUMERIC(12,2) NOT NULL DEFAULT 2500"),
            ("approval_threshold_inr", "NUMERIC(12,2) NOT NULL DEFAULT 5000"),
            ("emergency_maintenance_allowed", f"BOOLEAN NOT NULL DEFAULT {'TRUE' if is_pg else '1'}"),
        ],
        "managed_tenants": [
            ("owner_approval_status", "VARCHAR(30) NOT NULL DEFAULT 'pending'"),
            ("owner_approval_notes", "TEXT"),
        ],
        "property_service_requests": [
            ("assigned_provider_user_id", "INTEGER"),
            ("final_invoice_inr", "NUMERIC(12,2)"),
            ("owner_completion_approved", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ],
        "enquiries": [
            ("customer_id", "INTEGER"),
            ("preferred_contact_method", "VARCHAR(30) NOT NULL DEFAULT 'phone'"),
            ("source", "VARCHAR(50) NOT NULL DEFAULT 'website'"),
            ("is_demo", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ],
        "leads": [
            ("lead_code", "VARCHAR(40)"),
            ("customer_id", "INTEGER"),
            ("customer_type", "VARCHAR(30) NOT NULL DEFAULT 'buyer'"),
            ("listing_purpose", "VARCHAR(30)"),
            ("property_type", "VARCHAR(50)"),
            ("preferred_location", "VARCHAR(120)"),
            ("budget_max_inr", "NUMERIC(14,2)"),
            ("last_contacted_at", ts_type),
            ("is_demo", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ],
        "site_visits": [
            ("customer_id", "INTEGER"),
            ("lead_id", "INTEGER"),
            ("is_demo", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
        ],
        "recovery_otps": [
            ("verified_at", ts_type),
            ("locked_until", ts_type),
        ],
        "user_sessions": [
            ("session_id", "VARCHAR(64)"),
            ("prev_refresh_jti", "VARCHAR(64)"),
            ("revoked_at", ts_type),
            ("rotated_at", ts_type),
            ("last_used_at", ts_type),
            ("auth_time", ts_type),
            ("absolute_expires_at", ts_type),
        ],
        "agents": [
            ("agent_code", "VARCHAR(40)"),
        ],
        "properties": [
            ("building_age", "VARCHAR(40)"),
            ("room_configuration", "VARCHAR(20)"),
            ("is_company_managed", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
            ("is_resale", f"BOOLEAN NOT NULL DEFAULT {bool_false}"),
            ("post_category", "VARCHAR(60)"),
            ("project_name", "VARCHAR(150)"),
            ("bachelors_allowed", "BOOLEAN"),
            ("meals_included", "BOOLEAN"),
            ("plot_length_ft", "DOUBLE PRECISION" if is_pg else "FLOAT"),
            ("plot_breadth_ft", "DOUBLE PRECISION" if is_pg else "FLOAT"),
            ("washrooms", "INTEGER"),
            ("extra_specs", "TEXT"),
            ("created_by_user_id", "INTEGER"),
            ("listing_contact_user_id", "INTEGER"),
            ("listing_contact_type", "VARCHAR(20) NOT NULL DEFAULT 'owner'"),
            ("expires_at", ts_type),
            ("renewed_at", ts_type),
            ("quality_score", "INTEGER"),
            ("quality_flags_json", "TEXT"),
        ],
        "property_images": [
            ("mime_type", "VARCHAR(80)"),
            ("image_data", blob_type),
        ],
        "short_term_stays": [
            ("security_deposit_inr", "NUMERIC(10, 2) NOT NULL DEFAULT 0"),
            ("supported_durations_json", "TEXT"),
            ("cancellation_policy", "TEXT"),
            ("bathroom_info", "VARCHAR(255)"),
        ],
        "short_term_rooms": [
            ("supported_durations_json", "TEXT"),
            ("images_json", "TEXT"),
            ("bathroom_info", "VARCHAR(255)"),
        ],
        "short_term_bookings": [
            ("booking_flow", "VARCHAR(20) NOT NULL DEFAULT 'request'"),
            ("promo_campaign_id", "INTEGER"),
            ("visitor_id", "VARCHAR(80)"),
            ("admin_notes", "TEXT"),
            ("rejected_at", ts_type),
        ],
    }

    try:
        insp = sa_inspect(engine)
        existing_tables = set(insp.get_table_names())
        with engine.begin() as conn:
            for table, cols in required.items():
                if table not in existing_tables:
                    continue
                existing_cols = {c["name"] for c in insp.get_columns(table)}
                for col_name, col_ddl in cols:
                    if col_name not in existing_cols:
                        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_ddl}"))

            # Idempotent composite performance indexes (non-destructive)
            perf_indexes = [
                ("properties", "ix_perf_props_blr_filter", "CREATE INDEX IF NOT EXISTS ix_perf_props_blr_filter ON properties (city_name, status, listing_type, is_resale, is_company_managed)"),
                ("properties", "ix_perf_props_locality_status", "CREATE INDEX IF NOT EXISTS ix_perf_props_locality_status ON properties (locality, status, price_inr)"),
                ("short_term_stays", "ix_perf_sts_city_status_region", "CREATE INDEX IF NOT EXISTS ix_perf_sts_city_status_region ON short_term_stays (city_name, status, region_id)"),
            ]
            for tbl, _idx_name, ddl in perf_indexes:
                if tbl in existing_tables:
                    try:
                        conn.execute(text(ddl))
                    except Exception:
                        pass
    except Exception as exc:
        print(f"[vercel-bootstrap] schema column sync warning: {exc}")


def _bootstrap_vercel_db() -> None:
    """Auto-initialize schema and reference locations on Vercel without ever seeding demo accounts in production.

    Fast-path: if the latest schema sentinel table & active Bengaluru locations already exist,
    skip heavy metadata introspection (25+ sequential DB queries) so serverless cold starts stay fast.
    """
    if os.environ.get("VERCEL") != "1":
        return

    force_sync = os.environ.get("VERCEL_FORCE_SCHEMA_SYNC") == "1"
    if not force_sync:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1 FROM nri_support_tickets LIMIT 1"))
                conn.execute(text("SELECT is_demo FROM leads LIMIT 1"))
                conn.execute(text("SELECT room_configuration FROM properties LIMIT 1"))
                loc_cnt = conn.execute(text("SELECT COUNT(*) FROM locations WHERE is_active = true")).scalar() or 0
                sa_ready = True
                if settings.BOOTSTRAP_SUPERADMIN_MOBILE.strip():
                    from app.core.security import normalize_phone, verify_password
                    norm_sa = normalize_phone(settings.BOOTSTRAP_SUPERADMIN_MOBILE, "+91")
                    if norm_sa:
                        sa_row = conn.execute(
                            text(
                                "SELECT u.password_hash, r.name FROM users u "
                                "LEFT JOIN roles r ON u.role_id = r.id "
                                "WHERE u.normalized_mobile = :m OR u.phone = :m LIMIT 1"
                            ),
                            {"m": norm_sa},
                        ).first()
                        boot_pw = settings.BOOTSTRAP_SUPERADMIN_PASSWORD.strip()
                        pw_matches = (not boot_pw) or bool(sa_row and sa_row[0] and verify_password(boot_pw, sa_row[0]))
                        sa_ready = bool(sa_row and sa_row[1] == "super_admin" and pw_matches)
                if loc_cnt >= 100 and sa_ready:
                    return
        except Exception:
            pass

    try:
        Base.metadata.create_all(bind=engine)
        _ensure_schema_columns()
    except Exception as exc:
        print(f"[vercel-bootstrap] schema init warning: {exc}")

    # Always ensure reference Bengaluru locations and base roles exist (never demo user accounts in production)
    try:
        with SessionLocal() as db:
            from app.models.users import Role
            role_count = db.execute(text("SELECT COUNT(*) FROM roles")).scalar() or 0
            if role_count == 0:
                for rname, rdisp in [
                    ("super_admin", "Super Admin"),
                    ("admin", "Administrator"),
                    ("property_manager", "Property Manager"),
                    ("sales_manager", "Sales Manager"),
                    ("agent", "Real Estate Agent"),
                    ("builder", "Builder / Developer"),
                    ("owner", "Property Owner"),
                    ("buyer", "Buyer"),
                    ("tenant", "Tenant"),
                    ("advertiser", "Advertiser"),
                ]:
                    db.add(Role(name=rname, display_name=rdisp))
                db.flush()

            loc_count = db.execute(text("SELECT COUNT(*) FROM locations WHERE is_active = true")).scalar() or 0
            if loc_count < 100:
                from app.db.bengaluru_seed import seed_bengaluru_ecosystem
                seed_bengaluru_ecosystem(db)

            # Approved rule: never auto-seed demo stays in production; keep initial promo campaign as DRAFT/DISABLED
            is_prod_env = settings.is_production or os.environ.get("VERCEL_ENV") == "production"
            if not is_prod_env:
                from app.db.short_term_stay_seed import seed_short_term_stays
                seed_short_term_stays(db)

            from app.api.v1.promo_popups import ensure_default_draft_campaign
            ensure_default_draft_campaign(db)
            from app.api.v1.property_management import ensure_default_pm_categories
            ensure_default_pm_categories(db)

            # Optional operator bootstrap for the very first Super Admin (credentials via env secrets only)
            if settings.BOOTSTRAP_SUPERADMIN_MOBILE.strip():
                from app.core.security import is_valid_indian_mobile, normalize_phone, hash_password
                from app.models.users import User, UserProfile
                if is_valid_indian_mobile(settings.BOOTSTRAP_SUPERADMIN_MOBILE, "+91"):
                    norm_sa = normalize_phone(settings.BOOTSTRAP_SUPERADMIN_MOBILE, "+91")
                    sa_role = db.scalar(select(Role).where(Role.name == "super_admin"))
                    if sa_role and norm_sa:
                        existing_sa = db.scalar(
                            select(User).where(
                                (User.normalized_mobile == norm_sa) | (User.phone == norm_sa)
                            )
                        )
                        pw_hash = (
                            hash_password(settings.BOOTSTRAP_SUPERADMIN_PASSWORD.strip())
                            if settings.BOOTSTRAP_SUPERADMIN_PASSWORD.strip()
                            else None
                        )
                        if not existing_sa:
                            sa_user = User(
                                full_name=(settings.BOOTSTRAP_SUPERADMIN_NAME or "Super Admin").strip(),
                                phone=norm_sa,
                                normalized_mobile=norm_sa,
                                password_hash=pw_hash,
                                role_id=sa_role.id,
                                is_active=True,
                                is_verified=True,
                                mobile_verified=True,
                                account_status="active",
                            )
                            db.add(sa_user)
                            db.flush()
                            db.add(UserProfile(user_id=sa_user.id))
                        else:
                            from app.core.security import verify_password
                            existing_sa.role_id = sa_role.id
                            existing_sa.is_active = True
                            existing_sa.is_verified = True
                            existing_sa.mobile_verified = True
                            boot_pw = settings.BOOTSTRAP_SUPERADMIN_PASSWORD.strip()
                            if pw_hash and (not existing_sa.password_hash or not verify_password(boot_pw, existing_sa.password_hash)):
                                existing_sa.password_hash = pw_hash
            db.commit()
    except Exception as exc:
        print(f"[vercel-bootstrap] reference data warning: {exc}")

    if settings.APP_ENV == "production" or os.environ.get("VERCEL_ENV") == "production":
        # Production must never auto-seed demo accounts or hardcoded demo passwords
        return

    try:
        from app.db.seed import seed_database
        seed_database()
    except Exception as exc:
        print(f"[vercel-bootstrap] seed warning: {exc}")


_bootstrap_vercel_db()


@app.exception_handler(OtpEngineError)
async def otp_engine_exception_handler(request: Request, exc: OtpEngineError):
    return JSONResponse(status_code=exc.status_code, content=exc.to_payload())


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    if settings.APP_ENV == "production":
        return JSONResponse(status_code=500, content={"detail": "An internal error occurred. Please try again later."})
    raise exc


PUBLIC_CACHE_RULES: list[tuple[str, str]] = [
    ("/api/v1/homepage-bundle", "public, s-maxage=60, stale-while-revalidate=300"),
    ("/api/homepage-bundle", "public, s-maxage=60, stale-while-revalidate=300"),
    ("/api/v1/short-term-stays", "public, s-maxage=30, stale-while-revalidate=120"),
    ("/api/short-term-stays", "public, s-maxage=30, stale-while-revalidate=120"),
    ("/api/v1/site-config", "public, s-maxage=300, stale-while-revalidate=600"),
    ("/api/site-config", "public, s-maxage=300, stale-while-revalidate=600"),
    ("/api/v1/auth/mode", "public, s-maxage=300, stale-while-revalidate=600"),
    ("/api/auth/mode", "public, s-maxage=300, stale-while-revalidate=600"),
    ("/api/v1/locations/", "public, s-maxage=600, stale-while-revalidate=1200"),
    ("/api/locations/", "public, s-maxage=600, stale-while-revalidate=1200"),
    ("/api/v1/amenities", "public, s-maxage=600, stale-while-revalidate=1200"),
    ("/api/v1/insights/bengaluru", "public, s-maxage=120, stale-while-revalidate=300"),
    ("/api/v1/property-management/service-categories", "public, s-maxage=300, stale-while-revalidate=600"),
    ("/api/v1/property-management/plans", "public, s-maxage=120, stale-while-revalidate=300"),
    ("/api/v1/properties/bengaluru", "public, s-maxage=60, stale-while-revalidate=180"),
    ("/api/v1/properties", "public, s-maxage=30, stale-while-revalidate=120"),
]

NEVER_CACHE_PREFIXES = (
    "/api/v1/auth",
    "/api/v1/otp",
    "/api/v1/admin",
    "/api/v1/short-term-stays/bookings",
    "/api/v1/short-term-stays/booking-requests",
    "/api/v1/short-term-stays/my-bookings",
    "/api/v1/bookings",
    "/api/v1/payments",
    "/api/v1/signing",
    "/api/v1/verifications",
    "/api/v1/saved-searches",
    "/api/v1/notifications",
    "/api/v1/user/",
    "/api/user/",
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    req_id = (request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16])[:64]
    t0 = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    response.headers["X-Request-ID"] = req_id
    response.headers["X-Response-Time-Ms"] = str(elapsed_ms)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(self), camera=()"

    if elapsed_ms >= 1500.0 or response.status_code >= 500:
        print(
            json.dumps(
                {
                    "event": "http_observability",
                    "request_id": req_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": elapsed_ms,
                }
            )
        )

    path = request.url.path
    if "Cache-Control" not in response.headers:
        has_auth_cookie = bool(request.cookies.get("ih_access") or request.headers.get("authorization"))
        is_public_auth_mode = path in ("/api/v1/auth/mode", "/api/auth/mode")
        if not is_public_auth_mode and (any(path.startswith(p) for p in NEVER_CACHE_PREFIXES) or has_auth_cookie):
            response.headers["Cache-Control"] = "no-store"
        elif request.method == "GET" and response.status_code == 200:
            for prefix, cc_val in PUBLIC_CACHE_RULES:
                if path == prefix or path.startswith(prefix):
                    response.headers["Cache-Control"] = cc_val
                    response.headers["CDN-Cache-Control"] = cc_val
                    response.headers["Vercel-CDN-Cache-Control"] = cc_val
                    break
    return response


upload_path = Path(settings.UPLOAD_DIR)
upload_path.mkdir(parents=True, exist_ok=True)


@app.api_route("/uploads/properties/{filename}", methods=["GET", "HEAD"], tags=["Media"])
def serve_property_image(filename: str, request: Request):
    import hashlib
    safe_name = Path(filename).name
    etag = f'"{hashlib.sha256(safe_name.encode("utf-8")).hexdigest()[:24]}"'
    cache_headers = {
        "Cache-Control": "public, max-age=31536000, immutable",
        "CDN-Cache-Control": "public, max-age=31536000, immutable",
        "Vercel-CDN-Cache-Control": "public, max-age=31536000, immutable",
        "ETag": etag,
    }
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=cache_headers)
    disk_file = upload_path / "properties" / safe_name
    if disk_file.is_file():
        ext = disk_file.suffix.lower()
        media = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
            ".gif": "image/gif",
            ".avif": "image/avif",
        }.get(ext, "application/octet-stream")
        return Response(
            content=disk_file.read_bytes(),
            media_type=media,
            headers=cache_headers,
        )
    from app.models.properties import PropertyImage
    with SessionLocal() as db:
        img = db.scalar(
            select(PropertyImage).where(PropertyImage.image_url == f"/uploads/properties/{safe_name}")
        )
        if img and img.image_data:
            return Response(
                content=img.image_data,
                media_type=img.mime_type or "image/jpeg",
                headers=cache_headers,
            )
    raise HTTPException(status_code=404, detail="Image not found")


@app.api_route("/uploads/{category}/{filename}", methods=["GET", "HEAD"], tags=["Media"])
def serve_stored_media(category: str, filename: str):
    if category not in ("promo", "stays"):
        raise HTTPException(status_code=404, detail="Not found")
    safe_name = Path(filename).name
    disk_file = upload_path / category / safe_name
    if disk_file.is_file():
        ext = disk_file.suffix.lower()
        media_type = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
            ".avif": "image/avif",
        }.get(ext, "application/octet-stream")
        return Response(
            content=disk_file.read_bytes(),
            media_type=media_type,
            headers={"Cache-Control": "public, max-age=31536000, immutable"},
        )
    from app.models.promo_popups import StoredMedia
    with SessionLocal() as db:
        rec = db.scalar(
            select(StoredMedia).where(
                StoredMedia.filename == safe_name,
                StoredMedia.is_private.is_(False),
            )
        )
        if rec and rec.image_data:
            return Response(
                content=rec.image_data,
                media_type=rec.mime_type or "image/jpeg",
                headers={"Cache-Control": "public, max-age=31536000, immutable"},
            )
    raise HTTPException(status_code=404, detail="Image not found")


app.mount("/uploads", StaticFiles(directory=str(upload_path)), name="uploads")

api_prefix = settings.API_V1_PREFIX
for prefix in (api_prefix, "/api"):
    app.include_router(otp.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    app.include_router(locations.router, prefix=prefix)
    app.include_router(enterprise.router, prefix=prefix)
    app.include_router(properties.router, prefix=prefix)
    app.include_router(crm.router, prefix=prefix)
    app.include_router(bookings.router, prefix=prefix)
    app.include_router(rentals.router, prefix=prefix)
    app.include_router(documents.router, prefix=prefix)
    app.include_router(notifications.router, prefix=prefix)
    app.include_router(i18n.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)
    app.include_router(ads.router, prefix=prefix)
    app.include_router(short_term_stays.router, prefix=prefix)
    app.include_router(promo_popups.router, prefix=prefix)
    app.include_router(property_management.router, prefix=prefix)
    app.include_router(nri_advanced.router, prefix=prefix)
    app.include_router(executive_crm.router, prefix=prefix)
    app.include_router(nri_portals.router, prefix=prefix)
    app.include_router(homepage.router, prefix=prefix)


@app.get("/api/v1/site-config", tags=["Site Configuration"])
@app.get("/api/site-config", tags=["Site Configuration"])
def public_site_config():
    def _load():
        with SessionLocal() as db:
            return get_public_site_config(db)
    return cached_call("public:site_config", 120.0, _load)


@app.get("/health", tags=["System"])
def health_check():
    db_status = "ok"
    t0 = time.perf_counter()
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"
    db_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    wa_configured = bool(settings.WHATSAPP_ACCESS_TOKEN and settings.WHATSAPP_PHONE_NUMBER_ID)
    pay_configured = bool(os.environ.get("RAZORPAY_KEY_ID") and os.environ.get("RAZORPAY_KEY_SECRET"))
    sms_status = get_sms_provider_status()

    return {
        "status": "healthy" if db_status == "ok" else "degraded",
        "service": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database": db_status,
        "db_latency_ms": db_ms,
        "sms": sms_status,
        "integrations": {
            "sms": sms_status,
            "whatsapp": {
                "provider": "meta_cloud_api" if wa_configured else "fallback_wa_me_deep_link",
                "configured": wa_configured,
                "missing": [] if wa_configured else ["WHATSAPP_ACCESS_TOKEN", "WHATSAPP_PHONE_NUMBER_ID"],
            },
            "esign": get_esign_provider_status(),
            "estamp": get_estamp_provider_status(),
            "payment": {
                "provider": "razorpay" if pay_configured else "unconfigured",
                "configured": pay_configured,
                "missing": [] if pay_configured else ["RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET"],
            },
        },
    }
