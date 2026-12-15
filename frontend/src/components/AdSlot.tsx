"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ExternalLink, Megaphone } from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";

interface AdSlotProps {
  placement: string;
  regionId?: number;
  localityId?: number;
  variant?: "banner" | "sidebar";
}

export default function AdSlot({ placement, regionId, localityId, variant = "banner" }: AdSlotProps) {
  const [ads, setAds] = useState<any[]>([]);

  useEffect(() => {
    const qs = new URLSearchParams({ placement, limit: variant === "sidebar" ? "2" : "1" });
    if (regionId) qs.set("region_id", String(regionId));
    if (localityId) qs.set("locality_id", String(localityId));

    apiFetch(`/ads/public?${qs.toString()}`)
      .then((res) => {
        const list = Array.isArray(res) ? res : [];
        setAds(list);
        list.forEach((ad: any) => {
          apiFetch(`/ads/${ad.id}/track`, {
            method: "POST",
            body: JSON.stringify({ event_type: "impression" }),
          }).catch(() => {});
        });
      })
      .catch(() => {});
  }, [placement, regionId, localityId, variant]);

  if (ads.length === 0) return null;

  const trackClick = (adId: number) => {
    apiFetch(`/ads/${adId}/track`, {
      method: "POST",
      body: JSON.stringify({ event_type: "click" }),
    }).catch(() => {});
  };

  if (variant === "sidebar") {
    return (
      <div className="space-y-4">
        {ads.map((ad) => (
          <div key={ad.id} className="card-premium overflow-hidden border-indigo-100">
            <div className="flex items-center justify-between bg-slate-50 px-3.5 py-2 text-[10px] font-bold uppercase tracking-wider text-slate-500">
              <span className="inline-flex items-center gap-1"><Megaphone className="h-3 w-3 text-indigo-500" /> Sponsored Advertisement</span>
              <Link href="/advertise" className="text-blue-600 hover:underline">Advertise Here</Link>
            </div>
            {ad.image_url && (
              <img src={resolveImageUrl(ad.image_url)} alt={ad.title} className="h-36 w-full object-cover" />
            )}
            <div className="p-4">
              <p className="text-[11px] font-bold text-indigo-600">{ad.business_name}</p>
              <h4 className="mt-0.5 text-sm font-extrabold text-slate-900">{ad.title}</h4>
              <p className="mt-1 text-xs leading-relaxed text-slate-600 line-clamp-2">{ad.description}</p>
              <a
                href={ad.destination_url}
                target={ad.destination_url.startsWith("http") ? "_blank" : "_self"}
                rel="noopener noreferrer"
                onClick={() => trackClick(ad.id)}
                className="btn-gradient-primary mt-3 w-full !py-2 text-xs"
              >
                Explore Offer <ExternalLink className="h-3.5 w-3.5" />
              </a>
            </div>
          </div>
        ))}
      </div>
    );
  }

  const ad = ads[0];
  return (
    <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
      <div className="relative overflow-hidden rounded-3xl border border-blue-100 bg-gradient-to-r from-blue-50 via-white to-purple-50 shadow-card">
        <div className="grid items-center md:grid-cols-12">
          {ad.image_url && (
            <div className="h-44 md:col-span-4 md:h-full overflow-hidden">
              <img src={resolveImageUrl(ad.image_url)} alt={ad.title} className="h-full w-full object-cover" />
            </div>
          )}
          <div className={`p-6 sm:p-8 ${ad.image_url ? "md:col-span-8" : "md:col-span-12"}`}>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-0.5 text-[10px] font-extrabold uppercase tracking-wider text-indigo-700">
                <Megaphone className="h-3 w-3" /> Sponsored • {ad.business_name}
              </span>
              <Link href="/advertise" className="text-xs font-semibold text-slate-500 hover:text-blue-600">
                Advertise With INDIAN HOMES →
              </Link>
            </div>
            <h3 className="mt-3 text-xl font-extrabold text-slate-900 sm:text-2xl">{ad.title}</h3>
            <p className="mt-1.5 text-sm text-slate-600">{ad.description}</p>
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <a
                href={ad.destination_url}
                target={ad.destination_url.startsWith("http") ? "_blank" : "_self"}
                rel="noopener noreferrer"
                onClick={() => trackClick(ad.id)}
                className="btn-gradient-primary"
              >
                View Campaign <ExternalLink className="h-4 w-4" />
              </a>
              <span className="text-xs font-semibold text-slate-500">Target: {ad.target_region_name}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
