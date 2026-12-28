"use client";

import React, { useEffect, useState } from "react";
import { Building2, Award, MapPin, ShieldCheck, CheckCircle2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";

export default function BuildersPage() {
  const { t } = useLanguage();
  const [builders, setBuilders] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch("/builders")
      .then((res) => setBuilders(res || []))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-slate-50/60 pb-16">
      <div className="border-b border-slate-200 bg-white py-10">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <h1 className="text-3xl font-extrabold text-slate-900">{t("pages.builders.title")}</h1>
          <p className="mt-1 text-sm text-slate-600">{t("pages.builders.subtitle")}</p>
        </div>
      </div>

      <div className="mx-auto mt-10 max-w-7xl px-4 sm:px-6 lg:px-8">
        {loading ? (
          <div className="grid gap-6 md:grid-cols-2">
            {[1, 2].map((i) => <div key={i} className="h-52 animate-pulse rounded-2xl bg-slate-200" />)}
          </div>
        ) : (
          <div className="grid gap-6 md:grid-cols-2">
            {builders.map((b) => (
              <div key={b.id} className="card-premium p-6 hover:shadow-card-hover">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3.5">
                    <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-600 to-purple-600 text-white shadow">
                      <Building2 className="h-7 w-7" />
                    </div>
                    <div>
                      <div className="flex items-center gap-1.5">
                        <h2 className="text-xl font-bold text-slate-900">{b.company_name}</h2>
                        {b.is_verified && <ShieldCheck className="h-4 w-4 text-emerald-500" />}
                      </div>
                      <p className="mt-0.5 flex items-center gap-1.5 text-xs font-semibold text-slate-500">
                        <MapPin className="h-3.5 w-3.5 text-cyan-600" /> HQ: {b.headquarters_city} • Est. {b.established_year}
                      </p>
                    </div>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-3 py-1 text-xs font-bold text-amber-700">
                    <Award className="h-3.5 w-3.5" /> {b.rating}
                  </span>
                </div>

                <p className="mt-4 text-sm text-slate-600">{b.description}</p>

                <div className="mt-5 grid grid-cols-3 gap-3 rounded-xl bg-slate-50 p-3.5 text-center">
                  <div>
                    <p className="text-lg font-extrabold text-blue-700">{b.total_projects}</p>
                    <p className="text-[11px] font-semibold text-slate-500">Total Projects</p>
                  </div>
                  <div>
                    <p className="text-lg font-extrabold text-emerald-600">{b.completed_projects}</p>
                    <p className="text-[11px] font-semibold text-slate-500">Completed</p>
                  </div>
                  <div>
                    <p className="text-xs font-bold text-slate-800 mt-1 flex items-center justify-center gap-1">
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" /> RERA
                    </p>
                    <p className="text-[10px] font-mono text-slate-500 truncate">{b.rera_registration_no}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
