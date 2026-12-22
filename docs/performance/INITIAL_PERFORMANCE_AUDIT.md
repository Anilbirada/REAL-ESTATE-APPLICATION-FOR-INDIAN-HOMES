# INDIAN HOMES PROPERTIES — INITIAL PERFORMANCE AUDIT

**Date:** 2026-12-22  
**Production URL Audited:** https://indian-homes.vercel.app  
**Organization:** RSR Technologies  
**Stack:** Next.js 15.1.6 (App Router, React 19, Tailwind CSS) + FastAPI (Python 3.12, SQLAlchemy 2.0) + Neon PostgreSQL on Vercel Services (`iad1`)

---

## 1. Baseline Live Measurements (Before Optimization)

Measured against live production (`https://indian-homes.vercel.app`) after a warmup request:

| Endpoint / Route | Response Time (ms) | Payload Size | Cache-Control | Content-Encoding |
|---|---:|---:|---|---|
| `/` (Homepage HTML) | 271 ms | 71,046 B | `public, max-age=0, must-revalidate` | none |
| `/properties` | 704 ms | 32,909 B | `public, max-age=0, must-revalidate` | none |
| `/short-term-stays` | 617 ms | 38,628 B | `public, max-age=0, must-revalidate` | none |
| `/insights` | 661 ms | 34,560 B | `public, max-age=0, must-revalidate` | none |
| `/health` | 1,255 ms | 271 B | `public, max-age=0, must-revalidate` | none |
| `/api/v1/site-config` | 1,224 ms | 880 B | `public, max-age=0, must-revalidate` | none |
| `/api/v1/locations/bengaluru/regions` | 3,762 ms | 1,937 B | `public, max-age=0, must-revalidate` | none |
| `/api/v1/locations/bengaluru/localities` | 3,421 ms | 32,077 B | `public, max-age=0, must-revalidate` | none |
| `/api/v1/properties/bengaluru?page_size=6` | 6,448 ms | 15,258 B | `public, max-age=0, must-revalidate` | none |
| `/api/v1/short-term-stays` | 1,225 ms | 87 B | `public, max-age=0, must-revalidate` | none |
| `/api/v1/insights/bengaluru` | 5,419 ms | 2,545 B | `public, max-age=0, must-revalidate` | none |

### Baseline Frontend JavaScript Bundle Sizes (`next build`)

| Route | Route JS | First Load JS |
|---|---:|---:|
| `/` (Homepage) | 14.5 kB | 129 kB |
| `/dashboard` | **147 kB** | **266 kB** |
| `/post-property` | 15.0 kB | 130 kB |
| `/property/[slug]` | 9.72 kB | 124 kB |
| `/short-term-stays/[slug]` | 8.75 kB | 119 kB |
| Shared baseline JS | — | 106 kB |

---

## 2. Identified Bottlenecks & Root Causes

1. **No Edge CDN Caching on Public Read-Only Metadata (`1.2s–6.4s` per request)**
   - Every visitor triggers fresh FastAPI → Neon PostgreSQL round trips for static/slow-changing public data (`/site-config`, `/locations/bengaluru/regions`, `/locations/bengaluru/localities`, `/insights/bengaluru`, and public catalog listings) because `Cache-Control` defaults to `max-age=0, must-revalidate`.
2. **No Response Compression (`GZipMiddleware` missing in FastAPI)**
   - Uncompressed JSON responses (e.g., `32 KB` for 109 Bengaluru localities, `15+ KB` for property lists) waste mobile bandwidth.
3. **Zero Code Splitting (`next/dynamic`) on Heavy Dashboards & Below-the-Fold Sections**
   - `/dashboard` statically imports all 14 tabs (including `recharts` charts) into a single `147 kB` route bundle (`266 kB` First Load JS) even for buyers who never open Admin Analytics.
   - `layout.tsx` eagerly bundles `ShortTermStayPromoPopup` on initial paint even though it cannot trigger until 5 seconds or 50% scroll.
   - Homepage (`/`) eagerly bundles below-the-fold sections (`AiPropertySearchBar`, `SmartRecommendationsSection`, `ShortTermStaysSection`, `BengaluruLocationsSection`, `ListPropertyCTA`).
4. **Un-memoized Property Grid Cards & Uncancelled Search Requests**
   - `PropertyCard` re-renders on unrelated parent state changes; search inputs on `/properties` and `/short-term-stays` lack debounce + `AbortController` request cancellation.
5. **Missing Composite Database Indexes**
   - Multi-column filter queries (`city_name + status + listing_type`, `is_resale`, `is_company_managed`, `locality + status`) benefit from dedicated composite indexes.
6. **Missing `prefers-reduced-motion` Guard**
   - Animations did not explicitly respect user reduced-motion accessibility preferences.

---

## 3. Planned Optimization Actions

- **Backend**: Add `GZipMiddleware(minimum_size=500)`, safe public `Cache-Control` (`s-maxage` + `stale-while-revalidate`) strictly limited to public non-sensitive read-only endpoints (explicit `no-store` for auth, OTP, bookings, availability, payments, private contacts, wishlists, and admin), plus idempotent composite DB indexes.
- **Frontend**: Code-split all 14 `/dashboard` tabs, below-the-fold Homepage sections, and `ShortTermStayPromoPopup` via `next/dynamic`; wrap `PropertyCard` in `React.memo`; add 300ms debounced search + `AbortController` cancellation on `/properties` and `/short-term-stays`; add `prefers-reduced-motion` CSS rules.
