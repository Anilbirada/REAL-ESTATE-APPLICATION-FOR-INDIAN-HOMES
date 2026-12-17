import os
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.core.config import settings
from app.db.session import SessionLocal, get_db
from app.api.v1 import auth, locations, properties, crm, bookings, rentals, documents, notifications, admin, ads
from app.api.v1.admin import get_public_site_config

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="INDIAN HOMES — Enterprise Real Estate Management & Property Marketplace API",
    docs_url=None if settings.APP_ENV == "production" else "/docs",
    redoc_url=None if settings.APP_ENV == "production" else "/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _bootstrap_vercel_db() -> None:
    """Auto-initialize and seed the database on Vercel if tables/seed rows are not yet present."""
    if os.environ.get("VERCEL") != "1":
        return
    if settings.DATABASE_URL.startswith("sqlite"):
        db_file = Path("/tmp/indian_homes.db")
        if db_file.exists() and db_file.stat().st_size > 4096:
            return
    else:
        # For external PostgreSQL: skip full seeding if roles already exist,
        # but ensure expanded Bengaluru localities (109) are present
        try:
            with SessionLocal() as db:
                count = db.execute(text("SELECT COUNT(*) FROM roles")).scalar()
                if count and count > 0:
                    loc_count = db.execute(text("SELECT COUNT(*) FROM locations WHERE is_active = true")).scalar() or 0
                    if loc_count < 100:
                        from app.db.bengaluru_seed import seed_bengaluru_ecosystem
                        seed_bengaluru_ecosystem(db)
                        db.commit()
                    return
        except Exception:
            # Table doesn't exist yet — proceed to create tables & seed once
            pass
    if settings.APP_ENV == "production" or os.environ.get("VERCEL_ENV") == "production":
        # Production must never auto-seed demo accounts or hardcoded demo passwords
        return

    try:
        from app.db.seed import seed_database
        seed_database()
    except Exception as exc:
        print(f"[vercel-bootstrap] seed warning: {exc}")


_bootstrap_vercel_db()


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    if settings.APP_ENV == "production":
        return JSONResponse(status_code=500, content={"detail": "An internal error occurred. Please try again later."})
    raise exc


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(self), camera=()"
    return response


upload_path = Path(settings.UPLOAD_DIR)
upload_path.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(upload_path)), name="uploads")

api_prefix = settings.API_V1_PREFIX
for prefix in (api_prefix, "/api"):
    app.include_router(auth.router, prefix=prefix)
    app.include_router(locations.router, prefix=prefix)
    app.include_router(properties.router, prefix=prefix)
    app.include_router(crm.router, prefix=prefix)
    app.include_router(bookings.router, prefix=prefix)
    app.include_router(rentals.router, prefix=prefix)
    app.include_router(documents.router, prefix=prefix)
    app.include_router(notifications.router, prefix=prefix)
    app.include_router(admin.router, prefix=prefix)
    app.include_router(ads.router, prefix=prefix)


@app.get("/api/v1/site-config", tags=["Site Configuration"])
@app.get("/api/site-config", tags=["Site Configuration"])
def public_site_config():
    with SessionLocal() as db:
        return get_public_site_config(db)


@app.get("/health", tags=["System"])
def health_check():
    db_status = "ok"
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"
    return {
        "status": "healthy" if db_status == "ok" else "degraded",
        "service": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database": db_status,
    }
