"use client";

import React, { useMemo, useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Search, MapPin, Clock, X, IndianRupee, AlertCircle } from "lucide-react";
import {
  BengaluruRegion,
  BengaluruLocality,
  getRecentLocations,
  saveRecentLocation,
} from "@/lib/locations";
import { useLanguage } from "@/context/LanguageContext";

interface PropertySearchBarProps {
  regions: BengaluruRegion[];
  allLocalities: BengaluruLocality[];
}

const BUY_PRICE_OPTIONS = [
  { value: "", label: "No Min / Max" },
  { value: "2500000", label: "₹25 Lakh" },
  { value: "5000000", label: "₹50 Lakh" },
  { value: "7500000", label: "₹75 Lakh" },
  { value: "10000000", label: "₹1 Crore" },
  { value: "15000000", label: "₹1.5 Crore" },
  { value: "20000000", label: "₹2 Crore" },
  { value: "30000000", label: "₹3 Crore" },
  { value: "50000000", label: "₹5 Crore" },
];

const RENT_PRICE_OPTIONS = [
  { value: "", label: "No Min / Max" },
  { value: "10000", label: "₹10,000 / mo" },
  { value: "20000", label: "₹20,000 / mo" },
  { value: "35000", label: "₹35,000 / mo" },
  { value: "50000", label: "₹50,000 / mo" },
  { value: "75000", label: "₹75,000 / mo" },
  { value: "100000", label: "₹1,00,000 / mo" },
];

const PROPERTY_TYPE_OPTIONS = [
  { value: "", label: "All Property Types" },
  { value: "apartment", label: "Apartment" },
  { value: "independent_house", label: "Independent House" },
  { value: "villa", label: "Villa" },
  { value: "plot", label: "Plot / Land" },
  { value: "office", label: "Office Space" },
  { value: "shop", label: "Shop / Commercial Space" },
];

export default function PropertySearchBar({ regions, allLocalities }: PropertySearchBarProps) {
  const router = useRouter();
  const { t } = useLanguage();
  const [purpose, setPurpose] = useState<"buy" | "rent" | "commercial">("buy");
  const [selectedRegion, setSelectedRegion] = useState("");
  const [localityInput, setLocalityInput] = useState("");
  const [selectedLocalities, setSelectedLocalities] = useState<string[]>([]);
  const [propertyType, setPropertyType] = useState("");
  const [minPrice, setMinPrice] = useState("");
  const [maxPrice, setMaxPrice] = useState("");
  const [validationError, setValidationError] = useState("");
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [recentLocs, setRecentLocs] = useState<string[]>([]);

  useEffect(() => {
    setRecentLocs(getRecentLocations());
  }, []);

  const priceOptions = purpose === "rent" ? RENT_PRICE_OPTIONS : BUY_PRICE_OPTIONS;

  const filteredLocalities = useMemo(() => {
    let list = allLocalities;
    if (selectedRegion) list = list.filter((l) => l.region_slug === selectedRegion);
    if (localityInput.trim()) {
      const term = localityInput.toLowerCase();
      list = list.filter(
        (l) =>
          l.locality.toLowerCase().includes(term) ||
          l.pincode.includes(term) ||
          l.region_name.toLowerCase().includes(term)
      );
    }
    return list;
  }, [allLocalities, selectedRegion, localityInput]);

  const popularLocalities = useMemo(
    () => allLocalities.filter((l) => l.is_popular).slice(0, 8),
    [allLocalities]
  );

  const addLocalityChip = (locName: string) => {
    if (!selectedLocalities.includes(locName) && selectedLocalities.length < 3) {
      setSelectedLocalities((prev) => [...prev, locName]);
    }
    saveRecentLocation(locName);
    setRecentLocs(getRecentLocations());
    setLocalityInput("");
    setShowSuggestions(false);
  };

  const handlePurposeChange = (next: "buy" | "rent" | "commercial") => {
    setPurpose(next);
    setMinPrice("");
    setMaxPrice("");
    setValidationError("");
    if (next === "commercial") {
      setPropertyType("office");
    } else if (propertyType === "office" || propertyType === "shop") {
      setPropertyType("");
    }
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setValidationError("");

    if (minPrice && maxPrice && Number(minPrice) > Number(maxPrice)) {
      setValidationError("Minimum price cannot be higher than maximum price.");
      return;
    }

    const params = new URLSearchParams();
    if (purpose === "commercial" || propertyType === "office" || propertyType === "shop") {
      params.set("property_group", "commercial");
    } else {
      params.set("listing_type", purpose);
      params.set("property_group", "residential");
    }

    if (propertyType === "office" || propertyType === "shop") {
      params.set("category", "commercial");
    } else if (propertyType) {
      params.set("category", propertyType);
    }

    if (selectedRegion) params.set("region_slug", selectedRegion);
    if (selectedLocalities.length > 0) {
      params.set("localities", selectedLocalities.join(","));
    } else if (localityInput.trim()) {
      params.set("q", localityInput.trim());
      saveRecentLocation(localityInput.trim());
    }

    if (minPrice) params.set("min_price", minPrice);
    if (maxPrice) params.set("max_price", maxPrice);

    router.push(`/properties?${params.toString()}`);
  };

  return (
    <div
      className="card-premium rounded-3xl p-5 shadow-xl sm:p-6"
      style={{
        backgroundColor: "var(--color-card)",
        borderColor: "var(--color-border)",
      }}
    >
      {/* Step 1: What are you looking for? */}
      <div
        className="flex flex-wrap items-center justify-between gap-3 border-b pb-4"
        style={{ borderColor: "var(--color-border)" }}
      >
        <div>
          <p
            className="text-[11px] font-extrabold uppercase tracking-wider"
            style={{ color: "var(--color-accent)" }}
          >
            Step 1 – What are you looking for?
          </p>
        </div>

        <div
          className="inline-flex rounded-xl border p-1"
          role="tablist"
          aria-label="What are you looking for"
          style={{
            backgroundColor: "var(--color-surface)",
            borderColor: "var(--color-border)",
          }}
        >
          {(
            [
              { key: "buy", label: t("homepage.buyTab") },
              { key: "rent", label: t("homepage.rentTab") },
              { key: "commercial", label: t("homepage.commercialTab") },
            ] as const
          ).map((item) => {
            const active = purpose === item.key;
            return (
              <button
                key={item.key}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => handlePurposeChange(item.key)}
                className={`rounded-lg px-4 py-2 text-xs font-extrabold tracking-wide transition-all sm:px-5 ${
                  active ? "text-white shadow-sm" : "hover:opacity-80"
                }`}
                style={
                  active
                    ? { backgroundImage: "linear-gradient(135deg, var(--color-btn-from), var(--color-btn-via))" }
                    : { color: "var(--color-text-muted)" }
                }
              >
                {item.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Steps 2, 3, 4 */}
      <form onSubmit={handleSearch} className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-12">
        {/* Step 2: Select City & Zone */}
        <div className="lg:col-span-3">
          <div className="mb-1.5 flex items-center justify-between">
            <label
              htmlFor="search-region"
              className="block text-[11px] font-bold uppercase tracking-wider"
              style={{ color: "var(--color-text-muted)" }}
            >
              Step 2 – Bengaluru Zone
            </label>
            {(selectedRegion || selectedLocalities.length > 0 || localityInput) && (
              <button
                type="button"
                onClick={() => {
                  setSelectedRegion("");
                  setSelectedLocalities([]);
                  setLocalityInput("");
                }}
                className="text-[10px] font-bold text-rose-600 hover:underline"
              >
                Reset
              </button>
            )}
          </div>
          <select
            id="search-region"
            value={selectedRegion}
            onChange={(e) => {
              setSelectedRegion(e.target.value);
              setSelectedLocalities([]);
            }}
            className="input-premium font-semibold"
          >
            <option value="">All Bengaluru (All 5 Zones)</option>
            {regions.map((r) => (
              <option key={r.id} value={r.slug}>
                {r.name} ({r.locality_count || 0})
              </option>
            ))}
          </select>
        </div>

        <div className="relative lg:col-span-3">
          <label
            htmlFor="search-locality"
            className="mb-1.5 block text-[11px] font-bold uppercase tracking-wider"
            style={{ color: "var(--color-text-muted)" }}
          >
            Step 3 – Locality ({filteredLocalities.length} available)
          </label>
          <div className="relative">
            <MapPin
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2"
              style={{ color: "var(--color-accent)" }}
            />
            <input
              id="search-locality"
              type="text"
              value={localityInput}
              onFocus={() => setShowSuggestions(true)}
              onBlur={() => setTimeout(() => setShowSuggestions(false), 180)}
              onChange={(e) => {
                setLocalityInput(e.target.value);
                setShowSuggestions(true);
              }}
              placeholder={t("homepage.searchPlaceholder")}
              className="input-premium pl-9"
            />
          </div>
          {showSuggestions && filteredLocalities.length > 0 && (
            <div
              className="absolute left-0 right-0 top-full z-30 mt-1 max-h-64 overflow-y-auto rounded-2xl border p-1.5 shadow-xl"
              style={{
                backgroundColor: "var(--color-card)",
                borderColor: "var(--color-border)",
              }}
            >
              <div className="px-3 py-1 text-[10px] font-bold uppercase tracking-wider" style={{ color: "var(--color-text-muted)" }}>
                {filteredLocalities.length} {filteredLocalities.length === 1 ? "locality" : "localities"} found
              </div>
              {filteredLocalities.map((l) => (
                <button
                  key={l.id}
                  type="button"
                  onMouseDown={() => addLocalityChip(l.locality)}
                  className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs transition hover:bg-[var(--color-surface)]"
                >
                  <span className="font-semibold" style={{ color: "var(--color-text)" }}>
                    {l.locality}
                  </span>
                  <span className="text-[11px]" style={{ color: "var(--color-text-muted)" }}>
                    {l.region_name} • {l.pincode}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Step 3: Select Property Type */}
        <div className="lg:col-span-2">
          <label
            htmlFor="search-property-type"
            className="mb-1.5 block text-[11px] font-bold uppercase tracking-wider"
            style={{ color: "var(--color-text-muted)" }}
          >
            Step 4 – Property Type
          </label>
          <select
            id="search-property-type"
            value={propertyType}
            onChange={(e) => setPropertyType(e.target.value)}
            className="input-premium font-medium"
          >
            {PROPERTY_TYPE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>

        {/* Step 4: Set Your Budget (Min & Max) */}
        <div className="sm:col-span-2 lg:col-span-2">
          <label
            htmlFor="search-min-price"
            className="mb-1.5 block text-[11px] font-bold uppercase tracking-wider"
            style={{ color: "var(--color-text-muted)" }}
          >
            Step 5 – Budget
          </label>
          <div className="grid grid-cols-2 gap-1.5">
            <div className="relative">
              <IndianRupee
                className="pointer-events-none absolute left-2 top-1/2 h-3 w-3 -translate-y-1/2"
                style={{ color: "var(--color-text-muted)" }}
              />
              <select
                id="search-min-price"
                aria-label="Minimum price"
                value={minPrice}
                onChange={(e) => {
                  setMinPrice(e.target.value);
                  setValidationError("");
                }}
                className="input-premium !pl-6 !pr-2 text-xs font-medium"
              >
                <option value="">Min</option>
                {priceOptions.slice(1).map((p) => (
                  <option key={`min-${p.value}`} value={p.value}>
                    {p.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="relative">
              <IndianRupee
                className="pointer-events-none absolute left-2 top-1/2 h-3 w-3 -translate-y-1/2"
                style={{ color: "var(--color-text-muted)" }}
              />
              <select
                id="search-max-price"
                aria-label="Maximum price"
                value={maxPrice}
                onChange={(e) => {
                  setMaxPrice(e.target.value);
                  setValidationError("");
                }}
                className="input-premium !pl-6 !pr-2 text-xs font-medium"
              >
                <option value="">Max</option>
                {priceOptions.slice(1).map((p) => (
                  <option key={`max-${p.value}`} value={p.value}>
                    {p.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </div>

        {/* Search Properties Button */}
        <div className="sm:col-span-2 lg:col-span-2 flex items-end">
          <button
            type="submit"
            data-testid="homepage-search-btn"
            className="btn-gradient-primary w-full min-h-[42px] text-xs font-extrabold sm:text-sm"
          >
            <Search className="h-4 w-4" />
            {t("homepage.searchButton")}
          </button>
        </div>

        {validationError && (
          <div className="sm:col-span-2 lg:col-span-12 flex items-center gap-2 rounded-xl border border-rose-300 bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-700">
            <AlertCircle className="h-4 w-4 shrink-0" />
            {validationError}
          </div>
        )}

        {(selectedLocalities.length > 0 || recentLocs.length > 0) && (
          <div className="sm:col-span-2 lg:col-span-12 flex flex-wrap items-center justify-between gap-2 pt-1">
            <div className="flex flex-wrap gap-1.5">
              {selectedLocalities.map((name) => (
                <span
                  key={name}
                  className="inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-bold"
                  style={{
                    backgroundColor: "var(--color-surface)",
                    borderColor: "var(--color-border)",
                    color: "var(--color-primary)",
                  }}
                >
                  {name}
                  <button
                    type="button"
                    aria-label={`Remove ${name}`}
                    onClick={() => setSelectedLocalities((p) => p.filter((x) => x !== name))}
                  >
                    <X className="h-3 w-3" />
                  </button>
                </span>
              ))}
            </div>
            <div className="flex flex-wrap gap-1.5">
              {recentLocs.slice(0, 3).map((r) => (
                <button
                  key={r}
                  type="button"
                  onClick={() => addLocalityChip(r)}
                  className="inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold transition hover:opacity-80"
                  style={{
                    backgroundColor: "var(--color-surface)",
                    borderColor: "var(--color-border)",
                    color: "var(--color-text-muted)",
                  }}
                >
                  <Clock className="h-3 w-3" /> {r}
                </button>
              ))}
            </div>
          </div>
        )}
      </form>

      {/* Popular Bengaluru Localities */}
      {popularLocalities.length > 0 && (
        <div
          className="mt-4 flex flex-wrap items-center gap-1.5 border-t pt-3.5"
          style={{ borderColor: "var(--color-border)" }}
        >
          <span
            className="text-[11px] font-bold uppercase tracking-wider mr-1"
            style={{ color: "var(--color-text-muted)" }}
          >
            {t("common.footer.popularLocalities")}:
          </span>
          {popularLocalities.map((l) => (
            <Link
              key={l.id}
              href={`/properties?${
                purpose === "commercial"
                  ? `property_group=commercial&locality_slug=${l.slug}`
                  : `listing_type=${purpose}&locality_slug=${l.slug}`
              }`}
              className="rounded-full border px-2.5 py-1 text-[11px] font-semibold transition hover:opacity-80"
              style={{
                borderColor: "var(--color-border)",
                backgroundColor: "var(--color-surface)",
                color: "var(--color-text)",
              }}
            >
              {l.locality} ›
            </Link>
          ))}
          <Link
            href="/properties/bengaluru"
            className="ml-1 text-[11px] font-bold hover:underline"
            style={{ color: "var(--color-primary)" }}
          >
            All Localities →
          </Link>
        </div>
      )}
    </div>
  );
}
