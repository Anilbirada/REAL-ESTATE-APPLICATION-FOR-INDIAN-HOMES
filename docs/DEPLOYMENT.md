# INDIAN HOMES — Production Deployment & Operations Guide

## 1. Environment Variables

### Backend (`backend/.env`)
- `APP_ENV=production`
- `DEBUG=false`
- `DATABASE_URL=postgresql+psycopg://indian_homes:<STRONG_PASSWORD>@postgres:5432/indian_homes`
- `REDIS_URL=redis://redis:6379/0`
- `SECRET_KEY=<64-char cryptographically random hex string>`
- `CORS_ORIGINS=https://indianhomes.in,https://www.indianhomes.in`
- `PAYMENT_PROVIDER=razorpay_live` (or `razorpay_test` for staging)
- `RAZORPAY_KEY_ID` & `RAZORPAY_KEY_SECRET` (never commit secrets)
- `GOOGLE_MAPS_API_KEY` (optional; OpenStreetMap fallback works without a key)

### Frontend (`frontend/.env.production`)
- `NEXT_PUBLIC_API_URL=https://api.indianhomes.in`
- `NEXT_PUBLIC_SITE_URL=https://indianhomes.in`
- `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY=`

## 2. Database Migrations & Admin Setup

Migrations are managed by Alembic (`backend/alembic/`):

```bash
alembic upgrade head
```

For production, create your first Super Admin user directly or rotate the seeded Super Admin password immediately after first login.

## 3. Docker Production Stack

`docker-compose.yml` orchestrates:
1. **PostgreSQL 16** (persistent volume `pgdata` + healthcheck)
2. **Redis 7** (caching / session & rate-limit backing)
3. **FastAPI Backend** (runs `alembic upgrade head`, seeds reference data, serves API on `:8000`)
4. **Next.js Frontend** (production standalone server on `:3000`)
5. **Nginx Reverse Proxy** (routes `/api/`, `/uploads/`, `/health` to backend and `/` to frontend; terminate TLS with Certbot/Cloudflare/ALB)

## 4. Automated Backups & Recovery

Run `./scripts/backup_db.sh` via cron (e.g. daily at 02:00 IST):

```cron
0 2 * * * /opt/indian-homes/scripts/backup_db.sh >> /var/log/ih-backup.log 2>&1
```

Restore from backup:

```bash
gunzip -c backups/indian_homes_YYYYMMDD_HHMMSS.sql.gz | docker compose exec -T postgres psql -U indian_homes indian_homes
```
