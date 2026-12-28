"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { TrendingUp, MapPin, Info, ArrowRight } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";

export default function BengaluruPriceInsightsPage() {
  const { t } = useLanguage();
  const [data, setData] = useState<any | null>(null);
  const [region, setRegion] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const qs = region ? `?region_name=${encodeURIComponent(region)}` : "";
    apiFetch(`/insights/bengaluru${qs}`)
      .then((res) => setData(res))
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, [region]);

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-10">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-600 px-3 py-1 text-[11px] font-extrabold uppercase text-white">
              <TrendingUp className="h-3.5 w-3.5" /> {t("pages.insights.badge")}
            </span>
            <h1 className="mt-2 text-2xl sm:text-3xl font-extrabold text-[var(--color-text)]">
              {t("pages.insights.title")}
            </h1>
            <p className="mt-1 text-xs sm:text-sm text-[var(--color-text-muted)]">
              {t("pages.insights.subtitle")}
            </p>
          </div>
          <select value={region} onChange={(e) => setRegion(e.target.value)} className="input-premium !w-56 text-xs">
            <option value="">{t("homepage.allZones")}</option>
            <option value="North Bengaluru">North Bengaluru</option>
            <option value="South Bengaluru">South Bengaluru</option>
            <option value="East Bengaluru">East Bengaluru</option>
            <option value="West Bengaluru">West Bengaluru</option>
            <option value="Central Bengaluru">Central Bengaluru</option>
          </select>
        </div>

        <div className="rounded-2xl border border-amber-200 bg-amber-50 p-3.5 flex items-start gap-2.5 text-xs text-amber-900">
          <Info className="h-4 w-4 shrink-0 mt-0.5" />
          <p>
            <strong>Transparency Notice:</strong>{" "}
            {data?.disclaimer ||
              "All figures represent active asking prices from Indian Homes Properties listings, not registered sale transactions."}
          </p>
        </div>

        {loading ? (
          <div className="h-64 animate-pulse rounded-2xl bg-slate-200/70" />
        ) : !data ? (
          <div className="card-premium p-10 text-center text-sm">Unable to load price insights right now.</div>
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="card-premium p-5">
                <p className="text-xs font-bold text-[var(--color-text-muted)]">Active Bengaluru Listings Analyzed</p>
                <p className="mt-1 text-2xl font-extrabold">{data.total_active_listings}</p>
              </div>
              <div className="card-premium p-5">
                <p className="text-xs font-bold text-[var(--color-text-muted)]">Avg. Listed Asking Price / sq.ft</p>
                <p className="mt-1 text-2xl font-extrabold text-indigo-700">
                  {data.avg_asking_price_per_sqft_inr
                    ? `₹${data.avg_asking_price_per_sqft_inr.toLocaleString("en-IN")}`
                    : "Insufficient Data"}
                </p>
              </div>
              <div className="card-premium p-5">
                <p className="text-xs font-bold text-[var(--color-text-muted)]">Active Rental Listings</p>
                <p className="mt-1 text-2xl font-extrabold">{data.rent_listings_count}</p>
              </div>
            </div>

            <div className="card-premium overflow-x-auto">
              <div className="border-b p-4 font-extrabold text-sm">Locality Comparison (Asking Prices)</div>
              <table className="w-full min-w-[680px] text-left text-xs">
                <thead className="border-b bg-[var(--color-surface)] uppercase text-[var(--color-text-muted)]">
                  <tr>
                    <th className="p-3.5">Locality</th>
                    <th className="p-3.5">Zone</th>
                    <th className="p-3.5">Listings</th>
                    <th className="p-3.5">Avg. Asking / sq.ft</th>
                    <th className="p-3.5">Monthly Rent Range</th>
                    <th className="p-3.5 text-right">Explore</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {(data.locality_insights || []).map((row: any) => (
                    <tr key={row.locality}>
                      <td className="p-3.5 font-bold flex items-center gap-1.5">
                        <MapPin className="h-3.5 w-3.5 text-indigo-600" /> {row.locality}
                      </td>
                      <td className="p-3.5">{row.region_name}</td>
                      <td className="p-3.5">{row.listings_count}</td>
                      <td className="p-3.5 font-bold">
                        {row.avg_asking_price_per_sqft ? `₹${row.avg_asking_price_per_sqft.toLocaleString("en-IN")}/sqft` : "—"}
                      </td>
                      <td className="p-3.5">
                        {row.rent_min_inr && row.rent_max_inr
                          ? `₹${row.rent_min_inr.toLocaleString("en-IN")} – ₹${row.rent_max_inr.toLocaleString("en-IN")}`
                          : "—"}
                      </td>
                      <td className="p-3.5 text-right">
                        <Link
                          href={`/properties?q=${encodeURIComponent(row.locality)}`}
                          className="inline-flex items-center gap-1 font-bold text-indigo-600 hover:underline"
                        >
                          View <ArrowRight className="h-3 w-3" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                  {(!data.locality_insights || data.locality_insights.length === 0) && (
                    <tr>
                      <td colSpan={6} className="p-8 text-center text-[var(--color-text-muted)]">
                        Not enough active listings in this zone yet to compute locality averages.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
