"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  BedDouble, Bath, Maximize2, MapPin, Heart, GitCompareArrows, ShieldCheck, Sparkles, CheckCircle2, AlertCircle,
} from "lucide-react";
import { resolveImageUrl } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

export interface PropertySummary {
  id: number;
  property_code: string;
  slug: string;
  title: string;
  listing_type: string;
  category: string;
  posted_by_type?: string;
  status: string;
  is_featured: boolean;
  is_luxury: boolean;
  is_recently_launched?: boolean;
  is_zero_brokerage?: boolean;
  is_verified: boolean;
  is_demo: boolean;
  city_name: string;
  region_name?: string;
  locality: string;
  state_name: string;
  price_inr: number;
  price_display: string;
  bedrooms: number;
  bathrooms: number;
  built_up_area_sqft: number;
  furnishing_status: string;
  rera_registered: boolean;
  primary_image: string;
  views_count?: number;
}

export default function PropertyCard({
  property,
  layout = "grid",
}: {
  property: PropertySummary;
  layout?: "grid" | "list";
}) {
  const { user, wishlistIds, compareIds, toggleWishlist, toggleCompare } = useAuth();
  const router = useRouter();
  const [imgSrc, setImgSrc] = useState(resolveImageUrl(property.primary_image));
  const [busy, setBusy] = useState(false);

  const isWishlisted = wishlistIds.includes(property.id);
  const isCompared = compareIds.includes(property.id);

  const handleWishlist = async (e: React.MouseEvent) => {
    e.preventDefault();
    if (!user) { router.push("/login"); return; }
    setBusy(true);
    try { await toggleWishlist(property.id); } finally { setBusy(false); }
  };

  const handleCompare = async (e: React.MouseEvent) => {
    e.preventDefault();
    if (!user) { router.push("/login"); return; }
    setBusy(true);
    try { await toggleCompare(property.id); } catch (err: any) { alert(err.message); } finally { setBusy(false); }
  };

  const categoryLabel = property.category.replace("_", " ").replace(/\b\w/g, (l) => l.toUpperCase());
  const listingBadge =
    property.listing_type === "rent"
      ? "For Rent"
      : property.listing_type === "pg"
      ? "PG / Co-Living"
      : property.listing_type === "flatmate"
      ? "Flatmate"
      : "For Sale";

  return (
    <div
      className={`card-premium group overflow-hidden hover:-translate-y-1 hover:shadow-card-hover ${
        layout === "list" ? "flex flex-col sm:flex-row" : "flex flex-col"
      }`}
    >
      <Link
        href={`/property/${property.slug}`}
        className={`relative block overflow-hidden bg-slate-100 ${
          layout === "list" ? "h-56 sm:h-auto sm:w-72 shrink-0" : "h-52 w-full"
        }`}
      >
        <img
          src={imgSrc}
          alt={property.title}
          loading="lazy"
          onError={() => setImgSrc("/placeholder-property.svg")}
          className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
        />

        {/* Top Badges */}
        <div className="absolute left-3 top-3 flex flex-wrap gap-1.5">
          <span className="rounded-full bg-gradient-to-r from-blue-600 to-indigo-600 px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-white shadow">
            {listingBadge}
          </span>
          {property.is_zero_brokerage && (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600 px-2.5 py-0.5 text-[11px] font-bold text-white shadow">
              <CheckCircle2 className="h-3 w-3" /> Zero Brokerage
            </span>
          )}
          {property.is_recently_launched && (
            <span className="rounded-full bg-purple-600 px-2.5 py-0.5 text-[11px] font-bold text-white shadow">
              New Launch
            </span>
          )}
          {property.is_demo ? (
            <span className="rounded-full bg-amber-500/95 px-2.5 py-0.5 text-[11px] font-bold text-white shadow-sm">
              DEMO
            </span>
          ) : property.is_verified ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500 px-2.5 py-0.5 text-[11px] font-bold text-white shadow-sm">
              <ShieldCheck className="h-3 w-3" /> Verified
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600/95 px-2.5 py-0.5 text-[11px] font-bold text-white shadow-sm">
              <CheckCircle2 className="h-3 w-3" /> Live Listing
            </span>
          )}
        </div>

        {/* Action buttons */}
        <div className="absolute right-3 top-3 flex gap-1.5">
          <button
            onClick={handleWishlist}
            disabled={busy}
            title="Save to Wishlist"
            className={`flex h-8 w-8 items-center justify-center rounded-full shadow-md transition ${
              isWishlisted ? "bg-rose-500 text-white" : "bg-white/95 text-slate-700 hover:bg-rose-50 hover:text-rose-600"
            }`}
          >
            <Heart className={`h-4 w-4 ${isWishlisted ? "fill-current" : ""}`} />
          </button>
          <button
            onClick={handleCompare}
            disabled={busy}
            title="Compare Property"
            className={`flex h-8 w-8 items-center justify-center rounded-full shadow-md transition ${
              isCompared ? "bg-purple-600 text-white" : "bg-white/95 text-slate-700 hover:bg-purple-50 hover:text-purple-600"
            }`}
          >
            <GitCompareArrows className="h-4 w-4" />
          </button>
        </div>

        {/* Price Overlay */}
        <div className="absolute bottom-3 left-3 rounded-xl bg-white/95 px-3 py-1.5 shadow-md backdrop-blur-sm">
          <p className="text-base font-extrabold text-blue-700">{property.price_display}</p>
        </div>
      </Link>

      <div className="flex flex-1 flex-col justify-between p-5">
        <div>
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 truncate">
              <MapPin className="h-3.5 w-3.5 shrink-0 text-cyan-600" />
              {property.locality}, {property.region_name || property.city_name}
            </span>
            <div className="flex items-center gap-1 shrink-0">
              {property.posted_by_type === "owner" && (
                <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-[10px] font-bold text-emerald-700 border border-emerald-200">
                  Owner
                </span>
              )}
              {property.rera_registered && (
                <span className="rounded-md bg-blue-50 px-2 py-0.5 text-[10px] font-bold text-blue-700 border border-blue-200">
                  RERA
                </span>
              )}
            </div>
          </div>

          <Link href={`/property/${property.slug}`} className="mt-2 block">
            <h3 className="line-clamp-2 text-base font-bold text-slate-900 transition-colors group-hover:text-blue-600">
              {property.title}
            </h3>
          </Link>

          <div className="mt-3.5 flex flex-wrap items-center gap-3.5 border-t border-slate-100 pt-3 text-xs font-semibold text-slate-600">
            {property.bedrooms > 0 && (
              <span className="inline-flex items-center gap-1">
                <BedDouble className="h-4 w-4 text-blue-500" /> {property.bedrooms} BHK
              </span>
            )}
            {property.bathrooms > 0 && (
              <span className="inline-flex items-center gap-1">
                <Bath className="h-4 w-4 text-purple-500" /> {property.bathrooms} Bath
              </span>
            )}
            <span className="inline-flex items-center gap-1">
              <Maximize2 className="h-4 w-4 text-cyan-600" /> {property.built_up_area_sqft.toLocaleString("en-IN")} sq.ft
            </span>
          </div>
        </div>

        <div className="mt-4 flex items-center justify-between pt-2">
          <span className="inline-flex items-center gap-1 text-xs font-medium capitalize text-slate-500">
            {property.is_luxury && <Sparkles className="h-3.5 w-3.5 text-orange-500" />}
            {categoryLabel}
          </span>
          <Link href={`/property/${property.slug}`} className="text-xs font-bold text-blue-600 transition hover:text-purple-600">
            View Details →
          </Link>
        </div>
      </div>
    </div>
  );
}
