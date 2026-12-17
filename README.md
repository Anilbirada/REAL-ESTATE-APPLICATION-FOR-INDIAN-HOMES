# INDIAN HOMES — Bengaluru Real Estate Marketplace & Enterprise Property Management

[![Live on Vercel](https://img.shields.io/badge/Live%20Demo-indian--homes.vercel.app-0F2952?style=for-the-badge&logo=vercel&logoColor=white)](https://indian-homes.vercel.app)
[![Next.js 15](https://img.shields.io/badge/Next.js-15-black?style=for-the-badge&logo=next.js)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Python%203.12-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

**Live Website:** https://indian-homes.vercel.app  
**API Health Check:** https://indian-homes.vercel.app/health  
**GitHub Repository:** https://github.com/Anilbirada/REAL-ESTATE-APPLICATION-FOR-INDIAN-HOMES

**INDIAN HOMES** is an end-to-end, production-ready **Bengaluru Real Estate Ecosystem** built with **Next.js 15 (React 19 + TypeScript + Tailwind CSS + Recharts + Framer Motion)** and **Python FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL / SQLite**, deployed as a unified multi-service application on **Vercel Services**.

---

## Live Quick Links

- **Homepage & 6-Category Search**: https://indian-homes.vercel.app/
- **Bengaluru Regions & 74 Localities**: https://indian-homes.vercel.app/properties/bengaluru
- **Newly Launched Projects**: https://indian-homes.vercel.app/projects
- **Post Your Property FREE**: https://indian-homes.vercel.app/post-property
- **Advertise With Us**: https://indian-homes.vercel.app/advertise
- **About INDIAN HOMES**: https://indian-homes.vercel.app/about
- **Sign In & Role Dashboards**: https://indian-homes.vercel.app/login

---

## Key Capabilities

- **Bengaluru-Only Location Intelligence**: Complete structured hierarchy — **Karnataka → Bengaluru → 5 Regions** (`North`, `South`, `East`, `West`, `Central`) → **74 Unique Localities** (including peripheral coverage for Devanahalli & Anekal), with Admin Location Management and dynamic SEO routes (`/properties/bengaluru/whitefield`, `/properties/bengaluru/indiranagar`, etc.).
- **Four Premium Themes with Live Switcher**:
  1. **Luxury Blue & Gold** *(Default)* — Royal Navy Blue, Champagne Gold & Soft Ivory
  2. **Modern Minimal White** — Clean White, Professional Blue & Crisp Typography
  3. **Dark Luxury** — Deep Charcoal, Midnight Slate, Premium Gold & Royal Purple
  4. **Fresh Green & White** — Emerald Green, Forest Green & Light Mint
  - Instant switching from the Navbar or Dashboard Settings with persistent `localStorage` storage and zero flash on reload.
- **Full-Width Animated Hero & Category Switching**: Sequential Ken Burns slideshow with optimized WebP banners and dynamic category-specific search & sections (`BUY`, `RENT`, `COMMERCIAL`, `PG / CO-LIVING`, `PLOTS`, `FLATMATE`).
- **100% Free Instant Property Posting**: Anyone can post properties with multiple photos for free and publish live immediately (`/post-property`).
- **Public & Admin Advertisement Management**: Submit sponsored campaigns (`/advertise`), live impression/click/CTR analytics, and full Admin Campaign & Media CMS.
- **Enterprise Real Estate Modules**: Advanced 19+ filter search, Property Details with Map/Gallery/Compare/Wishlist, Real Estate CRM & Sales Pipeline, Conflict-Free Site Visits, Booking & Test-Mode Payment Verification, Rental Management, Document Vault, Notifications, and Real-DB Region-Wise Analytics.
- **10 Role-Based Dashboards (RBAC)**: Super Admin, Admin, Property Manager, Sales Manager, Real Estate Agent, Builder / Developer, Property Owner, Buyer, Tenant, and Advertiser.
- **80+ Seeded Bengaluru DEMO Properties**: Distributed across all 5 Bengaluru regions and all 6 categories, clearly labelled `DEMO`.

---

## Quick Start (Local Development)

### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
copy .env.example .env
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.db.seed
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001
```

- API Swagger Docs: `http://127.0.0.1:8001/docs`
- Health Check: `http://127.0.0.1:8001/health`

### 2. Frontend (Next.js)

```powershell
cd frontend
npm install
copy .env.example .env.local
npm run dev
```

- Web App: `http://localhost:3000`

---

## Authentication & Account Security

- **Unique Registration**: Every customer account requires a unique normalized email address and unique `+91` / E.164 mobile number enforced at frontend, API, and database constraint levels.
- **Password Security**: Passwords are hashed using Argon2id and verified with constant-time verification.
- **Password Recovery**: Self-service **Forgot Password** (`/forgot-password`) supports Email OTP and SMS OTP with 5-minute expiration, hashed single-use OTP storage, attempt limits, and session revocation on reset.

---

## Testing & Deployment

- **Backend Pytest Suite**: `cd backend; .\.venv\Scripts\python.exe -m pytest -q` (12 end-to-end & location tests)
- **Production Build**: `cd frontend; npm run build`
- **Vercel Deployment**: Configured via [`vercel.json`](./vercel.json) (Next.js frontend + FastAPI backend in one deployment). Connected to `main` for automatic deployments.
- **Docker / Self-Hosting**: See [`docs/DEPLOYMENT.md`](./docs/DEPLOYMENT.md) and [`docker-compose.yml`](./docker-compose.yml).
