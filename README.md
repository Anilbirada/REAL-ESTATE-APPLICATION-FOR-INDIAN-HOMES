# INDIAN HOMES — Enterprise Real Estate Management & Property Marketplace

**INDIAN HOMES** is an end-to-end, production-ready Indian Real Estate Ecosystem built with **Next.js (React + TypeScript + Tailwind CSS + Recharts + Framer Motion)** and **Python FastAPI + SQLAlchemy 2.0 + Alembic + PostgreSQL / Redis**.

---

## Key Capabilities

- **Public Property Marketplace**: Hero search (Buy / Rent / Sell), Popular Indian Cities, Featured / Luxury / Affordable / Commercial collections, Top Agents, Popular Builders, Testimonials, SEO city pages (`/properties/buy/bengaluru`, `/properties/rent/hyderabad`), dynamic `sitemap.xml` & `robots.txt`.
- **Advanced Search Engine**: 19+ filters (State, City, Locality, Category, Buy/Rent, Price range in INR, BHK, Bathrooms, Area, Furnishing, Parking, Possession, RERA, Posted By, Verified), sorting, pagination, Grid / List / Map view.
- **Property Details & Engagement**: Multi-image gallery, specifications, amenities, nearby schools/hospitals/shopping/transit, map preview, Send Enquiry (auto-creates CRM lead), Schedule Site Visit (conflict detection), Booking Reservation + Test-Mode Payment verification, Wishlist, Compare (up to 4), WhatsApp & Call actions.
- **Role-Based Access Control (9 Roles)**: Super Admin, Admin, Property Manager, Sales Manager, Real Estate Agent, Builder / Developer, Property Owner, Buyer, and Tenant — each with a tailored dashboard.
- **Enterprise Modules**: Property Management & Moderation, Real Estate CRM & Sales Pipeline, Site Visit Workflow, Configurable Booking & Test-Mode Payment Gateway (HMAC verified, never stores raw card data), Rental & Maintenance Management, Secure Document Vault, In-App Notification History, Real-DB Admin Analytics & Audit Logs.
- **30+ Seeded DEMO Properties**: All 30 required Indian demo listings across 12 cities (plus 4 rental listings), each with 3+ unique, category-matched photos and clearly labelled as `DEMO`.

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
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

- API Swagger Docs: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/health`

### 2. Frontend (Next.js)

```powershell
cd frontend
npm install
copy .env.example .env.local
npm run dev
```

- Web App: `http://localhost:3000`

---

## Demo Accounts (Password: `IndianHomes@2026`)

| Role | Email |
|---|---|
| Super Admin | `superadmin@indianhomes.in` |
| Admin | `admin@indianhomes.in` |
| Property Manager | `pm@indianhomes.in` |
| Sales Manager | `sales@indianhomes.in` |
| Real Estate Agent | `agent.rajesh@indianhomes.in` |
| Builder / Developer | `builder@indianhomes.in` |
| Property Owner | `owner@indianhomes.in` |
| Buyer | `buyer@indianhomes.in` |
| Tenant | `tenant@indianhomes.in` |

> **Security Note**: Never use demo passwords or default `SECRET_KEY` values in production. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## Running Automated Tests

```powershell
cd backend
.\.venv\Scripts\pytest.exe --cov=app --cov-report=term-missing
```

---

## Production Deployment (Docker Compose + PostgreSQL + Redis + Nginx)

```bash
docker compose up -d --build
```

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for environment variables, HTTPS/TLS, automated database backups, and production checklists.
