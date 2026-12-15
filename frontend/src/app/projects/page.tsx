"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Building2, MapPin, ShieldCheck, Sparkles, ArrowRight } from "lucide-react";
import { apiFetch } from "@/lib/api";
import PropertyCard, { PropertySummary } from "@/components/PropertyCard";
import { fetchBengaluruRegions, BengaluruRegion } from "@/lib/locations";

interface BuilderItem {
  id: number;
  company_name: string;
  rera_registration: string;
  projects_completed: number;
  description: string;
  website?: string;
}

export default function ProjectsPage() {
  const [projects, setProjects] = useState<PropertySummary[]>([]);
  const [builders, setBuilders] = useState<BuilderItem[]>([]);
  const [regions, setRegions] = useState<BengaluruRegion[]>([]);
  const [selectedRegion, setSelectedRegion] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchBengaluruRegions().then(setRegions).catch(() => {});
    apiFetch("/builders").then(setBuilders).catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    const params = new URLSearchParams({ is_recently_launched: "true", page_size: "24" });
    if (selectedRegion) params.set("region_slug", selectedRegion);
    apiFetch(`/properties/bengaluru?${params.toString()}`)
      .then((res) => setProjects(res.items || []))
      .catch(() => setProjects([]))
      .finally(() => setLoading(false));
  }, [selectedRegion]);

  return (
    <div className="min-h-screen bg-[var(--color-background)] text-[var(--color-text)] pb-20">
      {/* Header Banner */}
      <section
        className="border-b py-12 sm:py-16"
        style={{ backgroundColor: "var(--color-surface)", borderColor: "var(--color-border)" }}
      >
        <div className="mx-auto w-full max-w-[1440px] px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-end justify-between gap-6">
            <div>
              <span
                className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold uppercase tracking-wider"
                style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-card)", color: "var(--color-accent)" }}
              >
                <Sparkles className="h-3.5 w-3.5" /> Bengaluru New Launches
              </span>
              <h1 className="mt-3 text-3xl font-extrabold tracking-tight sm:text-5xl">
                Newly Launched Projects in Bengaluru
              </h1>
              <p className="mt-2 max-w-2xl text-sm sm:text-base text-[var(--color-text-muted)]">
                Discover RERA-ready residential communities, luxury villas, and flagship developments across North, South,
                East, West &amp; Central Bengaluru.
              </p>
            </div>
            <Link href="/post-property" className="btn-gradient-primary">
              List Your New Project FREE <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          {/* Region Filter Pills */}
          <div className="mt-7 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setSelectedRegion("")}
              className={`rounded-full px-4 py-2 text-xs font-bold transition ${
                selectedRegion === "" ? "btn-gradient-primary !rounded-full" : "btn-outline-light !rounded-full"
              }`}
            >
              All Bengaluru Regions
            </button>
            {regions.map((r) => (
              <button
                key={r.slug}
                type="button"
                onClick={() => setSelectedRegion(r.slug)}
                className={`rounded-full px-4 py-2 text-xs font-bold transition ${
                  selectedRegion === r.slug ? "btn-gradient-primary !rounded-full" : "btn-outline-light !rounded-full"
                }`}
              >
                {r.name}
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* Projects Grid */}
      <section className="mx-auto w-full max-w-[1440px] px-4 py-12 sm:px-6 lg:px-8">
        <div className="mb-6 flex items-center justify-between">
          <h2 className="text-xl font-extrabold sm:text-2xl">
            Featured New Launches ({projects.length})
          </h2>
          <Link href="/properties?listing_type=buy" className="text-xs font-bold hover:underline" style={{ color: "var(--color-primary)" }}>
            Browse All Buy Listings →
          </Link>
        </div>

        {loading ? (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <div key={n} className="card-premium h-80 animate-pulse" />
            ))}
          </div>
        ) : projects.length === 0 ? (
          <div className="card-premium p-12 text-center">
            <Building2 className="mx-auto h-10 w-10 opacity-40" />
            <p className="mt-3 text-base font-bold">No newly launched projects in this region yet</p>
            <p className="mt-1 text-sm text-[var(--color-text-muted)]">Try selecting All Bengaluru Regions to view all launches.</p>
          </div>
        ) : (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {projects.map((p) => (
              <PropertyCard key={p.id} property={p} />
            ))}
          </div>
        )}
      </section>

      {/* Top Builders */}
      {builders.length > 0 && (
        <section className="mx-auto w-full max-w-[1440px] px-4 py-8 sm:px-6 lg:px-8">
          <div className="mb-6 flex items-center justify-between">
            <div>
              <h2 className="text-xl font-extrabold sm:text-2xl">Trusted Bengaluru Developers</h2>
              <p className="text-sm text-[var(--color-text-muted)]">Leading builders shaping Bengaluru&apos;s skyline</p>
            </div>
            <Link href="/builders" className="text-xs font-bold hover:underline" style={{ color: "var(--color-primary)" }}>
              All Builders →
            </Link>
          </div>
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {builders.slice(0, 6).map((b) => (
              <div key={b.id} className="card-premium p-6 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-base font-extrabold">{b.company_name}</h3>
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-bold text-emerald-600">
                      <ShieldCheck className="h-3 w-3" /> RERA
                    </span>
                  </div>
                  <p className="mt-2 text-xs text-[var(--color-text-muted)] line-clamp-3">{b.description}</p>
                </div>
                <div className="mt-4 flex items-center justify-between border-t pt-3 text-xs font-semibold" style={{ borderColor: "var(--color-border)" }}>
                  <span className="inline-flex items-center gap-1 text-[var(--color-text-muted)]">
                    <MapPin className="h-3.5 w-3.5" style={{ color: "var(--color-accent)" }} /> {b.projects_completed}+ Projects
                  </span>
                  <Link href="/contact" className="font-bold hover:underline" style={{ color: "var(--color-primary)" }}>
                    Enquire →
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
