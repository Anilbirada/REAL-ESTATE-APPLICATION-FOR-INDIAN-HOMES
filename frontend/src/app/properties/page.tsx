"use client";

import React, { Suspense, useEffect, useState, useCallback, useRef } from "react";
import { useSearchParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  Search, SlidersHorizontal, LayoutGrid, List, Map as MapIcon, RotateCcw, ChevronLeft, ChevronRight, MapPin, ExternalLink,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { BUILDING_AGE_OPTIONS } from "@/lib/constants";
import {
  BengaluruRegion,
  BengaluruLocality,
  fetchBengaluruRegions,
  fetchBengaluruLocalities,
} from "@/lib/locations";
import PropertyCard, { PropertySummary } from "@/components/PropertyCard";
import PropertyMap from "@/components/PropertyMap";
import { useLanguage } from "@/context/LanguageContext";

export function PropertiesExplorer({
  initialListingType = "",
  initialRegionSlug = "",
  initialLocalitySlug = "",
}: {
  initialListingType?: string;
  initialRegionSlug?: string;
  initialLocalitySlug?: string;
}) {
  const searchParams = useSearchParams();
  const router = useRouter();
  const { t } = useLanguage();

  const [filters, setFilters] = useState({
    q: searchParams.get("q") || "",
    region_slug: initialRegionSlug || searchParams.get("region_slug") || "",
    locality_slug: initialLocalitySlug || searchParams.get("locality_slug") || "",
    localities: searchParams.get("localities") || "",
    listing_type: initialListingType || searchParams.get("listing_type") || "",
    property_group: searchParams.get("property_group") || "",
    category: searchParams.get("category") || "",
    min_price: searchParams.get("min_price") || "",
    max_price: searchParams.get("max_price") || "",
    bedrooms: searchParams.get("bedrooms") || "",
    room_configuration: searchParams.get("room_configuration") || "",
    bathrooms: searchParams.get("bathrooms") || "",
    min_area: searchParams.get("min_area") || "",
    furnishing_status: searchParams.get("furnishing_status") || "",
    has_parking: searchParams.get("has_parking") === "true",
    possession_status: searchParams.get("possession_status") || "",
    building_age: searchParams.get("building_age") || "",
    company_managed: searchParams.get("company_managed") === "true",
    is_resale: searchParams.get("is_resale") === "true",
    rera_registered: searchParams.get("rera_registered") === "true",
    verified_only: searchParams.get("verified_only") === "true",
    sort_by: searchParams.get("sort_by") || "newest",
  });

  const [page, setPage] = useState(() => {
    const raw = Number(searchParams.get("page") || "1");
    return Number.isFinite(raw) && raw > 0 ? raw : 1;
  });
  const [viewMode, setViewMode] = useState<"grid" | "list" | "map">("grid");
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);
  const [selectedMapProp, setSelectedMapProp] = useState<PropertySummary | null>(null);
  const [data, setData] = useState<{ items: PropertySummary[]; total: number; total_pages: number }>({
    items: [],
    total: 0,
    total_pages: 1,
  });
  const [regions, setRegions] = useState<BengaluruRegion[]>([]);
  const [localities, setLocalities] = useState<BengaluruLocality[]>([]);
  const [localitySearch, setLocalitySearch] = useState("");
  const [loading, setLoading] = useState(true);
  const requestIdRef = useRef(0);
  const abortControllerRef = useRef<AbortController | null>(null);
  const isSyncingFromUrlRef = useRef(false);

  // Sync URL query params (e.g. clicking Buy / Sale / Rent / Commercial in Navbar or Browser Back/Forward) into filter state
  const searchParamsKey = searchParams.toString();
  useEffect(() => {
    isSyncingFromUrlRef.current = true;
    setFilters({
      q: searchParams.get("q") || "",
      region_slug: initialRegionSlug || searchParams.get("region_slug") || "",
      locality_slug: initialLocalitySlug || searchParams.get("locality_slug") || "",
      localities: searchParams.get("localities") || "",
      listing_type: initialListingType || searchParams.get("listing_type") || "",
      property_group: searchParams.get("property_group") || "",
      category: searchParams.get("category") || "",
      min_price: searchParams.get("min_price") || "",
      max_price: searchParams.get("max_price") || "",
      bedrooms: searchParams.get("bedrooms") || "",
      room_configuration: searchParams.get("room_configuration") || "",
      bathrooms: searchParams.get("bathrooms") || "",
      min_area: searchParams.get("min_area") || "",
      furnishing_status: searchParams.get("furnishing_status") || "",
      has_parking: searchParams.get("has_parking") === "true",
      possession_status: searchParams.get("possession_status") || "",
      building_age: searchParams.get("building_age") || "",
      company_managed: searchParams.get("company_managed") === "true",
      is_resale: searchParams.get("is_resale") === "true",
      rera_registered: searchParams.get("rera_registered") === "true",
      verified_only: searchParams.get("verified_only") === "true",
      sort_by: searchParams.get("sort_by") || "newest",
    });
    const rawPage = Number(searchParams.get("page") || "1");
    setPage(Number.isFinite(rawPage) && rawPage > 0 ? rawPage : 1);
  }, [searchParamsKey, initialListingType, initialRegionSlug, initialLocalitySlug]);

  // Push user-driven sidebar filter/page edits to URL (NEVER fights incoming Navbar/Back/Forward URL changes)
  useEffect(() => {
    if (isSyncingFromUrlRef.current) {
      isSyncingFromUrlRef.current = false;
      return;
    }
    if (initialListingType || initialRegionSlug || initialLocalitySlug) return;
    const qs = new URLSearchParams();
    Object.entries(filters).forEach(([k, v]) => {
      if (typeof v === "boolean") {
        if (v) qs.set(k, "true");
      } else if (v && !(k === "sort_by" && v === "newest")) {
        qs.set(k, v);
      }
    });
    if (page > 1) qs.set("page", String(page));
    const nextStr = qs.toString();
    const currentStr = typeof window !== "undefined" ? window.location.search.replace(/^\?/, "") : "";
    if (nextStr !== currentStr) {
      router.replace(nextStr ? `/properties?${nextStr}` : "/properties", { scroll: false });
    }
  }, [filters, page, initialListingType, initialRegionSlug, initialLocalitySlug, router]);

  useEffect(() => {
    fetchBengaluruRegions(false).then(setRegions).catch(() => {});
  }, []);

  useEffect(() => {
    fetchBengaluruLocalities(filters.region_slug ? { region_slug: filters.region_slug } : undefined)
      .then(setLocalities)
      .catch(() => {});
  }, [filters.region_slug]);

  const fetchProperties = useCallback(async () => {
    // Cancel any previous in-flight category/filter request so stale responses never overwrite newer results
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    const controller = new AbortController();
    abortControllerRef.current = controller;

    const reqId = ++requestIdRef.current;
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      qs.set("page", String(page));
      qs.set("page_size", "12");
      Object.entries(filters).forEach(([k, v]) => {
        if (typeof v === "boolean") {
          if (v) qs.set(k, "true");
        } else if (v) {
          qs.set(k, v);
        }
      });
      const res = await apiFetch(`/properties/bengaluru?${qs.toString()}`, {
        signal: controller.signal,
      });
      if (reqId !== requestIdRef.current) return;
      setData(res);
      if (res.items?.length > 0) setSelectedMapProp(res.items[0]);
      else setSelectedMapProp(null);
    } catch (e: any) {
      if (e?.name === "AbortError") return;
      if (reqId === requestIdRef.current) console.error(e);
    } finally {
      if (reqId === requestIdRef.current) setLoading(false);
    }
  }, [filters, page]);

  useEffect(() => {
    fetchProperties();
    return () => {
      abortControllerRef.current?.abort();
    };
  }, [fetchProperties]);

  const activeCategoryMode: "all" | "buy" | "rent" | "commercial" | "resale" =
    filters.is_resale
      ? "resale"
      : filters.property_group === "commercial" || filters.category === "commercial"
      ? "commercial"
      : filters.listing_type === "rent"
      ? "rent"
      : filters.listing_type === "buy"
      ? "buy"
      : "all";

  const selectCategoryMode = (mode: "all" | "buy" | "rent" | "commercial" | "resale") => {
    const nextParams = new URLSearchParams();
    if (filters.region_slug) nextParams.set("region_slug", filters.region_slug);
    if (filters.q) nextParams.set("q", filters.q);
    if (mode === "buy") {
      nextParams.set("listing_type", "buy");
      setFilters((f) => ({ ...f, listing_type: "buy", property_group: "", category: "", is_resale: false, company_managed: false }));
    } else if (mode === "rent") {
      nextParams.set("listing_type", "rent");
      setFilters((f) => ({ ...f, listing_type: "rent", property_group: "", category: "", is_resale: false, company_managed: false }));
    } else if (mode === "commercial") {
      nextParams.set("property_group", "commercial");
      setFilters((f) => ({ ...f, listing_type: "", property_group: "commercial", category: "", is_resale: false, company_managed: false }));
    } else if (mode === "resale") {
      nextParams.set("is_resale", "true");
      setFilters((f) => ({ ...f, listing_type: "", property_group: "", category: "", is_resale: true, company_managed: false }));
    } else {
      setFilters((f) => ({ ...f, listing_type: "", property_group: "", category: "", is_resale: false, company_managed: false }));
    }
    setPage(1);
    const qs = nextParams.toString();
    router.replace(qs ? `/properties?${qs}` : "/properties", { scroll: false });
  };

  const clearFilters = () => {
    setLocalitySearch("");
    setFilters({
      q: "", region_slug: "", locality_slug: "", localities: "", listing_type: "",
      property_group: "", category: "", min_price: "", max_price: "", bedrooms: "", room_configuration: "",
      bathrooms: "", min_area: "", furnishing_status: "", has_parking: false,
      possession_status: "", building_age: "", company_managed: false, is_resale: false,
      rera_registered: false, verified_only: false, sort_by: "newest",
    });
    setPage(1);
    router.push("/properties");
  };

  const filteredSidebarLocalities = localitySearch.trim()
    ? localities.filter(
        (l) =>
          l.locality.toLowerCase().includes(localitySearch.trim().toLowerCase()) ||
          l.pincode.includes(localitySearch.trim()) ||
          l.region_name.toLowerCase().includes(localitySearch.trim().toLowerCase())
      )
    : localities;

  const activeRegionObj = regions.find((r) => r.slug === filters.region_slug);
  const activeLocalityObj = localities.find((l) => l.slug === filters.locality_slug);

  return (
    <div className="min-h-screen bg-slate-50/60 pb-16">
      {/* Header Bar */}
      <div className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-blue-600">
                Bengaluru, Karnataka • Database-Driven Search
              </p>
              <h1 className="mt-1 text-3xl font-extrabold text-slate-900">
                {filters.company_managed
                  ? t("common.nav.managedByUs")
                  : filters.is_resale
                  ? t("homepage.resaleHeading")
                  : activeLocalityObj
                  ? `${t("properties.searchHeading")} — ${activeLocalityObj.locality}, ${activeLocalityObj.region_name}`
                  : activeRegionObj
                  ? `${t("properties.searchHeading")} — ${activeRegionObj.name}`
                  : filters.localities
                  ? `${t("properties.searchHeading")} — ${filters.localities}`
                  : t("properties.searchHeading")}
              </h1>
              <p className="mt-1 text-sm text-slate-600">
                <span className="font-bold text-blue-700">{data.total}</span> {t("properties.searchResults")}
                <span className="ml-2 inline-flex items-center rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[11px] font-bold text-emerald-700">
                  {t("homepage.zeroBrokerageBadgeLabel")}
                </span>
              </p>

              {/* Prominent Theme-Aware Category Filter Bar: ALL / BUY / RENT / COMMERCIAL */}
              <div className="mt-4 flex flex-wrap items-center gap-2" role="tablist" aria-label="Property Category Filter">
                {(
                  [
                    { id: "all", label: t("common.footer.allBengaluruProperties") },
                    { id: "buy", label: t("homepage.buyTab") },
                    { id: "rent", label: t("homepage.rentTab") },
                    { id: "commercial", label: t("homepage.commercialTab") },
                    { id: "resale", label: t("homepage.resaleTab") },
                  ] as const
                ).map((tab) => {
                  const active = activeCategoryMode === tab.id;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      role="tab"
                      aria-selected={active}
                      data-testid={`category-filter-${tab.id}`}
                      onClick={() => selectCategoryMode(tab.id)}
                      className={
                        active
                          ? "btn-gradient-primary !rounded-xl !px-4 !py-2 text-xs font-extrabold tracking-wide ring-2 ring-[var(--color-accent)]/40"
                          : "btn-outline-light !rounded-xl !px-4 !py-2 text-xs font-bold tracking-wide"
                      }
                    >
                      {tab.label}
                    </button>
                  );
                })}
                {activeCategoryMode === "commercial" && (
                  <div className="ml-1 inline-flex items-center gap-1 rounded-xl border p-1" style={{ borderColor: "var(--color-border)" }}>
                    {[
                      { id: "", label: "All Commercial" },
                      { id: "buy", label: "For Sale" },
                      { id: "rent", label: "For Rent" },
                    ].map((sub) => (
                      <button
                        key={sub.label}
                        type="button"
                        onClick={() => {
                          setFilters((f) => ({ ...f, listing_type: sub.id, property_group: "commercial" }));
                          setPage(1);
                        }}
                        className={`rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                          filters.listing_type === sub.id
                            ? "bg-[var(--color-primary)] text-white"
                            : "text-[var(--color-text-muted)] hover:bg-[var(--color-surface)]"
                        }`}
                      >
                        {sub.label}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Sort properties"
                value={filters.sort_by}
                onChange={(e) => { setFilters({ ...filters, sort_by: e.target.value }); setPage(1); }}
                className="input-premium !w-auto"
              >
                <option value="newest">Newest First</option>
                <option value="price_asc">Price: Low to High</option>
                <option value="price_desc">Price: High to Low</option>
              </select>

              <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1">
                {[
                  { id: "grid", icon: LayoutGrid, label: "Grid" },
                  { id: "list", icon: List, label: "List" },
                  { id: "map", icon: MapIcon, label: "Map" },
                ].map((m) => (
                  <button
                    key={m.id}
                    onClick={() => setViewMode(m.id as any)}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                      viewMode === m.id ? "bg-blue-600 text-white" : "text-slate-600 hover:bg-slate-100"
                    }`}
                  >
                    <m.icon className="h-3.5 w-3.5" /> {m.label}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="mx-auto mt-6 max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="mb-4 lg:hidden">
          <button
            type="button"
            onClick={() => setMobileFiltersOpen((o) => !o)}
            className="btn-outline-light w-full justify-between"
          >
            <span className="inline-flex items-center gap-2">
              <SlidersHorizontal className="h-4 w-4" />
              {mobileFiltersOpen ? "Hide Filters" : "Filter Properties (Location, Budget, BHK)"}
            </span>
            <span className="text-xs font-bold">{mobileFiltersOpen ? "▲" : "▼"}</span>
          </button>
        </div>

        <div className="grid gap-6 lg:grid-cols-12">
          {/* Filters Sidebar — Bengaluru Only */}
          <aside className={`lg:col-span-3 ${mobileFiltersOpen ? "block" : "hidden lg:block"}`}>
            <div className="card-premium sticky top-24 p-5 space-y-4">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <span className="inline-flex items-center gap-2 text-sm font-bold text-slate-900">
                  <SlidersHorizontal className="h-4 w-4 text-blue-600" /> Bengaluru Filters
                </span>
                <button
                  onClick={clearFilters}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-rose-600 hover:underline"
                >
                  <RotateCcw className="h-3.5 w-3.5" /> Clear All
                </button>
              </div>

              <div>
                <label className="text-xs font-semibold text-slate-600">Keyword / PIN Code</label>
                <div className="relative mt-1">
                  <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
                  <input
                    value={filters.q}
                    onChange={(e) => { setFilters({ ...filters, q: e.target.value }); setPage(1); }}
                    placeholder="Whitefield, 560066, Villa..."
                    className="input-premium pl-9"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="filter-region" className="text-xs font-semibold text-slate-600">Bengaluru Zone</label>
                <select
                  id="filter-region"
                  value={filters.region_slug}
                  onChange={(e) => {
                    setLocalitySearch("");
                    setFilters({ ...filters, region_slug: e.target.value, locality_slug: "", localities: "" });
                    setPage(1);
                  }}
                  className="input-premium mt-1"
                >
                  <option value="">All Bengaluru (All 5 Zones)</option>
                  {regions.map((r) => (
                    <option key={r.id} value={r.slug}>
                      {r.name} ({r.locality_count || 0} areas • {r.property_count})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="filter-locality-search" className="text-xs font-semibold text-slate-600">
                  Locality ({filteredSidebarLocalities.length} available)
                </label>
                <input
                  id="filter-locality-search"
                  type="text"
                  value={localitySearch}
                  onChange={(e) => setLocalitySearch(e.target.value)}
                  placeholder="Type to filter localities..."
                  className="input-premium mt-1 mb-1.5 text-xs"
                />
                <select
                  aria-label="Select Locality"
                  value={filters.locality_slug}
                  onChange={(e) => {
                    setFilters({ ...filters, locality_slug: e.target.value, localities: "" });
                    setPage(1);
                  }}
                  className="input-premium"
                >
                  <option value="">All Localities</option>
                  {filteredSidebarLocalities.map((l) => (
                    <option key={l.id} value={l.slug}>
                      {l.locality}{!filters.region_slug ? ` (${l.region_name})` : ""}{l.is_peripheral ? " [Peripheral]" : ""} ({l.property_count})
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-xs font-semibold text-slate-600">Buy / Rent</label>
                  <select
                    value={filters.listing_type}
                    onChange={(e) => { setFilters({ ...filters, listing_type: e.target.value }); setPage(1); }}
                    className="input-premium mt-1"
                  >
                    <option value="">All</option>
                    <option value="buy">Buy</option>
                    <option value="rent">Rent</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Segment</label>
                  <select
                    value={filters.property_group}
                    onChange={(e) => { setFilters({ ...filters, property_group: e.target.value }); setPage(1); }}
                    className="input-premium mt-1"
                  >
                    <option value="">All</option>
                    <option value="residential">Residential</option>
                    <option value="commercial">Commercial</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="text-xs font-semibold text-slate-600">Property Type</label>
                <select
                  value={filters.category}
                  onChange={(e) => { setFilters({ ...filters, category: e.target.value }); setPage(1); }}
                  className="input-premium mt-1"
                >
                  <option value="">All Categories</option>
                  <option value="apartment">Apartment / Flat</option>
                  <option value="villa">Villa</option>
                  <option value="independent_house">Independent House</option>
                  <option value="plot">Residential Plot</option>
                  <option value="commercial">Commercial / Shop</option>
                </select>
              </div>

              <div>
                <label className="text-xs font-semibold text-slate-600">Building Age</label>
                <select
                  value={filters.building_age}
                  onChange={(e) => { setFilters({ ...filters, building_age: e.target.value }); setPage(1); }}
                  className="input-premium mt-1"
                >
                  <option value="">Any Building Age</option>
                  {BUILDING_AGE_OPTIONS.map((age) => (
                    <option key={age} value={age}>{age}</option>
                  ))}
                </select>
              </div>

              <div className="flex flex-col gap-2">
                <label className="flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={filters.company_managed}
                    onChange={(e) => { setFilters({ ...filters, company_managed: e.target.checked }); setPage(1); }}
                  />
                  Managed by Indian Homes
                </label>
                <label className="flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={filters.is_resale}
                    onChange={(e) => { setFilters({ ...filters, is_resale: e.target.checked }); setPage(1); }}
                  />
                  Resale Properties Only
                </label>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-xs font-semibold text-slate-600">Min Price (₹)</label>
                  <input
                    type="number"
                    value={filters.min_price}
                    onChange={(e) => { setFilters({ ...filters, min_price: e.target.value }); setPage(1); }}
                    placeholder="8000000"
                    className="input-premium mt-1"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Max Price (₹)</label>
                  <input
                    type="number"
                    value={filters.max_price}
                    onChange={(e) => { setFilters({ ...filters, max_price: e.target.value }); setPage(1); }}
                    placeholder="20000000"
                    className="input-premium mt-1"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-xs font-semibold text-slate-600">Room Config / BHK</label>
                  <select
                    aria-label="Room Configuration Filter"
                    data-testid="filter-room-config"
                    value={filters.room_configuration}
                    onChange={(e) => { setFilters({ ...filters, room_configuration: e.target.value, bedrooms: "" }); setPage(1); }}
                    className="input-premium mt-1"
                  >
                    <option value="">Any</option>
                    <option value="0 RK">0 RK</option>
                    <option value="1 RK">1 RK</option>
                    <option value="1 BHK">1 BHK</option>
                    <option value="2 BHK">2 BHK</option>
                    <option value="3 BHK">3 BHK</option>
                    <option value="4 BHK">4 BHK</option>
                    <option value="5 BHK">5 BHK</option>
                    <option value="6+ BHK">6+ BHK</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Min Bath</label>
                  <select
                    value={filters.bathrooms}
                    onChange={(e) => { setFilters({ ...filters, bathrooms: e.target.value }); setPage(1); }}
                    className="input-premium mt-1"
                  >
                    <option value="">Any</option>
                    <option value="1">1+</option>
                    <option value="2">2+</option>
                    <option value="3">3+</option>
                    <option value="4">4+</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="text-xs font-semibold text-slate-600">Furnishing</label>
                  <select
                    value={filters.furnishing_status}
                    onChange={(e) => { setFilters({ ...filters, furnishing_status: e.target.value }); setPage(1); }}
                    className="input-premium mt-1"
                  >
                    <option value="">Any</option>
                    <option value="fully_furnished">Fully</option>
                    <option value="semi_furnished">Semi</option>
                    <option value="unfurnished">Unfurnished</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Possession</label>
                  <select
                    value={filters.possession_status}
                    onChange={(e) => { setFilters({ ...filters, possession_status: e.target.value }); setPage(1); }}
                    className="input-premium mt-1"
                  >
                    <option value="">Any</option>
                    <option value="ready_to_move">Ready to Move</option>
                    <option value="under_construction">Under Const.</option>
                  </select>
                </div>
              </div>

              <div className="space-y-2 border-t border-slate-100 pt-3 text-xs font-semibold text-slate-700">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={filters.rera_registered}
                    onChange={(e) => { setFilters({ ...filters, rera_registered: e.target.checked }); setPage(1); }}
                    className="rounded border-slate-300 text-blue-600"
                  />
                  RERA Registered Only
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={filters.has_parking}
                    onChange={(e) => { setFilters({ ...filters, has_parking: e.target.checked }); setPage(1); }}
                    className="rounded border-slate-300 text-blue-600"
                  />
                  Parking Available
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={filters.verified_only}
                    onChange={(e) => { setFilters({ ...filters, verified_only: e.target.checked }); setPage(1); }}
                    className="rounded border-slate-300 text-blue-600"
                  />
                  Verified Live Listings Only
                </label>
              </div>
            </div>
          </aside>

          {/* Results Area */}
          <div className="lg:col-span-9">
            {loading ? (
              <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
                {[1, 2, 3, 4, 5, 6].map((i) => <div key={i} className="h-96 animate-pulse rounded-2xl bg-slate-200/70" />)}
              </div>
            ) : data.items.length === 0 ? (
              <div className="card-premium p-12 text-center">
                <p className="text-lg font-bold text-slate-900">No Bengaluru properties matched your filters</p>
                <p className="mt-1 text-sm text-slate-500">Try selecting another Bengaluru region, locality, or price range.</p>
                <button onClick={clearFilters} className="btn-gradient-primary mt-5">Clear All Filters</button>
              </div>
            ) : viewMode === "map" ? (
              <div className="grid gap-6 lg:grid-cols-12">
                <div className="space-y-4 lg:col-span-7">
                  {selectedMapProp && (
                    <>
                      <PropertyMap
                        latitude={(selectedMapProp as any).latitude}
                        longitude={(selectedMapProp as any).longitude}
                        title={selectedMapProp.title}
                        address={`${selectedMapProp.locality}, ${(selectedMapProp as any).region_name || "Bengaluru"}`}
                      />
                      <div className="card-premium p-4 flex items-center justify-between gap-4">
                        <div>
                          <p className="text-sm font-bold text-slate-900">{selectedMapProp.title}</p>
                          <p className="text-xs text-slate-500">{selectedMapProp.locality}, Bengaluru • {selectedMapProp.price_display}</p>
                        </div>
                        <Link href={`/property/${selectedMapProp.slug}`} className="btn-gradient-primary !py-2 text-xs shrink-0">
                          Open Details <ExternalLink className="h-3.5 w-3.5" />
                        </Link>
                      </div>
                    </>
                  )}
                </div>
                <div className="space-y-3 lg:col-span-5 max-h-[540px] overflow-y-auto pr-1">
                  {data.items.map((p) => (
                    <button
                      key={p.id}
                      onClick={() => setSelectedMapProp(p)}
                      className={`w-full text-left rounded-2xl border p-3.5 transition ${
                        selectedMapProp?.id === p.id
                          ? "border-blue-500 bg-blue-50/70 shadow-sm"
                          : "border-slate-200 bg-white hover:border-blue-300"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-sm font-bold text-slate-900 line-clamp-1">{p.title}</p>
                        <span className="rounded-lg bg-blue-600 px-2 py-0.5 text-[11px] font-extrabold text-white shrink-0">
                          {p.price_display}
                        </span>
                      </div>
                      <p className="mt-1 flex items-center gap-1 text-xs text-slate-500">
                        <MapPin className="h-3.5 w-3.5 text-cyan-600" /> {p.locality}, {(p as any).region_name || "Bengaluru"}
                      </p>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className={viewMode === "grid" ? "grid gap-6 sm:grid-cols-2 xl:grid-cols-3" : "space-y-5"}>
                {data.items.map((prop, idx) => (
                  <PropertyCard
                    key={`${activeCategoryMode}-${prop.id}`}
                    property={prop}
                    layout={viewMode}
                    priority={idx < 3}
                  />
                ))}
              </div>
            )}

            {data.total_pages > 1 && (
              <div className="mt-10 flex items-center justify-center gap-2">
                <button disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="btn-outline-light disabled:opacity-40">
                  <ChevronLeft className="h-4 w-4" /> Prev
                </button>
                <span className="px-4 text-sm font-bold text-slate-700">Page {page} of {data.total_pages}</span>
                <button disabled={page >= data.total_pages} onClick={() => setPage((p) => p + 1)} className="btn-outline-light disabled:opacity-40">
                  Next <ChevronRight className="h-4 w-4" />
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default function PropertiesPage() {
  return (
    <Suspense fallback={<div className="p-12 text-center text-slate-500">Loading Bengaluru properties...</div>}>
      <PropertiesExplorer />
    </Suspense>
  );
}
