"use client";

import React, { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import {
  Search,
  MapPin,
  Clock,
  Calendar,
  Star,
  Users,
  Sparkles,
  Building2,
  BookmarkCheck,
} from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";
import { BengaluruRegion, fetchBengaluruRegions } from "@/lib/locations";
import { useAuth } from "@/context/AuthContext";

const STAY_TYPES = [
  { value: "", label: "All Stay Types" },
  { value: "serviced_apartment", label: "Serviced Apartment" },
  { value: "studio", label: "Boutique Studio" },
  { value: "boutique_room", label: "Boutique Room" },
  { value: "guest_suite", label: "Guest Suite" },
  { value: "homestay", label: "Homestay" },
  { value: "villa_stay", label: "Villa Stay" },
];

export default function ShortTermStaysPage() {
  const { user } = useAuth();
  const [regions, setRegions] = useState<BengaluruRegion[]>([]);
  const [stays, setStays] = useState<any[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);

  const [q, setQ] = useState("");
  const [regionId, setRegionId] = useState("");
  const [stayType, setStayType] = useState("");
  const [bookingMode, setBookingMode] = useState<"hourly" | "daily">("hourly");
  const [durationPackage, setDurationPackage] = useState("");
  const [availableDurations, setAvailableDurations] = useState<string[]>([]);
  const [preferredDate, setPreferredDate] = useState("");
  const [checkInTime, setCheckInTime] = useState("10:00");
  const [maxPrice, setMaxPrice] = useState("");
  const [guests, setGuests] = useState("2");
  const [sortBy, setSortBy] = useState("featured");

  useEffect(() => {
    fetchBengaluruRegions(false).then(setRegions).catch(() => {});
    // Track promotional popup landing_visit if navigated from a promo campaign
    try {
      const params = new URLSearchParams(window.location.search);
      const cid = params.get("promo_campaign");
      if (cid && /^\d+$/.test(cid)) {
        window.localStorage.setItem("ih_active_promo_campaign_id", cid);
        let vid = window.localStorage.getItem("ih_visitor_id");
        if (!vid) {
          vid = `v_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`;
          window.localStorage.setItem("ih_visitor_id", vid);
        }
        apiFetch(`/promo-popups/${cid}/events`, {
          method: "POST",
          body: JSON.stringify({
            event_type: "landing_visit",
            visitor_id: vid,
            page_path: "/short-term-stays",
            dedup_key: `${cid}:${vid}:landing_visit:${new Date().toISOString().slice(0, 10)}`,
          }),
        }).catch(() => {});
      }
    } catch {
      // ignore
    }
  }, []);

  const loadStays = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (q.trim()) qs.set("q", q.trim());
      if (regionId) qs.set("region_id", regionId);
      if (stayType) qs.set("stay_type", stayType);
      qs.set("booking_mode", bookingMode);
      if (durationPackage) qs.set("duration_package", durationPackage);
      if (maxPrice) qs.set("max_price", maxPrice);
      if (guests) qs.set("guests", guests);
      if (preferredDate) {
        const start = new Date(`${preferredDate}T${checkInTime || "10:00"}:00`);
        if (!isNaN(start.getTime())) {
          const hrs = bookingMode === "hourly" ? 4 : 24;
          const end = new Date(start.getTime() + hrs * 3600 * 1000);
          qs.set("check_in_at", start.toISOString());
          qs.set("check_out_at", end.toISOString());
          qs.set("only_available", "true");
        }
      }
      qs.set("sort_by", sortBy);
      const res = await apiFetch(`/short-term-stays?${qs.toString()}`);
      setStays(res?.items || []);
      setTotal(res?.total || 0);
      if (Array.isArray(res?.available_durations)) {
        setAvailableDurations(res.available_durations);
      }
    } catch {
      setStays([]);
    } finally {
      setLoading(false);
    }
  }, [q, regionId, stayType, bookingMode, durationPackage, preferredDate, checkInTime, maxPrice, guests, sortBy]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      if (!controller.signal.aborted) {
        loadStays();
      }
    }, 280);
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [loadStays]);

  const isAdmin = ["super_admin", "admin"].includes(user?.role || "");

  return (
    <div className="min-h-screen bg-[var(--color-surface)] pb-16">
      {/* Hero Banner */}
      <section className="border-b bg-[var(--color-card)] py-10" style={{ borderColor: "var(--color-border)" }}>
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-600 px-3 py-1 text-[11px] font-extrabold uppercase text-white">
                <Sparkles className="h-3.5 w-3.5" /> Bengaluru Only • Instant Availability
              </span>
              <h1 className="mt-3 text-3xl font-extrabold text-[var(--color-text)] sm:text-4xl">
                Short-Term Stays in Bengaluru
              </h1>
              <p className="mt-1.5 text-sm text-[var(--color-text-muted)]">
                Flexible hourly (3+ hrs) and daily bookings across Indiranagar, Koramangala, Whitefield, Hebbal, MG Road &amp; all 5 Bengaluru zones.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link href="/my-bookings" className="btn-outline-light !py-2 text-xs">
                <BookmarkCheck className="h-4 w-4" /> My Bookings
              </Link>
              <Link href="/owner/stays" className="btn-gradient-primary !py-2 text-xs">
                <Building2 className="h-4 w-4" /> Host a Stay
              </Link>
              {isAdmin && (
                <Link href="/admin/short-term-stays" className="btn-outline-light !py-2 text-xs">
                  Admin Stays
                </Link>
              )}
            </div>
          </div>

          {/* Search & Filter Bar */}
          <div className="card-premium mt-6 p-4">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
              <div className="relative lg:col-span-2">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                  placeholder="Search Bengaluru locality, e.g. Indiranagar..."
                  className="input-premium pl-9 text-xs"
                />
              </div>

              <select value={regionId} onChange={(e) => setRegionId(e.target.value)} className="input-premium text-xs">
                <option value="">All 5 Bengaluru Zones</option>
                {regions.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name}
                  </option>
                ))}
              </select>

              <select value={stayType} onChange={(e) => setStayType(e.target.value)} className="input-premium text-xs">
                {STAY_TYPES.map((t) => (
                  <option key={t.value} value={t.value}>
                    {t.label}
                  </option>
                ))}
              </select>

              <select value={guests} onChange={(e) => setGuests(e.target.value)} className="input-premium text-xs">
                {[1, 2, 3, 4, 6].map((g) => (
                  <option key={g} value={g}>
                    {g}+ Guests
                  </option>
                ))}
              </select>

              <div className="flex rounded-xl border p-1" style={{ borderColor: "var(--color-border)" }}>
                <button
                  type="button"
                  onClick={() => setBookingMode("hourly")}
                  className={`flex-1 rounded-lg py-1.5 text-xs font-extrabold transition ${
                    bookingMode === "hourly" ? "bg-indigo-600 text-white" : "text-[var(--color-text-muted)]"
                  }`}
                >
                  Hourly
                </button>
                <button
                  type="button"
                  onClick={() => setBookingMode("daily")}
                  className={`flex-1 rounded-lg py-1.5 text-xs font-extrabold transition ${
                    bookingMode === "daily" ? "bg-emerald-600 text-white" : "text-[var(--color-text-muted)]"
                  }`}
                >
                  Daily
                </button>
              </div>
            </div>

            {/* Row 2: Preferred Date, Check-in Time, Duration Package (DB-backed), Max Budget */}
            <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div>
                <label className="block text-[10px] font-bold uppercase text-[var(--color-text-muted)] mb-1">Preferred Date</label>
                <input
                  type="date"
                  value={preferredDate}
                  onChange={(e) => setPreferredDate(e.target.value)}
                  className="input-premium text-xs"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold uppercase text-[var(--color-text-muted)] mb-1">Check-in Time</label>
                <input
                  type="time"
                  value={checkInTime}
                  onChange={(e) => setCheckInTime(e.target.value)}
                  className="input-premium text-xs"
                />
              </div>
              <div>
                <label className="block text-[10px] font-bold uppercase text-[var(--color-text-muted)] mb-1">Duration Package</label>
                <select
                  value={durationPackage}
                  onChange={(e) => setDurationPackage(e.target.value)}
                  className="input-premium text-xs"
                >
                  <option value="">All Available Durations</option>
                  {availableDurations.map((d) => (
                    <option key={d} value={d}>{d}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[10px] font-bold uppercase text-[var(--color-text-muted)] mb-1">
                  Max Budget ({bookingMode === "hourly" ? "₹/hr" : "₹/day"})
                </label>
                <input
                  type="number"
                  min={0}
                  value={maxPrice}
                  onChange={(e) => setMaxPrice(e.target.value)}
                  placeholder={bookingMode === "hourly" ? "e.g. 600" : "e.g. 3500"}
                  className="input-premium text-xs"
                />
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Results Grid */}
      <div className="mx-auto max-w-7xl px-4 pt-8 sm:px-6 lg:px-8">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm font-bold text-[var(--color-text)]">
            {total} Bengaluru Short-Term Stay{total === 1 ? "" : "s"} Available
          </p>
          <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className="input-premium !w-44 !py-1.5 text-xs">
            <option value="featured">Featured First</option>
            <option value="price_asc">Price: Low to High</option>
            <option value="price_desc">Price: High to Low</option>
            <option value="rating">Top Rated</option>
            <option value="newest">Newest</option>
          </select>
        </div>

        {loading ? (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3, 4, 5, 6].map((n) => (
              <div key={n} className="h-80 animate-pulse rounded-2xl bg-slate-200/70" />
            ))}
          </div>
        ) : stays.length === 0 ? (
          <div className="card-premium p-12 text-center">
            <p className="text-base font-bold text-[var(--color-text)]">No matching Bengaluru stays found.</p>
            <p className="mt-1 text-xs text-[var(--color-text-muted)]">Try clearing filters or selecting another Bengaluru zone.</p>
          </div>
        ) : (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {stays.map((stay) => (
              <Link
                key={stay.id}
                href={`/short-term-stays/${stay.slug}`}
                className="card-premium group flex flex-col overflow-hidden transition hover:-translate-y-1 hover:shadow-card-hover"
              >
                <div className="relative h-52 w-full overflow-hidden bg-slate-100">
                  <img
                    src={resolveImageUrl(stay.primary_image)}
                    alt={stay.title}
                    loading="lazy"
                    onError={(e) => {
                      (e.currentTarget as HTMLImageElement).src = "/placeholder-property.svg";
                    }}
                    className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
                  />
                  <div className="absolute left-3 top-3 flex gap-1.5">
                    <span className="rounded-full bg-indigo-600 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-white">
                      {stay.stay_type?.replace(/_/g, " ")}
                    </span>
                    {stay.is_demo && (
                      <span className="rounded-full bg-amber-500 px-2.5 py-0.5 text-[10px] font-bold text-white">
                        DEMO
                      </span>
                    )}
                  </div>
                  <div className="absolute right-3 top-3 inline-flex items-center gap-1 rounded-full bg-slate-950/75 px-2.5 py-1 text-[11px] font-bold text-amber-400">
                    <Star className="h-3 w-3 fill-current" /> {stay.rating?.toFixed(1) || "4.8"}
                  </div>
                </div>

                <div className="flex flex-1 flex-col justify-between p-5">
                  <div>
                    <p className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--color-text-muted)]">
                      <MapPin className="h-3.5 w-3.5 text-indigo-600" />
                      {stay.locality}, {stay.region_name}, Bengaluru
                    </p>
                    <h2 className="mt-1.5 line-clamp-2 text-base font-extrabold text-[var(--color-text)] group-hover:text-[var(--color-primary)]">
                      {stay.title}
                    </h2>
                    <p className="mt-2 inline-flex items-center gap-2 text-xs text-[var(--color-text-muted)]">
                      <Users className="h-3.5 w-3.5" /> Max {stay.max_guests} guests • Min {stay.min_hours} hrs
                    </p>
                  </div>

                  <div className="mt-4 flex items-center justify-between border-t pt-3.5" style={{ borderColor: "var(--color-border)" }}>
                    <div className="flex items-center gap-3">
                      <div>
                        <p className="inline-flex items-center gap-1 text-[10px] font-bold uppercase text-slate-500">
                          <Clock className="h-3 w-3 text-indigo-600" /> Hourly
                        </p>
                        <p className="text-sm font-extrabold text-indigo-700">
                          ₹{Math.round(stay.hourly_rate_inr).toLocaleString("en-IN")}/hr
                        </p>
                      </div>
                      <div className="h-6 w-px bg-slate-200" />
                      <div>
                        <p className="inline-flex items-center gap-1 text-[10px] font-bold uppercase text-slate-500">
                          <Calendar className="h-3 w-3 text-emerald-600" /> Daily
                        </p>
                        <p className="text-sm font-extrabold text-emerald-700">
                          ₹{Math.round(stay.daily_rate_inr).toLocaleString("en-IN")}/day
                        </p>
                      </div>
                    </div>
                    <span className="btn-gradient-primary !px-3 !py-1.5 text-xs">View &amp; Book</span>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
