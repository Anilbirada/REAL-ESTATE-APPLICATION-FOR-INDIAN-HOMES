"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { MapPin, Compass, AlertCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import PropertyCard from "@/components/PropertyCard";
import PropertyMap from "@/components/PropertyMap";

const REGION_SLUGS = new Set(["north", "south", "east", "west", "central"]);

export default function BengaluruRegionOrLocalityPage() {
  const { slug } = useParams<{ slug: string }>();
  const isRegion = REGION_SLUGS.has((slug || "").toLowerCase());

  const [data, setData] = useState<any>(null);
  const [listingType, setListingType] = useState("");
  const [category, setCategory] = useState("");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!slug) return;
    setLoading(true);
    setError("");
    const qs = new URLSearchParams();
    if (listingType) qs.set("listing_type", listingType);
    if (category) qs.set("category", category);
    if (minPrice) qs.set("min_price", minPrice);
    if (maxPrice) qs.set("max_price", maxPrice);
    qs.set("page_size", "24");

    const endpoint = isRegion
      ? `/properties/bengaluru/region/${slug}?${qs.toString()}`
      : `/properties/bengaluru/locality/${slug}?${qs.toString()}`;

    apiFetch(endpoint)
      .then(setData)
      .catch((e) => setError(e.message || "Location not found"))
      .finally(() => setLoading(false));
  }, [slug, isRegion, listingType, category, minPrice, maxPrice]);

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-12">
        <div className="h-64 animate-pulse rounded-3xl bg-slate-100" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center">
        <h1 className="text-2xl font-bold text-slate-900">Bengaluru Location Not Found</h1>
        <p className="mt-2 text-sm text-slate-600">{error}</p>
        <Link href="/properties/bengaluru" className="btn-gradient-primary mt-6">
          Browse All Bengaluru Regions &amp; Localities
        </Link>
      </div>
    );
  }

  const title = isRegion ? data.region?.name : `${data.locality?.locality}, Bengaluru`;
  const subtitle = isRegion
    ? data.region?.description
    : `${data.locality?.region_name} • PIN ${data.locality?.pincode}`;
  const lat = isRegion ? data.region?.latitude : data.locality?.latitude;
  const lng = isRegion ? data.region?.longitude : data.locality?.longitude;

  return (
    <div className="min-h-screen bg-slate-50/60 pb-16">
      {/* Header */}
      <div className="border-b border-slate-200 bg-white py-10">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-500">
            <Link href="/" className="hover:text-blue-600">Home</Link>
            <span>/</span>
            <Link href="/properties/bengaluru" className="hover:text-blue-600">Bengaluru</Link>
            {!isRegion && data.locality?.region_slug && (
              <>
                <span>/</span>
                <Link href={`/properties/bengaluru/${data.locality.region_slug}`} className="hover:text-blue-600">
                  {data.locality.region_name}
                </Link>
              </>
            )}
            <span>/</span>
            <span className="text-slate-900">{title}</span>
          </div>

          <div className="mt-4 flex flex-wrap items-end justify-between gap-4">
            <div>
              <h1 className="text-3xl font-extrabold text-slate-900 sm:text-4xl">{title}</h1>
              <p className="mt-1.5 text-sm text-slate-600">{subtitle}</p>
            </div>
            <div className="rounded-2xl bg-blue-50 px-4 py-2.5 text-right border border-blue-100">
              <p className="text-2xl font-extrabold text-blue-700">{data.total}</p>
              <p className="text-[11px] font-bold uppercase text-blue-600">Active Listings</p>
            </div>
          </div>

          {!isRegion && data.locality?.is_peripheral && (
            <div className="mt-4 flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs font-semibold text-amber-900">
              <AlertCircle className="h-4 w-4 shrink-0 text-amber-600" />
              Peripheral Bengaluru Real Estate Corridor — {data.locality.locality} is covered as part of extended Bengaluru market coverage outside the core BBMP municipal boundary.
            </div>
          )}

          {/* Quick Filters Bar */}
          <div className="mt-6 flex flex-wrap items-center gap-2.5">
            {[
              { label: "All", lt: "", cat: "" },
              { label: "Buy", lt: "buy", cat: "" },
              { label: "Rent", lt: "rent", cat: "" },
              { label: "Commercial", lt: "", cat: "commercial" },
              { label: "Apartments", lt: "", cat: "apartment" },
              { label: "Villas", lt: "", cat: "villa" },
              { label: "Independent Houses", lt: "", cat: "independent_house" },
              { label: "Plots", lt: "", cat: "plot" },
            ].map((f) => {
              const active = listingType === f.lt && category === f.cat;
              return (
                <button
                  key={f.label}
                  onClick={() => { setListingType(f.lt); setCategory(f.cat); }}
                  className={`rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                    active
                      ? "bg-gradient-to-r from-blue-600 to-purple-600 text-white shadow-sm"
                      : "border border-slate-200 bg-white text-slate-700 hover:border-blue-300"
                  }`}
                >
                  {f.label}
                </button>
              );
            })}

            <div className="ml-auto flex items-center gap-2">
              <input
                type="number"
                value={minPrice}
                onChange={(e) => setMinPrice(e.target.value)}
                placeholder="Min ₹"
                className="input-premium !w-28 !py-1.5 text-xs"
              />
              <input
                type="number"
                value={maxPrice}
                onChange={(e) => setMaxPrice(e.target.value)}
                placeholder="Max ₹"
                className="input-premium !w-28 !py-1.5 text-xs"
              />
            </div>
          </div>
        </div>
      </div>

      <div className="mx-auto mt-8 max-w-7xl px-4 sm:px-6 lg:px-8 space-y-10">
        {/* Region's Localities Strip */}
        {isRegion && data.localities?.length > 0 && (
          <div className="card-premium p-5">
            <h2 className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <Compass className="h-4 w-4 text-blue-600" /> Localities in {data.region.name} ({data.localities.length})
            </h2>
            <div className="mt-3 flex flex-wrap gap-2">
              {data.localities.map((loc: any) => (
                <Link
                  key={loc.id}
                  href={`/properties/bengaluru/${loc.slug}`}
                  className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:bg-blue-50 hover:text-blue-700"
                >
                  <MapPin className="h-3 w-3 text-cyan-600" />
                  {loc.locality}
                  <span className="rounded-full bg-white px-1.5 text-[10px] font-bold text-blue-700">
                    {loc.property_count}
                  </span>
                </Link>
              ))}
            </div>
          </div>
        )}

        {/* Property Cards */}
        {data.items?.length === 0 ? (
          <div className="card-premium p-12 text-center">
            <p className="text-lg font-bold text-slate-900">No properties matched these filters in {title}</p>
            <button
              onClick={() => { setListingType(""); setCategory(""); setMinPrice(""); setMaxPrice(""); }}
              className="btn-gradient-primary mt-4"
            >
              Reset Filters
            </button>
          </div>
        ) : (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {data.items.map((prop: any) => <PropertyCard key={prop.id} property={prop} />)}
          </div>
        )}

        {/* Map & Related Localities */}
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <PropertyMap latitude={lat} longitude={lng} title={title} address={`${title}, Karnataka`} />
          </div>
          <div className="card-premium p-5 lg:col-span-5">
            <h2 className="text-base font-bold text-slate-900">
              {isRegion ? "Explore Other Bengaluru Regions" : `Related Localities in ${data.locality?.region_name}`}
            </h2>
            <div className="mt-4 flex flex-wrap gap-2">
              {isRegion
                ? ["north", "south", "east", "west", "central"]
                    .filter((s) => s !== slug)
                    .map((s) => (
                      <Link
                        key={s}
                        href={`/properties/bengaluru/${s}`}
                        className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-xs font-bold capitalize text-slate-700 hover:border-blue-400 hover:bg-blue-50 hover:text-blue-700"
                      >
                        {s} Bengaluru →
                      </Link>
                    ))
                : data.related_localities?.map((rl: any) => (
                    <Link
                      key={rl.id}
                      href={`/properties/bengaluru/${rl.slug}`}
                      className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:bg-blue-50 hover:text-blue-700"
                    >
                      {rl.locality} ({rl.pincode})
                    </Link>
                  ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
