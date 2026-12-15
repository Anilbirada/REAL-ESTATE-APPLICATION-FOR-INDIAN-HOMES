import os
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.core.config import settings
from app.db.session import SessionLocal
from app.api.v1 import auth, locations, properties, crm, bookings, rentals, documents, notifications, admin, ads

app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="INDIAN HOMES — Enterprise Real Estate Management & Property Marketplace API",
    docs_url="/docs",
    redoc_url="/redoc",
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
    """Auto-initialize and seed the ephemeral /tmp SQLite DB on Vercel cold starts when no external Postgres URL is configured."""
    if os.environ.get("VERCEL") != "1":
        return
    if not settings.DATABASE_URL.startswith("sqlite"):
        return
    db_file = Path("/tmp/indian_homes.db")
    if db_file.exists() and db_file.stat().st_size > 4096:
        return
    try:
        from app.db.seed import seed_database
        seed_database()
    except Exception as exc:
        print(f"[vercel-bootstrap] seed warning: {exc}")


_bootstrap_vercel_db()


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
