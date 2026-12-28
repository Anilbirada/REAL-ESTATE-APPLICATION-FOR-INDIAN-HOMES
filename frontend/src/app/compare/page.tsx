"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Trash2, GitCompareArrows } from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";

export default function ComparePage() {
  const { user, toggleCompare } = useAuth();
  const { t } = useLanguage();
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    if (!user) {
      setLoading(false);
      return;
    }
    try {
      const res = await apiFetch("/compare", { auth: true });
      setItems(res || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [user]);

  const remove = async (id: number) => {
    await toggleCompare(id);
    setItems((prev) => prev.filter((p) => p.id !== id));
  };

  return (
    <div className="min-h-screen bg-slate-50/60 pb-16">
      <div className="border-b border-slate-200 bg-white py-10">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <h1 className="flex items-center gap-2.5 text-3xl font-extrabold text-slate-900">
            <GitCompareArrows className="h-7 w-7 text-purple-600" /> {t("pages.compare.title")}
          </h1>
          <p className="mt-1 text-sm text-slate-600">{t("pages.compare.subtitle")}</p>
        </div>
      </div>

      <div className="mx-auto mt-10 max-w-7xl px-4 sm:px-6 lg:px-8">
        {!user ? (
          <div className="card-premium p-12 text-center">
            <p className="text-lg font-bold text-slate-900">{t("validation.loginRequired")}</p>
            <Link href="/login" className="btn-gradient-primary mt-4">{t("common.nav.login")}</Link>
          </div>
        ) : loading ? (
          <div className="h-64 animate-pulse rounded-2xl bg-slate-200" />
        ) : items.length === 0 ? (
          <div className="card-premium p-12 text-center">
            <p className="text-lg font-bold text-slate-900">{t("pages.compare.emptyTitle")}</p>
            <p className="mt-1 text-sm text-slate-500">{t("pages.compare.emptySubtitle")}</p>
            <Link href="/properties" className="btn-gradient-primary mt-5">{t("pages.compare.browseCta")}</Link>
          </div>
        ) : (
          <div className="card-premium overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/70">
                  <th className="w-44 p-4 font-bold text-slate-600">Specification</th>
                  {items.map((p) => (
                    <th key={p.id} className="p-4 align-top">
                      <img src={resolveImageUrl(p.primary_image)} alt={p.title} className="h-32 w-full rounded-xl object-cover" />
                      <Link href={`/property/${p.slug}`} className="mt-2 block font-bold text-slate-900 hover:text-blue-600">
                        {p.title}
                      </Link>
                      <button onClick={() => remove(p.id)} className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-rose-600 hover:underline">
                        <Trash2 className="h-3.5 w-3.5" /> Remove
                      </button>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {[
                  { label: "Price", fn: (p: any) => <span className="font-extrabold text-blue-700">{p.price_display}</span> },
                  { label: "Location", fn: (p: any) => `${p.locality}, ${p.city_name}` },
                  { label: "Category", fn: (p: any) => p.category.replace("_", " ") },
                  { label: "Bedrooms / Bath", fn: (p: any) => `${p.bedrooms} BHK / ${p.bathrooms} Bath` },
                  { label: "Built-up Area", fn: (p: any) => `${p.built_up_area_sqft} sq.ft` },
                  { label: "Price / sq.ft", fn: (p: any) => (p.price_per_sqft ? `₹${Math.round(p.price_per_sqft).toLocaleString("en-IN")}` : "—") },
                  { label: "Furnishing", fn: (p: any) => p.furnishing_status.replace("_", " ") },
                  { label: "Possession", fn: (p: any) => p.possession_status.replace("_", " ") },
                  { label: "RERA Registered", fn: (p: any) => (p.rera_registered ? "Yes" : "No") },
                ].map((row) => (
                  <tr key={row.label}>
                    <td className="p-4 font-semibold text-slate-600 bg-slate-50/40">{row.label}</td>
                    {items.map((p) => (
                      <td key={p.id} className="p-4 capitalize text-slate-800">{row.fn(p)}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
