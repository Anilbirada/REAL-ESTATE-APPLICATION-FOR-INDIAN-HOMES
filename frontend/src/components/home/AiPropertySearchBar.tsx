"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Sparkles, Search, Loader2, MapPin, BedDouble, Maximize2, X } from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";

const SAMPLE_PROMPTS = [
  "2 BHK apartment under 50 lakhs in Electronic City",
  "3 BHK house for rent near Whitefield",
  "Commercial shops in HSR Layout",
  "Resale apartments in South Bengaluru",
];

export default function AiPropertySearchBar() {
  const { t } = useLanguage();
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<any | null>(null);
  const [err, setErr] = useState("");

  const runSearch = async (text: string) => {
    const trimmed = text.trim();
    if (trimmed.length < 2) return;
    setBusy(true);
    setErr("");
    try {
      const res = await apiFetch("/ai/property-search", {
        method: "POST",
        body: JSON.stringify({ query: trimmed, limit: 12 }),
      });
      setResult(res);
    } catch (e: any) {
      setErr(e?.message || "AI search is temporarily unavailable. Use standard filters below.");
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    runSearch(query);
  };

  const buildFilterUrl = (pf: any) => {
    const qs = new URLSearchParams();
    if (pf?.listing_type) qs.set("listing_type", pf.listing_type);
    if (pf?.category) qs.set("category", pf.category);
    if (pf?.is_resale) qs.set("is_resale", "true");
    if (pf?.bedrooms) qs.set("bedrooms", String(pf.bedrooms));
    if (pf?.max_price) qs.set("max_price", String(pf.max_price));
    if (pf?.locality) qs.set("q", pf.locality);
    return `/properties?${qs.toString()}`;
  };

  return (
    <section className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <div
        className="rounded-3xl border p-5 sm:p-7 shadow-lg"
        style={{ backgroundColor: "var(--color-card)", borderColor: "var(--color-border)" }}
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-indigo-600 text-white">
              <Sparkles className="h-4 w-4" />
            </span>
            <div>
              <h2 className="text-base sm:text-lg font-extrabold text-[var(--color-text)]">
                AI Natural-Language Property Search (Bengaluru)
              </h2>
              <p className="text-xs text-[var(--color-text-muted)]">
                Describe what you need in plain English — we extract real filters and query verified database listings.
              </p>
            </div>
          </div>
          {result && (
            <button
              type="button"
              onClick={() => {
                setResult(null);
                setQuery("");
              }}
              className="inline-flex items-center gap-1 text-xs font-bold text-[var(--color-text-muted)] hover:text-rose-600"
            >
              <X className="h-3.5 w-3.5" /> Clear Results
            </button>
          )}
        </div>

        <form onSubmit={handleSubmit} className="mt-4 flex flex-col sm:flex-row gap-2.5">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t("ai.search_placeholder")}
              className="input-premium pl-10 text-sm"
            />
          </div>
          <button type="submit" disabled={busy} className="btn-gradient-primary !px-6 !py-3 text-xs sm:text-sm">
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            {t("ai.search_btn")}
          </button>
        </form>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {SAMPLE_PROMPTS.map((sample) => (
            <button
              key={sample}
              type="button"
              onClick={() => {
                setQuery(sample);
                runSearch(sample);
              }}
              className="rounded-full border px-3 py-1 text-[11px] font-semibold transition hover:border-indigo-500 hover:text-indigo-700"
              style={{ borderColor: "var(--color-border)", color: "var(--color-text-muted)" }}
            >
              “{sample}”
            </button>
          ))}
        </div>

        {err && <p className="mt-3 rounded-xl bg-rose-50 p-3 text-xs font-bold text-rose-700">{err}</p>}

        {result && (
          <div className="mt-5 space-y-4 border-t pt-4" style={{ borderColor: "var(--color-border)" }}>
            {/* Extracted Editable Filters */}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                <span className="font-extrabold text-[var(--color-text-muted)]">Detected Filters:</span>
                {Object.entries(result.parsed_filters || {})
                  .filter(([k, v]) => k !== "q" && v !== null && v !== false && v !== "")
                  .map(([k, v]) => (
                    <span
                      key={k}
                      className="rounded-full bg-indigo-50 px-2.5 py-0.5 font-bold text-indigo-800 border border-indigo-200"
                    >
                      {k.replace(/_/g, " ")}: {String(v)}
                    </span>
                  ))}
              </div>
              <Link href={buildFilterUrl(result.parsed_filters)} className="text-xs font-bold text-indigo-600 hover:underline">
                Edit Filters in Full Search →
              </Link>
            </div>

            <p className="text-xs font-semibold text-[var(--color-text-muted)]">{result.explanation}</p>

            {result.items && result.items.length > 0 && (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {result.items.slice(0, 6).map((p: any) => (
                  <Link
                    key={p.id}
                    href={`/property/${p.slug}`}
                    className="group overflow-hidden rounded-2xl border transition hover:shadow-md"
                    style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}
                  >
                    <div className="relative h-40 overflow-hidden bg-slate-100">
                      <img
                        src={resolveImageUrl(p.primary_image)}
                        alt={p.title}
                        loading="lazy"
                        className="h-full w-full object-cover transition duration-300 group-hover:scale-105"
                      />
                      <span className="absolute left-2.5 top-2.5 rounded-full bg-slate-900/80 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-white">
                        {p.listing_type === "rent" ? "Rent" : p.is_resale ? "Resale" : "Buy"}
                      </span>
                    </div>
                    <div className="p-3.5">
                      <p className="text-sm font-extrabold text-[var(--color-primary)]">
                        {p.price_display || `₹${Math.round(p.price_inr).toLocaleString("en-IN")}`}
                      </p>
                      <h3 className="mt-0.5 text-xs font-bold line-clamp-1 text-[var(--color-text)]">{p.title}</h3>
                      <p className="mt-1 flex items-center gap-1 text-[11px] text-[var(--color-text-muted)]">
                        <MapPin className="h-3 w-3 shrink-0" /> {p.locality}, Bengaluru
                      </p>
                      <div className="mt-2 flex items-center gap-3 text-[11px] text-[var(--color-text-muted)]">
                        {p.bedrooms > 0 && (
                          <span className="inline-flex items-center gap-1"><BedDouble className="h-3 w-3" /> {p.bedrooms} BHK</span>
                        )}
                        {p.built_up_area_sqft > 0 && (
                          <span className="inline-flex items-center gap-1"><Maximize2 className="h-3 w-3" /> {p.built_up_area_sqft} sqft</span>
                        )}
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
