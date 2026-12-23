"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, CheckCircle2, PlusCircle, Search, ShieldCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useSiteConfig } from "@/context/SiteConfigContext";
import { useLanguage } from "@/context/LanguageContext";
import {
  BengaluruRegion,
  BengaluruLocality,
  fetchBengaluruRegions,
  fetchBengaluruLocalities,
} from "@/lib/locations";
import dynamic from "next/dynamic";
import PropertyCard, { PropertySummary } from "@/components/PropertyCard";
import PropertySearchBar from "@/components/home/PropertySearchBar";
import CategoryBrowseSection from "@/components/home/CategoryBrowseSection";

const BengaluruLocationsSection = dynamic(() => import("@/components/home/BengaluruLocationsSection"));
const ShortTermStaysSection = dynamic(() => import("@/components/home/ShortTermStaysSection"));
const ListPropertyCTA = dynamic(() => import("@/components/home/ListPropertyCTA"));
const AiPropertySearchBar = dynamic(() => import("@/components/home/AiPropertySearchBar"));
const SmartRecommendationsSection = dynamic(() => import("@/components/home/SmartRecommendationsSection"));

export default function HomePage() {
  const { config } = useSiteConfig();
  const { t } = useLanguage();

  const [regions, setRegions] = useState<BengaluruRegion[]>([]);
  const [allLocalities, setAllLocalities] = useState<BengaluruLocality[]>([]);
  const [featuredProps, setFeaturedProps] = useState<PropertySummary[]>([]);
  const [companyManagedProps, setCompanyManagedProps] = useState<PropertySummary[]>([]);
  const [resaleProps, setResaleProps] = useState<PropertySummary[]>([]);
  const [zeroBrokerage, setZeroBrokerage] = useState<PropertySummary[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;

    async function loadHomepageData() {
      try {
        const [regRes, locRes, featRes, cmRes, rsRes, zbRes] = await Promise.all([
          fetchBengaluruRegions(false).catch(() => []),
          fetchBengaluruLocalities().catch(() => []),
          apiFetch("/properties/bengaluru?featured=true&page_size=6").catch(() => ({ items: [] })),
          apiFetch("/properties/bengaluru?company_managed=true&page_size=3").catch(() => ({ items: [] })),
          apiFetch("/properties/bengaluru?is_resale=true&page_size=3").catch(() => ({ items: [] })),
          apiFetch("/properties/bengaluru?zero_brokerage=true&page_size=3").catch(() => ({ items: [] })),
        ]);

        if (cancelled) return;

        let featuredItems: PropertySummary[] = featRes?.items || [];
        if (featuredItems.length === 0) {
          const fallbackRes = await apiFetch("/properties/bengaluru?page_size=6").catch(() => ({
            items: [],
          }));
          featuredItems = fallbackRes?.items || [];
        }

        setRegions(regRes || []);
        setAllLocalities(locRes || []);
        setFeaturedProps(featuredItems);
        setCompanyManagedProps(cmRes?.items || []);
        setResaleProps(rsRes?.items || []);
        setZeroBrokerage(zbRes?.items || []);
      } catch (err) {
        console.error(err);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    loadHomepageData();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div
      className="w-full transition-colors duration-300"
      style={{
        backgroundColor: "var(--color-background)",
        color: "var(--color-text)",
      }}
    >
      {/* WELCOME / INTRODUCTION & PROPERTY SEARCH SECTION */}
      <section
        className="border-b py-10 sm:py-14 transition-colors duration-300"
        style={{
          backgroundColor: "var(--color-surface)",
          borderColor: "var(--color-border)",
        }}
      >
        <div className="mx-auto w-full max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="max-w-3xl">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 px-3 py-1 text-xs font-extrabold uppercase tracking-wider text-white shadow-sm">
                {t("homepage.zeroBrokerageBadge")}
              </span>
              <span
                className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold"
                style={{
                  backgroundColor: "var(--color-card)",
                  borderColor: "var(--color-border)",
                  color: "var(--color-primary)",
                }}
              >
                {config.brand_name} • {t("homepage.dealDirectly")}
              </span>
            </div>

            <h1
              className="mt-4 text-3xl font-extrabold leading-tight tracking-tight sm:text-4xl lg:text-5xl"
              style={{ color: "var(--color-text)" }}
            >
              {t("homepage.heroTitle")}
            </h1>

            <p
              className="mt-3 text-base leading-relaxed sm:text-lg"
              style={{ color: "var(--color-text-muted)" }}
            >
              {t("homepage.heroSubtitle")}
            </p>

            <div className="mt-5 flex flex-wrap items-center gap-3">
              <a
                href="#easy-property-search"
                className="btn-gradient-primary !px-6 !py-3 text-sm font-extrabold shadow-md"
              >
                <Search className="h-4 w-4" />
                {t("homepage.searchButton")}
              </a>
              <Link
                href="/post-property"
                className="btn-gradient-emerald !px-6 !py-3 text-sm font-extrabold shadow-md"
              >
                <PlusCircle className="h-4 w-4" />
                {t("homepage.postPropertyFreeCta")}
              </Link>
            </div>

            <div className="mt-5 flex flex-wrap items-center gap-4 text-xs font-semibold" style={{ color: "var(--color-text-muted)" }}>
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck className="h-4 w-4" style={{ color: "var(--color-success)" }} />
                0% Brokerage on Direct Owner Listings
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4" style={{ color: "var(--color-accent)" }} />
                5 Bengaluru Zones • 109 Localities
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4" style={{ color: "var(--color-primary)" }} />
                List Your Property for Free
              </span>
            </div>
          </div>

          {/* Modern Property Search Section */}
          <div id="easy-property-search" className="mt-8 scroll-mt-24">
            <PropertySearchBar regions={regions} allLocalities={allLocalities} />
          </div>
        </div>
      </section>

      {/* FEATURED PROPERTIES */}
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
                Curated Bangalore Homes &amp; Spaces
              </p>
              <h2
                className="mt-1 text-2xl font-extrabold tracking-tight sm:text-3xl"
                style={{ color: "var(--color-text)" }}
              >
                {t("homepage.featuredHeading")}
              </h2>
            </div>
            <Link
              href="/properties"
              className="inline-flex items-center gap-1 text-sm font-bold hover:underline"
              style={{ color: "var(--color-primary)" }}
            >
              View All Properties <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          {loading ? (
            <div className="mt-7 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {[1, 2, 3, 4, 5, 6].map((i) => (
                <div
                  key={i}
                  className="h-96 animate-pulse rounded-2xl border"
                  style={{
                    backgroundColor: "var(--color-surface)",
                    borderColor: "var(--color-border)",
                  }}
                />
              ))}
            </div>
          ) : featuredProps.length > 0 ? (
            <div className="mt-7 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {featuredProps.map((prop) => (
                <PropertyCard key={prop.id} property={prop} />
              ))}
            </div>
          ) : (
            <div
              className="mt-7 rounded-2xl border p-8 text-center text-sm"
              style={{
                backgroundColor: "var(--color-surface)",
                borderColor: "var(--color-border)",
                color: "var(--color-text-muted)",
              }}
            >
              No featured properties are currently available.{" "}
              <Link
                href="/properties"
                className="font-bold underline"
                style={{ color: "var(--color-primary)" }}
              >
                Browse all properties
              </Link>
              .
            </div>
          )}
        </div>
      </section>

      {/* BROWSE PROPERTIES BY CATEGORY */}
      <CategoryBrowseSection />

      {/* MANAGED BY INDIAN HOMES */}
      <section
        className="border-b py-14 transition-colors duration-300 bg-gradient-to-b from-sky-50/70 via-white to-blue-50/40"
        style={{
          borderColor: "var(--color-border)",
        }}
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="rounded-3xl bg-gradient-to-r from-[#0B2245] via-[#153B75] to-[#0E5A8A] p-6 sm:p-8 text-white shadow-xl">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div className="max-w-2xl">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-extrabold uppercase tracking-wider text-amber-300 backdrop-blur-sm">
                  <ShieldCheck className="h-3.5 w-3.5" /> Directly Managed Portfolio • End-to-End Care
                </span>
                <h2 className="mt-2.5 text-2xl font-extrabold tracking-tight sm:text-3xl lg:text-4xl text-white">
                  Managed by Indian Homes
                </h2>
                <p className="mt-2 text-xs sm:text-sm text-sky-100 leading-relaxed">
                  Selected Bengaluru properties directly managed by Indian Homes Properties — with verified tenants, periodic site inspections, rent management, maintenance, and remote NRI owner support.
                </p>
              </div>
              <div className="flex flex-wrap gap-2.5">
                <Link
                  href="/properties?company_managed=true"
                  className="btn-gradient-emerald !px-4 !py-2.5 text-xs font-extrabold shadow"
                >
                  View Managed Properties <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  href="/nri-property-management"
                  className="rounded-xl border border-white/30 bg-white/10 px-4 py-2.5 text-xs font-extrabold text-white backdrop-blur-sm transition hover:bg-white/20"
                >
                  Enroll Your Property
                </Link>
              </div>
            </div>
          </div>

          {companyManagedProps.length > 0 ? (
            <div className="mt-7 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {companyManagedProps.map((prop) => (
                <PropertyCard key={prop.id} property={prop} />
              ))}
            </div>
          ) : (
            <div
              className="mt-7 rounded-2xl border p-6 text-center text-sm"
              style={{
                backgroundColor: "var(--color-card)",
                borderColor: "var(--color-border)",
                color: "var(--color-text-muted)",
              }}
            >
              No properties currently marked under Managed by Indian Homes.{" "}
              <Link href="/properties?company_managed=true" className="font-bold underline" style={{ color: "var(--color-primary)" }}>
                Browse Managed by Indian Homes
              </Link>
            </div>
          )}
        </div>
      </section>

      {/* RESALE SECTION */}
      <section
        className="border-b py-14 transition-colors duration-300"
        style={{
          backgroundColor: "var(--color-surface)",
          borderColor: "var(--color-border)",
        }}
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <span
                className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold"
                style={{
                  backgroundColor: "var(--color-card)",
                  borderColor: "var(--color-border)",
                  color: "var(--color-accent)",
                }}
              >
                Verified Owner &amp; Ready Resale
              </span>
              <h2
                className="mt-2 text-2xl font-extrabold tracking-tight sm:text-3xl"
                style={{ color: "var(--color-text)" }}
              >
                Resale
              </h2>
            </div>
            <Link
              href="/properties?is_resale=true"
              className="inline-flex items-center gap-1 text-sm font-bold hover:underline"
              style={{ color: "var(--color-primary)" }}
            >
              Explore All Resale Properties <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          {resaleProps.length > 0 ? (
            <div className="mt-7 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {resaleProps.map((prop) => (
                <PropertyCard key={prop.id} property={prop} />
              ))}
            </div>
          ) : (
            <div
              className="mt-7 rounded-2xl border p-6 text-center text-sm"
              style={{
                backgroundColor: "var(--color-card)",
                borderColor: "var(--color-border)",
                color: "var(--color-text-muted)",
              }}
            >
              No resale properties are currently listed.{" "}
              <Link href="/properties?is_resale=true" className="font-bold underline" style={{ color: "var(--color-primary)" }}>
                View Resale Listings
              </Link>
            </div>
          )}
        </div>
      </section>

      {/* ZERO BROKERAGE DIRECT OWNER LISTINGS */}
      {zeroBrokerage.length > 0 && (
        <section
          className="border-b py-14 transition-colors duration-300"
          style={{
            backgroundColor: "var(--color-background)",
            borderColor: "var(--color-border)",
          }}
        >
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <span
                  className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold"
                  style={{
                    backgroundColor: "var(--color-surface)",
                    borderColor: "var(--color-border)",
                    color: "var(--color-success)",
                  }}
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> 0% Brokerage • Direct Owner Listings
                </span>
                <h2
                  className="mt-2 text-2xl font-extrabold tracking-tight sm:text-3xl"
                  style={{ color: "var(--color-text)" }}
                >
                  Zero Brokerage Properties
                </h2>
              </div>
              <Link
                href="/properties?zero_brokerage=true"
                className="inline-flex items-center gap-1 text-sm font-bold hover:underline"
                style={{ color: "var(--color-primary)" }}
              >
                Explore Zero Brokerage <ArrowRight className="h-4 w-4" />
              </Link>
            </div>

            <div className="mt-7 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {zeroBrokerage.map((prop) => (
                <PropertyCard key={prop.id} property={prop} />
              ))}
            </div>
          </div>
        </section>
      )}

      {/* AI NATURAL-LANGUAGE PROPERTY SEARCH */}
      <AiPropertySearchBar />

      {/* SMART RECOMMENDATIONS & RECENTLY VIEWED */}
      <SmartRecommendationsSection />

      {/* SHORT-TERM STAYS IN BENGALURU (HOURLY & DAILY) */}
      <ShortTermStaysSection />

      {/* EXPLORE BANGALORE LOCATIONS */}
      <BengaluruLocationsSection regions={regions} localities={allLocalities} />

      {/* CALL-TO-ACTION SECTION */}
      <ListPropertyCTA />
    </div>
  );
}
