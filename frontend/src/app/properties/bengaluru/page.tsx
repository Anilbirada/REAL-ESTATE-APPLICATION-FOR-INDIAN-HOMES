"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { MapPin, ArrowRight, Compass } from "lucide-react";
import { BengaluruRegion, fetchBengaluruRegions } from "@/lib/locations";

export default function BengaluruDirectoryPage() {
  const [regions, setRegions] = useState<BengaluruRegion[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchBengaluruRegions(true)
      .then(setRegions)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="min-h-screen bg-slate-50/60 pb-16">
      <div className="border-b border-slate-200 bg-white py-10">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-blue-600">Karnataka • India</p>
            <h1 className="mt-1 text-3xl font-extrabold text-slate-900">Bengaluru Real Estate Directory</h1>
            <p className="mt-1 text-sm text-slate-600">
              Browse all 5 Bengaluru regions and 109 localities with live property counts
            </p>
          </div>
          <Link href="/properties" className="btn-gradient-primary">
            Open Advanced Search <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </div>

      <div className="mx-auto mt-10 max-w-7xl px-4 sm:px-6 lg:px-8 space-y-8">
        {loading ? (
          <div className="h-72 animate-pulse rounded-2xl bg-slate-200" />
        ) : (
          regions.map((reg) => (
            <div key={reg.id} className="card-premium p-6">
              <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 pb-4">
                <div>
                  <h2 className="flex items-center gap-2 text-xl font-extrabold text-slate-900">
                    <Compass className="h-5 w-5 text-blue-600" /> {reg.name}
                  </h2>
                  <p className="mt-1 text-xs text-slate-600">{reg.description}</p>
                </div>
                <Link href={`/properties/bengaluru/${reg.slug}`} className="btn-gradient-primary !py-2 text-xs">
                  View All {reg.property_count} Properties <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>

              <div className="mt-4 grid grid-cols-2 gap-2.5 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
                {reg.localities?.map((loc) => (
                  <Link
                    key={loc.id}
                    href={`/properties/bengaluru/${loc.slug}`}
                    className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50/60 px-3 py-2.5 text-xs transition hover:border-blue-400 hover:bg-blue-50/70"
                  >
                    <span className="font-semibold text-slate-800 truncate">
                      <MapPin className="mr-1 inline h-3 w-3 text-cyan-600" />
                      {loc.locality}
                    </span>
                    <span className="ml-1 rounded-full bg-white px-2 py-0.5 text-[10px] font-bold text-blue-700 border border-slate-200">
                      {loc.property_count}
                    </span>
                  </Link>
                ))}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
