"use client";

import React, { useMemo } from "react";
import Link from "next/link";
import { Compass, MapPin, ArrowRight } from "lucide-react";
import { BengaluruRegion, BengaluruLocality } from "@/lib/locations";
import { useLanguage } from "@/context/LanguageContext";

interface BengaluruLocationsSectionProps {
  regions: BengaluruRegion[];
  localities: BengaluruLocality[];
}

const REGION_DISPLAY_ORDER = ["north", "south", "east", "west", "central"];

const REGION_TITLES: Record<string, string> = {
  north: "North Bangalore",
  south: "South Bangalore",
  east: "East Bangalore",
  west: "West Bangalore",
  central: "Central Bangalore",
};

export default function BengaluruLocationsSection({
  regions,
  localities,
}: BengaluruLocationsSectionProps) {
  const { t } = useLanguage();
  const orderedRegions = useMemo(() => {
    const bySlug = new Map(regions.map((r) => [r.slug, r]));
    const ordered = REGION_DISPLAY_ORDER.map((slug) => bySlug.get(slug)).filter(
      (r): r is BengaluruRegion => Boolean(r)
    );
    const extras = regions.filter((r) => !REGION_DISPLAY_ORDER.includes(r.slug));
    return [...ordered, ...extras];
  }, [regions]);

  const localitiesByRegion = useMemo(() => {
    const map: Record<string, BengaluruLocality[]> = {};
    for (const loc of localities) {
      if (!map[loc.region_slug]) map[loc.region_slug] = [];
      map[loc.region_slug].push(loc);
    }
    return map;
  }, [localities]);

  return (
    <section
      className="py-14 transition-colors duration-300"
      style={{ backgroundColor: "var(--color-background)" }}
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p
              className="text-xs font-bold uppercase tracking-wider"
              style={{ color: "var(--color-accent)" }}
            >
              {t("homepage.exploreBengaluruLocations")}
            </p>
            <h2
              className="mt-1 text-2xl font-extrabold tracking-tight sm:text-3xl"
              style={{ color: "var(--color-text)" }}
            >
              {t("pages.homeWidgets.exploreLocationsTitle")}
            </h2>
          </div>
          <Link
            href="/properties/bengaluru"
            className="inline-flex items-center gap-1 text-sm font-bold hover:underline"
            style={{ color: "var(--color-primary)" }}
          >
            {t("homepage.viewAll")} <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        <div className="mt-7 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {orderedRegions.map((reg) => {
            const zoneLocalities = localitiesByRegion[reg.slug] || [];
            const featuredLocalities = zoneLocalities.slice(0, 6);
            const displayTitle = REGION_TITLES[reg.slug] || reg.name;

            return (
              <div
                key={reg.id}
                className="card-premium flex flex-col justify-between p-5 hover:shadow-card-hover"
                style={{
                  backgroundColor: "var(--color-card)",
                  borderColor: "var(--color-border)",
                }}
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h3
                        className="text-lg font-extrabold"
                        style={{ color: "var(--color-text)" }}
                      >
                        {displayTitle}
                      </h3>
                      <p
                        className="mt-1 inline-flex items-center gap-1.5 text-xs font-semibold"
                        style={{ color: "var(--color-text-muted)" }}
                      >
                        <Compass className="h-3.5 w-3.5" style={{ color: "var(--color-accent)" }} />
                        {reg.locality_count} Localities
                      </p>
                    </div>
                    <span
                      className="rounded-full border px-2.5 py-1 text-[11px] font-extrabold shrink-0"
                      style={{
                        backgroundColor: "var(--color-surface)",
                        borderColor: "var(--color-border)",
                        color: "var(--color-primary)",
                      }}
                    >
                      {t("pages.homeWidgets.listings", { count: reg.property_count || 0 })}
                    </span>
                  </div>

                  {featuredLocalities.length > 0 && (
                    <div className="mt-4 flex flex-wrap gap-1.5">
                      {featuredLocalities.map((loc) => (
                        <Link
                          key={loc.id}
                          href={`/properties?region_slug=${reg.slug}&locality_slug=${loc.slug}`}
                          className="inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-[11px] font-semibold transition hover:opacity-80"
                          style={{
                            backgroundColor: "var(--color-surface)",
                            borderColor: "var(--color-border)",
                            color: "var(--color-text)",
                          }}
                        >
                          <MapPin className="h-3 w-3 shrink-0" style={{ color: "var(--color-accent)" }} />
                          {loc.locality}
                        </Link>
                      ))}
                    </div>
                  )}
                </div>

                <div
                  className="mt-5 border-t pt-3.5 flex items-center justify-between"
                  style={{ borderColor: "var(--color-border)" }}
                >
                  <Link
                    href={`/properties/bengaluru/${reg.slug}`}
                    className="inline-flex items-center gap-1.5 text-xs font-extrabold hover:underline"
                    style={{ color: "var(--color-primary)" }}
                  >
                    {t("pages.homeWidgets.exploreZone")} <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                  {zoneLocalities.length > 6 && (
                    <span
                      className="text-[11px] font-medium"
                      style={{ color: "var(--color-text-muted)" }}
                    >
                      +{zoneLocalities.length - 6} more
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
