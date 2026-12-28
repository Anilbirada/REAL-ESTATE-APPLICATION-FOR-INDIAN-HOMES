"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { MapPin, Sparkles, History, Trash2, TrendingUp } from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";
import TranslatedText from "@/components/TranslatedText";

function optimizeRecImageUrl(url: string): string {
  const resolved = resolveImageUrl(url);
  if (resolved.includes("images.unsplash.com")) {
    return resolved
      .replace(/([?&])w=\d+/, "$1w=600")
      .replace(/([?&])q=\d+/, "$1q=75") + (resolved.includes("fm=") ? "" : "&fm=webp");
  }
  return resolved;
}

export default function SmartRecommendationsSection() {
  const { t } = useLanguage();
  const [data, setData] = useState<any | null>(null);

  const load = () => {
    let vid = "";
    try {
      vid = window.localStorage.getItem("ih_visitor_id") || "";
    } catch {
      // ignore
    }
    const qs = vid ? `?visitor_id=${encodeURIComponent(vid)}&limit=6` : "?limit=6";
    apiFetch(`/properties/recommendations${qs}`)
      .then((res) => setData(res))
      .catch(() => {});
  };

  useEffect(() => {
    load();
  }, []);

  const clearHistory = async () => {
    let vid = "";
    try {
      vid = window.localStorage.getItem("ih_visitor_id") || "";
    } catch {
      // ignore
    }
    await apiFetch(`/properties/view-history${vid ? `?visitor_id=${encodeURIComponent(vid)}` : ""}`, {
      method: "DELETE",
    }).catch(() => {});
    load();
  };

  if (!data) return null;
  const recommended: any[] = data.recommended || [];
  const recentlyViewed: any[] = data.recently_viewed || [];
  const popularLocations: any[] = data.popular_locations || [];

  if (recommended.length === 0 && recentlyViewed.length === 0 && popularLocations.length === 0) {
    return null;
  }

  return (
    <section className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8 space-y-10">
      {recentlyViewed.length > 0 && (
        <div>
          <div className="mb-4 flex items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-lg sm:text-xl font-extrabold text-[var(--color-text)]">
              <History className="h-5 w-5 text-indigo-600" /> Recently Viewed Properties
            </h2>
            <button
              type="button"
              onClick={clearHistory}
              className="inline-flex items-center gap-1 text-xs font-bold text-[var(--color-text-muted)] hover:text-rose-600"
            >
              <Trash2 className="h-3.5 w-3.5" /> Clear Activity
            </button>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {recentlyViewed.map((p) => (
              <Link
                key={p.id}
                href={`/property/${p.slug}`}
                className="card-premium overflow-hidden group transition hover:shadow-lg"
              >
                <img
                  src={optimizeRecImageUrl(p.primary_image)}
                  alt={p.title}
                  loading="lazy"
                  className="h-40 w-full object-cover"
                />
                <div className="p-3.5">
                  <p className="text-sm font-extrabold text-[var(--color-primary)]">
                    {p.price_display || `₹${Math.round(p.price_inr).toLocaleString("en-IN")}`}
                  </p>
                  <p className="text-xs font-bold line-clamp-1"><TranslatedText text={p.title} /></p>
                  <p className="mt-1 flex items-center gap-1 text-[11px] text-[var(--color-text-muted)]">
                    <MapPin className="h-3 w-3" /> {p.locality}, Bengaluru
                  </p>
                </div>
              </Link>
            ))}
          </div>
        </div>
      )}

      {recommended.length > 0 && (
        <div>
          <div className="mb-4 flex items-center justify-between gap-2">
            <h2 className="flex items-center gap-2 text-lg sm:text-xl font-extrabold text-[var(--color-text)]">
              <Sparkles className="h-5 w-5 text-amber-500" /> {t("pages.homeWidgets.recommendedTitle")}
            </h2>
            <Link href="/insights" className="inline-flex items-center gap-1 text-xs font-bold text-indigo-600 hover:underline">
              <TrendingUp className="h-3.5 w-3.5" /> {t("common.nav.priceInsights")} →
            </Link>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {recommended.slice(0, 6).map((p) => (
              <Link
                key={p.id}
                href={`/property/${p.slug}`}
                className="card-premium overflow-hidden group transition hover:shadow-lg"
              >
                <img
                  src={optimizeRecImageUrl(p.primary_image)}
                  alt={p.title}
                  loading="lazy"
                  className="h-44 w-full object-cover transition duration-300 group-hover:scale-105"
                />
                <div className="p-4">
                  <p className="text-sm font-extrabold text-[var(--color-primary)]">
                    {p.price_display || `₹${Math.round(p.price_inr).toLocaleString("en-IN")}`}
                  </p>
                  <h3 className="mt-0.5 text-sm font-bold line-clamp-1 text-[var(--color-text)]"><TranslatedText text={p.title} /></h3>
                  <p className="mt-1 flex items-center gap-1 text-xs text-[var(--color-text-muted)]">
                    <MapPin className="h-3.5 w-3.5" /> {p.locality}, {p.region_name || "Bengaluru"}
                  </p>
                </div>
              </Link>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
