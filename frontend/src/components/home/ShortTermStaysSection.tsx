"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, Clock, Calendar, MapPin, Star, Users, Sparkles } from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";

export default function ShortTermStaysSection() {
  const [stays, setStays] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch("/short-term-stays?featured=true&page_size=3")
      .then((res) => setStays(res?.items || []))
      .catch(() => setStays([]))
      .finally(() => setLoading(false));
  }, []);

  return (
    <section
      id="short-term-stays"
      className="border-y py-14 transition-colors duration-300"
      style={{
        backgroundColor: "var(--color-surface)",
        borderColor: "var(--color-border)",
      }}
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-600 px-3 py-1 text-[11px] font-extrabold uppercase tracking-wider text-white shadow-sm">
              <Sparkles className="h-3.5 w-3.5" /> New • Hourly &amp; Daily Booking
            </span>
            <h2 className="mt-3 text-2xl font-extrabold sm:text-3xl" style={{ color: "var(--color-text)" }}>
              Short-Term Stays in Bengaluru
            </h2>
            <p className="mt-1.5 max-w-2xl text-sm" style={{ color: "var(--color-text-muted)" }}>
              Book verified serviced suites, boutique studios, and corporate apartments by the hour (3+ hrs) or by the day across Bengaluru with instant availability confirmation.
            </p>
          </div>
          <Link
            href="/short-term-stays"
            data-testid="explore-short-term-stays-btn"
            className="btn-gradient-primary shrink-0 self-start sm:self-auto"
          >
            Explore Short-Term Stays <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        {loading ? (
          <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <div key={n} className="h-80 animate-pulse rounded-2xl bg-slate-200/70" />
            ))}
          </div>
        ) : stays.length === 0 ? (
          <div className="card-premium mt-8 p-8 text-center text-sm text-[var(--color-text-muted)]">
            Explore curated hourly and daily stays across Bengaluru.
          </div>
        ) : (
          <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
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
                  <div className="absolute left-3 top-3 flex flex-wrap gap-1.5">
                    <span className="rounded-full bg-indigo-600 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-white shadow">
                      Hourly &amp; Daily
                    </span>
                    {stay.is_demo && (
                      <span className="rounded-full bg-amber-500 px-2.5 py-0.5 text-[10px] font-bold text-white shadow">
                        DEMO
                      </span>
                    )}
                  </div>
                  <div className="absolute right-3 top-3 inline-flex items-center gap-1 rounded-full bg-slate-950/75 px-2.5 py-1 text-[11px] font-bold text-amber-400 backdrop-blur">
                    <Star className="h-3 w-3 fill-current" /> {stay.rating?.toFixed(1) || "4.8"}
                  </div>
                </div>

                <div className="flex flex-1 flex-col justify-between p-5">
                  <div>
                    <p className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--color-text-muted)]">
                      <MapPin className="h-3.5 w-3.5 text-indigo-600" />
                      {stay.locality}, {stay.region_name || "Bengaluru"}
                    </p>
                    <h3 className="mt-1.5 line-clamp-2 text-base font-extrabold text-[var(--color-text)] group-hover:text-[var(--color-primary)]">
                      {stay.title}
                    </h3>
                    <div className="mt-3 flex flex-wrap items-center gap-3 text-xs font-semibold text-[var(--color-text-muted)]">
                      <span className="inline-flex items-center gap-1">
                        <Users className="h-3.5 w-3.5" /> Up to {stay.max_guests} guests
                      </span>
                      <span className="capitalize">{stay.stay_type?.replace(/_/g, " ")}</span>
                    </div>
                  </div>

                  <div
                    className="mt-4 flex items-center justify-between gap-2 border-t pt-3.5"
                    style={{ borderColor: "var(--color-border)" }}
                  >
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
                    <span className="rounded-lg bg-blue-50 px-2.5 py-1.5 text-xs font-extrabold text-blue-700">
                      Book Now
                    </span>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
