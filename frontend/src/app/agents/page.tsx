"use client";

import React, { useEffect, useState } from "react";
import { Star, ShieldCheck, Phone, Mail, MapPin, Briefcase } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";

export default function AgentsPage() {
  const { t } = useLanguage();
  const [agents, setAgents] = useState<any[]>([]);
  const [city, setCity] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const qs = city ? `?city=${encodeURIComponent(city)}` : "";
    apiFetch(`/agents${qs}`)
      .then((res) => setAgents(res || []))
      .finally(() => setLoading(false));
  }, [city]);

  return (
    <div className="min-h-screen bg-slate-50/60 pb-16">
      <div className="border-b border-slate-200 bg-white py-10">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-3xl font-extrabold text-slate-900">{t("pages.agents.title")}</h1>
            <p className="mt-1 text-sm text-slate-600">{t("pages.agents.subtitle")}</p>
          </div>
          <input
            value={city}
            onChange={(e) => setCity(e.target.value)}
            placeholder={t("pages.agents.searchPlaceholder")}
            className="input-premium !w-72"
          />
        </div>
      </div>

      <div className="mx-auto mt-10 max-w-7xl px-4 sm:px-6 lg:px-8">
        {loading ? (
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((i) => <div key={i} className="h-64 animate-pulse rounded-2xl bg-slate-200" />)}
          </div>
        ) : (
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {agents.map((ag) => (
              <div key={ag.id} className="card-premium p-6 hover:shadow-card-hover">
                <div className="flex items-start gap-4">
                  <img
                    src={ag.photo_url || "/placeholder-property.svg"}
                    alt={ag.full_name}
                    className="h-16 w-16 rounded-2xl object-cover ring-2 ring-blue-100"
                  />
                  <div className="flex-1">
                    <div className="flex items-center gap-1.5">
                      <h2 className="text-lg font-bold text-slate-900">{ag.full_name}</h2>
                      {ag.is_verified && <ShieldCheck className="h-4 w-4 text-emerald-500" />}
                    </div>
                    <p className="text-xs font-semibold text-blue-600">{ag.agency_name}</p>
                    <div className="mt-1 flex items-center gap-1 text-xs font-bold text-amber-500">
                      <Star className="h-3.5 w-3.5 fill-current" /> {ag.rating} ({ag.review_count} reviews)
                    </div>
                  </div>
                </div>

                <p className="mt-4 text-xs leading-relaxed text-slate-600">{ag.bio}</p>

                <div className="mt-4 space-y-1.5 border-t border-slate-100 pt-3 text-xs text-slate-600">
                  <p className="flex items-center gap-2"><MapPin className="h-3.5 w-3.5 text-cyan-600" /> {ag.operating_cities}</p>
                  <p className="flex items-center gap-2"><Briefcase className="h-3.5 w-3.5 text-purple-600" /> {ag.experience_years} Years Experience • {ag.deals_closed} Deals Closed • {ag.listings_count} Listings</p>
                  {ag.rera_license_no && <p className="font-mono text-[11px] text-emerald-700">RERA: {ag.rera_license_no}</p>}
                </div>

                <div className="mt-4 grid grid-cols-2 gap-2">
                  <a href={`tel:${ag.phone}`} className="btn-outline-light !py-2 text-xs">
                    <Phone className="h-3.5 w-3.5 text-blue-600" /> Call
                  </a>
                  <a href={`mailto:${ag.email}`} className="btn-gradient-primary !py-2 text-xs">
                    <Mail className="h-3.5 w-3.5" /> Email
                  </a>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
