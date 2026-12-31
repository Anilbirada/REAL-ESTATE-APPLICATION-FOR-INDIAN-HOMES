"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  BedDouble, Bath, Maximize2, MapPin, Heart, ShieldCheck, Sparkles, CheckCircle2, Calendar,
} from "lucide-react";
import { resolveImageUrl } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import TranslatedText from "@/components/TranslatedText";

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
  is_company_managed?: boolean;
  is_resale?: boolean;
  building_age?: string | null;
  is_verified: boolean;
  is_demo: boolean;
  city_name: string;
  region_name?: string;
  locality: string;
  state_name: string;
  price_inr: number;
  price_display: string;
  bedrooms: number;
  room_configuration?: string | null;
  bathrooms: number;
  built_up_area_sqft: number;
  furnishing_status: string;
  rera_registered: boolean;
  primary_image: string;
  views_count?: number;
  public_contact?: {
    type: string;
    display_label: string;
    role_subtitle: string;
    name: string;
    cta_label: string;
  } | null;
}

function optimizeCardImageUrl(url: string): string {
  const resolved = resolveImageUrl(url);
  if (resolved.includes("images.unsplash.com")) {
    return resolved
      .replace(/([?&])w=\d+/, "$1w=600")
      .replace(/([?&])q=\d+/, "$1q=75") + (resolved.includes("fm=") ? "" : "&fm=webp");
  }
  return resolved;
}

function PropertyCard({
  property,
  layout = "grid",
  priority = false,
}: {
  property: PropertySummary;
  layout?: "grid" | "list";
  priority?: boolean;
}) {
  const { user, wishlistIds, toggleWishlist } = useAuth();
  const { t } = useLanguage();
  const router = useRouter();
  const imgRef = useRef<HTMLImageElement | null>(null);
  const [imgSrc, setImgSrc] = useState(() => optimizeCardImageUrl(property.primary_image));
  const [imgLoaded, setImgLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [toast, setToast] = useState("");

  useEffect(() => {
    const nextSrc = optimizeCardImageUrl(property.primary_image);
    setImgSrc(nextSrc);
    if (imgRef.current && imgRef.current.complete && imgRef.current.naturalWidth > 0) {
      setImgLoaded(true);
    } else {
      setImgLoaded(false);
    }
  }, [property.primary_image]);

  const isWishlisted = wishlistIds.includes(property.id);

  const handleWishlist = async (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    if (!user) {
      if (typeof window !== "undefined") {
        sessionStorage.setItem("ih_pending_wishlist_id", String(property.id));
      }
      router.push("/login");
      return;
    }
    setBusy(true);
    try {
      const saved = await toggleWishlist(property.id);
      setToast(saved ? "Saved to Wishlist" : "Removed from Wishlist");
      setTimeout(() => setToast(""), 2000);
    } catch (err: any) {
      setToast(err?.message || "Could not update wishlist");
      setTimeout(() => setToast(""), 2500);
    } finally {
      setBusy(false);
    }
  };

  const categoryLabel = property.category.replace("_", " ").replace(/\b\w/g, (l) => l.toUpperCase());
  const listingBadge =
    property.listing_type === "rent"
      ? t("properties.forRent")
      : property.listing_type === "pg"
      ? t("properties.pgColiving")
      : property.listing_type === "flatmate"
      ? t("properties.flatmate")
      : t("properties.forSale");

  return (
    <div
      className={`card-premium group overflow-hidden hover:-translate-y-1 hover:shadow-card-hover ${
        layout === "list" ? "flex flex-col sm:flex-row" : "flex flex-col"
      }`}
    >
      <Link
        href={`/property/${property.slug}`}
        className={`relative block overflow-hidden bg-[var(--color-surface)] ${
          layout === "list" ? "h-56 sm:h-auto sm:w-72 shrink-0" : "h-52 w-full"
        }`}
      >
        {!imgLoaded && (
          <div className="pointer-events-none absolute inset-0 animate-pulse bg-slate-200/80" aria-hidden="true" />
        )}
        <img
          ref={imgRef}
          src={imgSrc}
          alt={property.title}
          loading={priority ? "eager" : "lazy"}
          fetchPriority={priority ? "high" : "auto"}
          decoding="async"
          onLoad={() => setImgLoaded(true)}
          onError={() => {
            if (imgSrc !== "/placeholder-property.svg") {
              setImgSrc("/placeholder-property.svg");
            }
            setImgLoaded(true);
          }}
          className="relative z-[1] h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
        />

        {/* Subtle bottom gradient for crisp price legibility */}
        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-black/55 to-transparent" />

        {/* Top Badges */}
        <div className="absolute left-3 right-20 top-3 flex flex-wrap gap-1.5">
          <span
            className="rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wide text-white shadow"
            style={{ backgroundImage: "linear-gradient(135deg, var(--color-btn-from), var(--color-btn-via))" }}
          >
            {listingBadge}
          </span>
          {property.is_company_managed && (
            <span className="rounded-full bg-gradient-to-r from-[#0F2952] to-[#1E40AF] px-2.5 py-0.5 text-[11px] font-extrabold text-amber-300 shadow">
              {t("common.nav.managedByUs")}
            </span>
          )}
          {property.is_resale && (
            <span className="rounded-full bg-amber-600 px-2.5 py-0.5 text-[11px] font-bold text-white shadow">
              {t("properties.resale")}
            </span>
          )}
          {property.is_zero_brokerage && (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600 px-2.5 py-0.5 text-[11px] font-bold text-white shadow">
              <CheckCircle2 className="h-3 w-3" /> {t("properties.zeroBrokerage")}
            </span>
          )}
          {property.is_recently_launched && (
            <span className="rounded-full bg-purple-600 px-2.5 py-0.5 text-[11px] font-bold text-white shadow">
              {t("properties.newLaunch")}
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
          ) : null}
        </div>

        {/* Action buttons */}
        <div className="absolute right-3 top-3 flex gap-1.5">
          <button
            type="button"
            onClick={handleWishlist}
            disabled={busy}
            title={isWishlisted ? "Remove from Wishlist" : "Save to Wishlist"}
            aria-label={isWishlisted ? "Remove from Wishlist" : "Save to Wishlist"}
            aria-pressed={isWishlisted}
            data-testid={`wishlist-btn-${property.id}`}
            className={`flex h-8 w-8 items-center justify-center rounded-full shadow-md transition ${
              isWishlisted ? "bg-rose-500 text-white scale-105" : "bg-white/95 text-slate-800 hover:bg-rose-50 hover:text-rose-600"
            }`}
          >
            <Heart className={`h-4 w-4 ${isWishlisted ? "fill-current" : ""}`} />
          </button>
        </div>

        {toast && (
          <div className="absolute right-3 top-13 mt-1 rounded-lg bg-slate-900/90 px-2.5 py-1 text-[11px] font-bold text-white shadow-lg">
            {toast}
          </div>
        )}

        {/* Price Overlay */}
        <div
          className="absolute bottom-3 left-3 rounded-xl px-3 py-1.5 shadow-lg backdrop-blur-md border"
          style={{
            backgroundColor: "var(--color-card)",
            borderColor: "var(--color-border)",
          }}
        >
          <p className="text-base font-extrabold" style={{ color: "var(--color-primary)" }}>
            {property.price_display}
          </p>
        </div>
      </Link>

      <div className="flex flex-1 flex-col justify-between p-5">
        <div>
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1 text-xs font-medium truncate" style={{ color: "var(--color-text-muted)" }}>
              <MapPin className="h-3.5 w-3.5 shrink-0" style={{ color: "var(--color-accent)" }} />
              {property.locality}, {property.region_name || property.city_name}
            </span>
            <div className="flex items-center gap-1 shrink-0">
              {property.public_contact?.type === "agent" ? (
                <span className="rounded-md bg-indigo-500/15 px-2 py-0.5 text-[10px] font-bold text-indigo-700 border border-indigo-500/30">
                  Agent: {property.public_contact.name}
                </span>
              ) : property.posted_by_type === "owner" ? (
                <span className="rounded-md bg-emerald-500/15 px-2 py-0.5 text-[10px] font-bold text-emerald-600 border border-emerald-500/30">
                  Owner
                </span>
              ) : null}
              {property.rera_registered && (
                <span className="rounded-md bg-blue-500/15 px-2 py-0.5 text-[10px] font-bold text-blue-600 border border-blue-500/30">
                  RERA
                </span>
              )}
            </div>
          </div>

          <Link href={`/property/${property.slug}`} className="mt-2 block">
            <h3
              className="line-clamp-2 text-base font-bold transition-colors group-hover:opacity-85"
              style={{ color: "var(--color-text)" }}
            >
              <TranslatedText text={property.title} />
            </h3>
          </Link>

          <div
            className="mt-3.5 flex flex-wrap items-center gap-3.5 border-t pt-3 text-xs font-semibold"
            style={{ borderColor: "var(--color-border)", color: "var(--color-text-muted)" }}
          >
            {(property.room_configuration || property.bedrooms > 0) && (
              <span className="inline-flex items-center gap-1">
                <BedDouble className="h-4 w-4" style={{ color: "var(--color-primary)" }} />{" "}
                {property.room_configuration || `${property.bedrooms} BHK`}
              </span>
            )}
            {property.bathrooms > 0 && (
              <span className="inline-flex items-center gap-1">
                <Bath className="h-4 w-4" style={{ color: "var(--color-secondary)" }} /> {property.bathrooms} Bath
              </span>
            )}
            <span className="inline-flex items-center gap-1">
              <Maximize2 className="h-4 w-4" style={{ color: "var(--color-accent)" }} /> {property.built_up_area_sqft.toLocaleString("en-IN")} sq.ft
            </span>
            {property.furnishing_status && (
              <span className="capitalize">
                {property.furnishing_status.replace(/_/g, " ")}
              </span>
            )}
            {property.building_age && (
              <span className="inline-flex items-center gap-1">
                <Calendar className="h-3.5 w-3.5" style={{ color: "var(--color-accent)" }} /> {property.building_age}
              </span>
            )}
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 pt-2">
          <span className="inline-flex items-center gap-1 text-xs font-medium capitalize" style={{ color: "var(--color-text-muted)" }}>
            {property.is_luxury && <Sparkles className="h-3.5 w-3.5" style={{ color: "var(--color-accent)" }} />}
            {categoryLabel}
          </span>
          <Link
            href={`/property/${property.slug}`}
            className="btn-gradient-primary !px-3.5 !py-1.5 text-xs font-bold"
          >
            {t("common.actions.viewDetails")}
          </Link>
        </div>
      </div>
    </div>
  );
}

export default React.memo(PropertyCard);
