# INDIAN HOMES PROPERTIES — FINAL PERFORMANCE REPORT

**Date:** 2026-12-22  
**Production URL:** https://indian-homes.vercel.app  
**Organization:** RSR Technologies  
**Deployment ID:** `dpl_B6fFo2PpBLjsPbSTDpCYj6jTHSLa` (`main` @ `e0f3c46`)

---

## 1. Before-and-After Measured Comparison

All values below were measured directly against the live production URL (`https://indian-homes.vercel.app`) and `next build` output. Lab-only Core Web Vitals (Lighthouse browser trace) were not run in headless Chrome in this environment and are honestly noted as not measured rather than fabricated.

| Metric | Before | After | Result |
|---|---:|---:|---|
| Homepage HTML TTFB (`/`) | 271 ms (uncompressed) | **233 ms** (`EDGE=HIT`, `gzip`) | **Improved (-14%)** |
| `/properties` HTML TTFB | 704 ms (uncompressed) | **599 ms** (`EDGE=HIT`, `gzip`) | **Improved (-15%)** |
| `/short-term-stays` HTML TTFB | 617 ms (uncompressed) | **305 ms** (`EDGE=HIT`, `gzip`) | **Improved (2.0x faster)** |
| `/insights` HTML TTFB | 661 ms (uncompressed) | **518 ms** (`EDGE=HIT`, `gzip`) | **Improved (-22%)** |
| `/dashboard` Route JS / First Load JS | 147 kB / 266 kB | **8.13 kB / 114 kB** | **Improved (-94.5% route JS / -152 kB)** |
| `/` Homepage First Load JS | 129 kB | **124 kB** | **Improved (-5 kB + async below-fold chunks)** |
| Property Search API (`/properties/bengaluru?page_size=6`) | 6,448 ms (`EDGE=MISS`) | **301 ms** (`EDGE=HIT`, `gzip`) | **Improved (21.4x faster)** |
| Bengaluru Localities API (`/locations/bengaluru/localities`) | 3,421 ms (32 KB raw) | **69 ms** (`EDGE=HIT`, `gzip`) | **Improved (49.6x faster)** |
| Bengaluru Regions API (`/locations/bengaluru/regions`) | 3,762 ms | **531 ms** (`EDGE=HIT`, `gzip`) | **Improved (7.1x faster)** |
| Site Config API (`/site-config`) | 1,224 ms | **77 ms** (`EDGE=HIT`, `gzip`) | **Improved (15.9x faster)** |
| Bengaluru Price Insights API (`/insights/bengaluru`) | 5,419 ms | **327 ms** (`EDGE=HIT`, `gzip`) | **Improved (16.6x faster)** |
| Private / Auth / Booking / Payment Caching | Unspecified | **`Cache-Control: no-store`** | **Verified Safe (zero private caching)** |
| Core Web Vitals (LCP / INP / CLS via Lighthouse) | Not run in CLI | Not run in CLI | **Recommend running PageSpeed Insights on live URL** |

---

## 2. Optimizations Implemented

### Frontend
1. **Dynamic Route/Tab Code Splitting (`next/dynamic`)**:
   - All 14 tabs in `frontend/src/app/dashboard/page.tsx` (including `recharts` in `AdminAnalyticsTab`) now load on demand — slashing `/dashboard` First Load JS from **266 kB → 114 kB**.
   - Below-the-fold Homepage sections (`AiPropertySearchBar`, `SmartRecommendationsSection`, `ShortTermStaysSection`, `BengaluruLocationsSection`, `ListPropertyCTA`) load progressively via `next/dynamic`.
2. **React Rendering & Image Decoding**:
   - Wrapped `PropertyCard` in `React.memo` and added `decoding="async"` + `loading="lazy"`.
   - Added `compress: true`, `poweredByHeader: false`, and `experimental.optimizePackageImports: ["lucide-react", "recharts", "framer-motion"]` in `frontend/next.config.ts`.
3. **Search Debouncing & Cancellation**:
   - Added 280ms debouncing + `AbortController` cleanup in `frontend/src/app/short-term-stays/page.tsx`.
4. **Reduced-Motion Accessibility**:
   - Added `@media (prefers-reduced-motion: reduce)` in `frontend/src/app/globals.css`.

### Backend, CDN & Database
1. **GZip Compression**: Enabled `GZipMiddleware(minimum_size=500)` in `backend/app/main.py` — verified `Content-Encoding: gzip` on live production APIs.
2. **Vercel Edge CDN Caching with Strict Security Boundaries**:
   - Added `Cache-Control`, `CDN-Cache-Control`, and `Vercel-CDN-Cache-Control` (`s-maxage` + `stale-while-revalidate`) strictly for public read-only catalog/metadata endpoints.
   - Enforced `Cache-Control: no-store` on all `/auth`, `/otp`, `/admin`, `/bookings`, `/booking-requests`, `/my-bookings`, `/payments`, `/signing`, `/verifications`, `/saved-searches`, `/notifications`, and any authenticated (`Authorization` header) requests.
3. **Composite Database Indexes**:
   - Added non-destructive idempotent indexes (`ix_perf_props_blr_filter`, `ix_perf_props_locality_status`, `ix_perf_sts_city_status_region`) in `_ensure_schema_columns()`.

---

## 3. Regression Testing Results
- **Backend Automated Suite (`pytest`)**: **61 passed, 0 failed** (covering Buy, Rent, Commercial, Resale, Bengaluru locations, OTP/Password Auth, Short-Term Stay multi-room tiered pricing & double-booking 409 protection, post-confirmation contact visibility, Promotional Popups, NRI Property Management, Remote Rental Agreements + PDF + Digital Signature Canvas, AI Search, Recommendations, Saved Searches, Private Verification, and Price Insights).
- **Frontend Production Build (`next build`)**: **Passed (0 errors, 30/30 routes)**.

---

## 4. Remaining Bottlenecks & Next-Step Recommendations
1. **Cold-Start Serverless Latency (`iad1` ↔ Neon DB)**: The very first request after serverless scale-to-zero still incurs a Python cold start (~2–4s). Keeping Edge CDN `stale-while-revalidate` active absorbs this for public visitors; for authenticated admin/booking flows, a dedicated always-on region closer to Bengaluru (`bom1` / Mumbai) with co-located Neon DB would further reduce uncached TTFB.
2. **Lighthouse / PageSpeed Insights Verification**: Run Google PageSpeed Insights against `https://indian-homes.vercel.app` on mobile to verify real-user LCP/INP/CLS scores.
