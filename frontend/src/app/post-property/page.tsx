"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ChevronRight,
  Sparkles,
  ShieldCheck,
  UserCheck,
  AlertCircle,
  Loader2,
  CheckCircle2,
  Lock,
} from "lucide-react";
import { apiFetch, formatINR } from "@/lib/api";
import { BUILDING_AGE_OPTIONS } from "@/lib/constants";
import {
  BengaluruRegion,
  BengaluruLocality,
  fetchBengaluruRegions,
} from "@/lib/locations";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import {
  POST_CATEGORIES,
  PostCategoryId,
  SALE_HOUSE_TYPES,
  RENT_HOUSE_TYPES,
  COMMERCIAL_SUBTYPES,
  PG_SUBTYPES,
  NEW_PROJECT_PROPERTY_TYPES,
  BHK_OPTIONS,
  BATHROOM_OPTIONS,
  CAR_PARKING_OPTIONS,
  FURNISHING_OPTIONS,
  FACING_OPTIONS,
  MONTHS,
  TOWERS_OPTIONS,
  FLOORS_RANGE_OPTIONS,
  AREA_UNITS,
  COMMON_AMENITIES,
  generateSmartListingCopy,
} from "@/components/post-property/postPropertyConfig";
import BengaluruLocationPicker from "@/components/post-property/BengaluruLocationPicker";
import PhotoUploadGrid from "@/components/post-property/PhotoUploadGrid";
import PostSuccessScreen from "@/components/post-property/PostSuccessScreen";

const DRAFT_KEY = "ih_post_property_draft_v3";

function PillGroup({
  label,
  required,
  options,
  value,
  onChange,
}: {
  label: string;
  required?: boolean;
  options: readonly (string | { label: string; value: string })[];
  value: string;
  onChange: (val: string) => void;
}) {
  return (
    <div>
      <label className="text-xs font-bold text-[var(--color-text-muted)]">
        {label} {required ? <span className="text-rose-500">*</span> : null}
      </label>
      <div className="mt-2 flex flex-wrap gap-2">
        {options.map((opt) => {
          const optLabel = typeof opt === "string" ? opt : opt.label;
          const optVal = typeof opt === "string" ? opt : opt.value;
          const active = value === optVal;
          return (
            <button
              key={optVal}
              type="button"
              onClick={() => onChange(optVal)}
              className={`rounded-lg border px-3.5 py-2 text-xs font-bold transition ${
                active
                  ? "border-[var(--color-primary)] bg-blue-50 text-[var(--color-primary)] ring-2 ring-blue-100"
                  : "bg-[var(--color-card)] text-[var(--color-text)] hover:bg-[var(--color-surface)]"
              }`}
              style={!active ? { borderColor: "var(--color-border)" } : undefined}
            >
              {optLabel}
            </button>
          );
        })}
      </div>
    </div>
  );
}

const INITIAL_FORM = {
  // Type / Subtype
  property_type_label: "Flats / Apartments",
  backend_category: "apartment",
  property_subtype: "flats_apartments",
  listing_type: "buy" as "buy" | "rent" | "pg",

  // Common residential/commercial fields
  bhk: "2 BHK",
  bathrooms: "2",
  furnishing_status: "semi_furnished",
  project_status: "ready_to_move",
  listed_by_label: "Owner",
  super_builtup_sqft: "",
  carpet_area_sqft: "",
  bachelors_allowed: "Yes",
  meals_included: "Yes",
  maintenance_monthly: "",
  total_floors: "",
  floor_no: "",
  car_parking: "1",
  facing: "East",
  building_age: "New Building",
  project_name: "",
  washrooms: "",
  is_resale: false,

  // Lands & Plots
  plot_purpose: "For Sale",
  plot_area: "",
  area_unit: "sqft",
  plot_length: "",
  plot_breadth: "",

  // New Projects & Properties
  project_type: "Residential",
  developer_name: "",
  rera_number: "",
  launch_month: "",
  launch_year: "",
  possession_month: "",
  possession_year: "",
  price_from: "",
  price_to: "",
  pricing_type: "All Inclusive",
  key_amenities_text: "",
  no_of_towers: "1 to 3",
  no_of_floors_range: "6 to 10",
  total_units: "",
  open_area_pct: "",

  // Amenities & Copy
  amenities: ["24x7 Security", "Power Backup", "Covered Parking"] as string[],
  title: "",
  description: "",
  price_inr: "",

  // Bengaluru-only location
  region_id: "",
  region_name: "",
  location_id: "",
  locality: "",
  pincode: "",
  address: "",
  latitude: "",
  longitude: "",

  // Contact / Owner (internal when agent posts)
  contact_name: "",
  contact_phone: "",
  contact_email: "",
  internal_owner_name: "",
  internal_owner_phone: "",
  internal_owner_email: "",
};

export default function PostPropertyPage() {
  const { user } = useAuth();
  const { t } = useLanguage();
  const isAgent = user?.role === "agent";

  const [selectedCategory, setSelectedCategory] = useState<PostCategoryId | null>(null);
  const [form, setForm] = useState(INITIAL_FORM);
  const [regions, setRegions] = useState<BengaluruRegion[]>([]);

  const [uploadFiles, setUploadFiles] = useState<File[]>([]);
  const [previewUrls, setPreviewUrls] = useState<string[]>([]);
  const [uploadProgress, setUploadProgress] = useState<{ done: number; total: number } | null>(null);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [publishedProp, setPublishedProp] = useState<any>(null);

  // Load Bengaluru regions
  useEffect(() => {
    fetchBengaluruRegions(false).then(setRegions).catch(() => {});
  }, []);

  // Restore draft
  useEffect(() => {
    try {
      const saved = localStorage.getItem(DRAFT_KEY);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (parsed.selectedCategory) setSelectedCategory(parsed.selectedCategory);
        if (parsed.form) setForm((prev) => ({ ...prev, ...parsed.form }));
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  // Save draft
  useEffect(() => {
    try {
      localStorage.setItem(DRAFT_KEY, JSON.stringify({ selectedCategory, form }));
    } catch {
      // ignore storage errors
    }
  }, [selectedCategory, form]);

  // Sync logged-in user contact defaults
  useEffect(() => {
    if (!user) return;
    setForm((prev) => ({
      ...prev,
      listed_by_label:
        user.role === "agent"
          ? "Dealer"
          : user.role === "builder"
          ? "Builder"
          : prev.listed_by_label || "Owner",
      contact_name: prev.contact_name || user.full_name || "",
      contact_phone: prev.contact_phone || user.phone || "",
      contact_email: prev.contact_email || user.email || "",
    }));
  }, [user]);

  const handleChooseCategory = (catId: PostCategoryId) => {
    const meta = POST_CATEGORIES.find((c) => c.id === catId)!;
    setSelectedCategory(catId);
    setError("");
    setForm((prev) => {
      const next = {
        ...prev,
        listing_type: meta.defaultListingType,
        backend_category: meta.defaultBackendCategory,
      };
      if (catId === "sale_houses_apartments") {
        next.property_type_label = SALE_HOUSE_TYPES[0].label;
        next.backend_category = SALE_HOUSE_TYPES[0].backendCategory;
        next.property_subtype = SALE_HOUSE_TYPES[0].subtype;
        next.project_status = "ready_to_move";
      } else if (catId === "rent_houses_apartments") {
        next.property_type_label = RENT_HOUSE_TYPES[0].label;
        next.backend_category = RENT_HOUSE_TYPES[0].backendCategory;
        next.property_subtype = RENT_HOUSE_TYPES[0].subtype;
      } else if (catId === "sale_new_projects") {
        next.property_type_label = NEW_PROJECT_PROPERTY_TYPES[0].label;
        next.backend_category = NEW_PROJECT_PROPERTY_TYPES[0].backendCategory;
        next.property_subtype = "new_project";
        next.project_status = "new_launch";
        next.listed_by_label = isAgent ? "Channel Partner" : "Builder";
      } else if (catId === "lands_plots") {
        next.plot_purpose = "For Sale";
        next.listing_type = "buy";
        next.backend_category = "plot";
        next.property_subtype = "plot";
        next.property_type_label = "Plot / Land";
      } else if (catId === "rent_shops_offices" || catId === "sale_shops_offices") {
        next.property_type_label = COMMERCIAL_SUBTYPES[0].label;
        next.property_subtype = COMMERCIAL_SUBTYPES[0].subtype;
        next.backend_category = "commercial";
        next.listing_type = catId === "rent_shops_offices" ? "rent" : "buy";
      } else if (catId === "pg_guest_houses") {
        next.property_type_label = PG_SUBTYPES[1].label;
        next.property_subtype = PG_SUBTYPES[1].subtype;
        next.backend_category = "pg_coliving";
        next.listing_type = "pg";
      }
      return next;
    });
  };

  const handleWriteForMe = () => {
    if (!selectedCategory) return;
    const { title, description } = generateSmartListingCopy({
      postCategory: selectedCategory,
      typeLabel: form.property_type_label,
      bhk: form.bhk,
      bathrooms: form.bathrooms,
      furnishing: form.furnishing_status,
      superBuiltup: form.super_builtup_sqft,
      plotArea: form.plot_area,
      areaUnit: form.area_unit,
      projectName: form.project_name,
      locality: form.locality,
      regionName: form.region_name,
      facing: form.facing,
      buildingAge: form.building_age,
      amenities: form.amenities,
      bachelorsAllowed: selectedCategory === "rent_houses_apartments" ? form.bachelors_allowed === "Yes" : null,
      mealsIncluded: selectedCategory === "pg_guest_houses" ? form.meals_included === "Yes" : null,
      developerName: form.developer_name,
    });
    setForm((prev) => ({ ...prev, title, description }));
  };

  const toggleAmenity = (name: string) => {
    setForm((prev) => ({
      ...prev,
      amenities: prev.amenities.includes(name)
        ? prev.amenities.filter((a) => a !== name)
        : [...prev.amenities, name],
    }));
  };

  const movePhoto = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= uploadFiles.length) return;
    setUploadFiles((prev) => {
      const copy = [...prev];
      [copy[idx], copy[target]] = [copy[target], copy[idx]];
      return copy;
    });
    setPreviewUrls((prev) => {
      const copy = [...prev];
      [copy[idx], copy[target]] = [copy[target], copy[idx]];
      return copy;
    });
  };

  const setPrimaryPhoto = (idx: number) => {
    if (idx <= 0 || idx >= uploadFiles.length) return;
    setUploadFiles((prev) => {
      const copy = [...prev];
      const [picked] = copy.splice(idx, 1);
      return [picked, ...copy];
    });
    setPreviewUrls((prev) => {
      const copy = [...prev];
      const [picked] = copy.splice(idx, 1);
      return [picked, ...copy];
    });
  };

  const parsePlusInt = (val: string): number => {
    if (!val) return 0;
    if (val.endsWith("+")) return Number(val.replace("+", "")) + 1;
    return Number(val) || 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting || !selectedCategory) return;
    setError("");

    // Frontend validations
    if (!user) {
      setError("Please sign in with your mobile number first so your property is saved under My Properties.");
      return;
    }
    if (isAgent && !user.phone) {
      setError("Your agent account does not have a verified mobile number configured. Please update your profile before posting.");
      return;
    }
    if (!form.region_id || !form.location_id) {
      setError("Please select a valid Bengaluru Zone and Locality.");
      return;
    }
    if (!form.pincode.trim() || !/^(560|561|562)\d{3}$/.test(form.pincode.trim())) {
      setError("Please enter a valid 6-digit Bengaluru PIN code (starting with 560, 561, or 562).");
      return;
    }
    if (!form.address.trim()) {
      setError("Please enter the complete property address or landmark.");
      return;
    }
    if (!form.title.trim() || form.title.trim().length < 5) {
      setError("Please enter an Ad Title (at least 5 characters) or click 'Write for me'.");
      return;
    }
    if (!form.description.trim() || form.description.trim().length < 20) {
      setError("Please enter a Description (at least 20 characters) or click 'Write for me'.");
      return;
    }

    const effectivePrice =
      selectedCategory === "sale_new_projects"
        ? Number(form.price_from) || 0
        : Number(form.price_inr) || 0;
    if (effectivePrice <= 0) {
      setError(selectedCategory === "sale_new_projects" ? "Please enter a valid 'Price from' amount." : "Please enter a valid Price.");
      return;
    }

    // Area calculation
    const unitMeta = AREA_UNITS.find((u) => u.value === form.area_unit) || AREA_UNITS[0];
    let builtUpSqft = Number(form.super_builtup_sqft) || 0;
    let plotAreaSqft: number | null = null;
    if (selectedCategory === "lands_plots") {
      const rawPlot = Number(form.plot_area) || 0;
      if (rawPlot <= 0) {
        setError("Please enter a valid Plot Area.");
        return;
      }
      plotAreaSqft = Math.round(rawPlot * unitMeta.toSqft);
      builtUpSqft = plotAreaSqft;
    } else if (selectedCategory !== "pg_guest_houses") {
      if (builtUpSqft <= 0) {
        setError("Please enter a valid Super Builtup Area (sq.ft).");
        return;
      }
    } else {
      builtUpSqft = builtUpSqft || 300;
    }

    const postedByType = isAgent
      ? "agent"
      : form.listed_by_label === "Builder"
      ? "builder"
      : "owner";

    // Combine extra category-specific fields into extra_specs JSON
    const extraSpecs: Record<string, any> = {
      property_type_label: form.property_type_label,
      listed_by_label: isAgent ? "Agent – Indian Homes Properties" : form.listed_by_label,
    };
    if (selectedCategory === "lands_plots") {
      extraSpecs.plot_purpose = form.plot_purpose;
      extraSpecs.area_unit = form.area_unit;
      extraSpecs.plot_area_original = Number(form.plot_area) || null;
    }
    if (selectedCategory === "sale_new_projects") {
      extraSpecs.project_type = form.project_type;
      extraSpecs.developer_name = form.developer_name.trim() || null;
      extraSpecs.launch_month = form.launch_month || null;
      extraSpecs.launch_year = form.launch_year || null;
      extraSpecs.possession_month = form.possession_month || null;
      extraSpecs.possession_year = form.possession_year || null;
      extraSpecs.price_to_inr = Number(form.price_to) || null;
      extraSpecs.pricing_type = form.pricing_type;
      extraSpecs.no_of_towers = form.no_of_towers;
      extraSpecs.no_of_floors_range = form.no_of_floors_range;
      extraSpecs.total_units = Number(form.total_units) || null;
      extraSpecs.open_area_pct = Number(form.open_area_pct) || null;
    }

    const mergedAmenities = Array.from(
      new Set([
        ...form.amenities,
        ...form.key_amenities_text
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
      ])
    );

    setSubmitting(true);
    try {
      const payload = {
        title: form.title.trim(),
        description: form.description.trim(),
        listing_type:
          selectedCategory === "lands_plots"
            ? form.plot_purpose === "For Rent"
              ? "rent"
              : "buy"
            : form.listing_type,
        category: form.backend_category,
        post_category: selectedCategory,
        property_subtype: form.property_subtype,
        posted_by_type: postedByType,
        is_zero_brokerage: !isAgent && postedByType === "owner",
        is_new_project: selectedCategory === "sale_new_projects",
        is_recently_launched: selectedCategory === "sale_new_projects" || form.project_status === "new_launch",
        is_resale: selectedCategory === "sale_houses_apartments" ? form.is_resale : false,
        state_name: "Karnataka",
        city_name: "Bengaluru",
        region_id: Number(form.region_id),
        location_id: Number(form.location_id),
        locality: form.locality,
        pincode: form.pincode.trim(),
        address: form.address.trim(),
        latitude: form.latitude ? Number(form.latitude) : null,
        longitude: form.longitude ? Number(form.longitude) : null,
        price_inr: effectivePrice,
        maintenance_monthly_inr: form.maintenance_monthly ? Number(form.maintenance_monthly) : null,
        bedrooms:
          selectedCategory === "sale_houses_apartments" || selectedCategory === "rent_houses_apartments"
            ? form.bhk === "0 RK"
              ? 0
              : form.bhk === "1 RK"
              ? 1
              : parsePlusInt(form.bhk)
            : 0,
        room_configuration:
          selectedCategory === "sale_houses_apartments" || selectedCategory === "rent_houses_apartments"
            ? form.bhk || "2 BHK"
            : null,
        bathrooms:
          selectedCategory === "sale_houses_apartments" || selectedCategory === "rent_houses_apartments"
            ? parsePlusInt(form.bathrooms)
            : 0,
        built_up_area_sqft: builtUpSqft,
        carpet_area_sqft: form.carpet_area_sqft ? Number(form.carpet_area_sqft) : null,
        plot_area_sqft: plotAreaSqft,
        plot_length_ft: form.plot_length ? Number(form.plot_length) : null,
        plot_breadth_ft: form.plot_breadth ? Number(form.plot_breadth) : null,
        washrooms: form.washrooms ? Number(form.washrooms) : null,
        furnishing_status: form.furnishing_status,
        parking_count: parsePlusInt(form.car_parking),
        facing: form.facing,
        floor_number: form.floor_no !== "" ? Number(form.floor_no) : null,
        total_floors: form.total_floors !== "" ? Number(form.total_floors) : null,
        building_age: form.building_age,
        possession_status: form.project_status,
        project_name: form.project_name.trim() || null,
        bachelors_allowed:
          selectedCategory === "rent_houses_apartments" ? form.bachelors_allowed === "Yes" : null,
        meals_included:
          selectedCategory === "pg_guest_houses" ? form.meals_included === "Yes" : null,
        rera_registered: Boolean(form.rera_number.trim()),
        rera_number: form.rera_number.trim() || null,
        extra_specs: extraSpecs,
        amenity_names: mergedAmenities,
        image_urls: [],
        owner_contact_name: isAgent ? form.internal_owner_name.trim() || null : form.contact_name.trim(),
        owner_contact_phone: isAgent ? form.internal_owner_phone.trim() || null : form.contact_phone.trim(),
        owner_contact_email: isAgent ? form.internal_owner_email.trim() || null : form.contact_email.trim() || null,
        status: "published",
      };

      const created = await apiFetch("/properties/free-post", {
        method: "POST",
        auth: true,
        body: JSON.stringify(payload),
      });

      // Upload all selected photos sequentially with progress bar
      if (uploadFiles.length > 0) {
        setUploadProgress({ done: 0, total: uploadFiles.length });
        for (let i = 0; i < uploadFiles.length; i++) {
          const fd = new FormData();
          fd.append("file", uploadFiles[i]);
          await apiFetch(`/properties/${created.id}/images`, {
            method: "POST",
            auth: true,
            body: fd,
          });
          setUploadProgress({ done: i + 1, total: uploadFiles.length });
        }
      }

      // Fetch confirmed property with saved images from backend
      const confirmed = await apiFetch(`/properties/${created.slug}`, { auth: true }).catch(() => created);

      try {
        localStorage.removeItem(DRAFT_KEY);
      } catch {
        // ignore
      }
      setUploadProgress(null);
      setPublishedProp(confirmed);
    } catch (err: any) {
      setUploadProgress(null);
      setError(err?.message || "Failed to post property. Please check your details and try again.");
    } finally {
      setSubmitting(false);
    }
  };

  const resetForAnother = () => {
    setPublishedProp(null);
    setSelectedCategory(null);
    setForm(INITIAL_FORM);
    setUploadFiles([]);
    setPreviewUrls([]);
    setError("");
  };

  if (publishedProp) {
    return <PostSuccessScreen property={publishedProp} onPostAnother={resetForAnother} />;
  }

  const activeCategoryMeta = POST_CATEGORIES.find((c) => c.id === selectedCategory);

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-8 sm:py-10">
      <div className="mx-auto max-w-4xl px-4 sm:px-6">
        {/* Page Heading */}
        <div className="text-center">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 px-3.5 py-1 text-xs font-extrabold text-white shadow-sm">
            <ShieldCheck className="h-3.5 w-3.5" /> Bengaluru Only • Verified Marketplace
          </span>
          <h1 className="mt-3 text-2xl font-extrabold uppercase tracking-tight text-[var(--color-text)] sm:text-3xl">
            {t("properties.postTitle")}
          </h1>
          <p className="mt-1 text-sm text-[var(--color-text-muted)]">
            {t("properties.postSubtitle")}
          </p>
        </div>

        {/* SCREEN 1: CATEGORY SELECTOR (7 Customer-Reference Categories) */}
        {!selectedCategory ? (
          <div className="card-premium mt-7 overflow-hidden">
            <div className="border-b px-6 py-4" style={{ borderColor: "var(--color-border)" }}>
              <h2 className="text-sm font-extrabold uppercase tracking-wide text-[var(--color-text)]">
                {t("properties.chooseCategory")}
              </h2>
              <p className="mt-0.5 text-xs text-[var(--color-text-muted)]">
                Select the exact category that matches your Bengaluru property.
              </p>
            </div>
            <div className="divide-y" style={{ borderColor: "var(--color-border)" }}>
              {POST_CATEGORIES.map((cat) => (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() => handleChooseCategory(cat.id)}
                  data-testid={`post-category-${cat.id}`}
                  className="flex w-full items-center justify-between gap-4 px-6 py-4 text-left transition hover:bg-[var(--color-surface)]"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-base font-bold text-[var(--color-text)]">{cat.label}</span>
                      <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-blue-700">
                        {cat.purposeBadge}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-[var(--color-text-muted)]">{cat.shortDesc}</p>
                  </div>
                  <ChevronRight className="h-5 w-5 shrink-0 text-slate-400" />
                </button>
              ))}
            </div>
          </div>
        ) : (
          /* SCREEN 2: CATEGORY-SPECIFIC PROPERTY FORM */
          <form onSubmit={handleSubmit} className="card-premium mt-7 divide-y overflow-hidden" style={{ borderColor: "var(--color-border)" }}>
            {/* SELECTED CATEGORY BAR */}
            <div className="px-6 py-4 bg-[var(--color-surface)]/50">
              <p className="text-xs font-extrabold uppercase tracking-wide text-[var(--color-text)]">
                Selected Category
              </p>
              <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-[var(--color-text-muted)]">
                <span>
                  Properties / <strong className="text-[var(--color-text)]">{activeCategoryMeta?.label}</strong>
                </span>
                <button
                  type="button"
                  onClick={() => setSelectedCategory(null)}
                  className="font-extrabold text-[var(--color-primary)] underline underline-offset-2 hover:opacity-80"
                >
                  Change
                </button>
              </div>
            </div>

            {error && (
              <div className="px-6 py-4 bg-rose-50 text-rose-700 flex items-start gap-2 text-xs font-bold">
                <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                <span>{error}</span>
              </div>
            )}

            {/* INCLUDE SOME DETAILS */}
            <div className="p-6 space-y-6">
              <h2 className="text-base font-extrabold uppercase tracking-wide text-[var(--color-text)]">
                Include Some Details
              </h2>

              {/* === CATEGORY 1: FOR SALE: HOUSES & APARTMENTS === */}
              {selectedCategory === "sale_houses_apartments" && (
                <div className="space-y-5">
                  <PillGroup
                    label="Type"
                    required
                    options={SALE_HOUSE_TYPES.map((t) => t.label)}
                    value={form.property_type_label}
                    onChange={(label) => {
                      const found = SALE_HOUSE_TYPES.find((t) => t.label === label)!;
                      setForm({
                        ...form,
                        property_type_label: label,
                        backend_category: found.backendCategory,
                        property_subtype: found.subtype,
                      });
                    }}
                  />
                  <div>
                    <label className="mb-1.5 block text-xs font-extrabold uppercase tracking-wider text-slate-700">
                      Select Room Configuration *
                    </label>
                    <select
                      aria-label="Select Room Configuration"
                      data-testid="room-configuration-select"
                      value={form.bhk}
                      onChange={(e) => setForm({ ...form, bhk: e.target.value })}
                      className="input-premium mb-2 bg-white font-semibold"
                    >
                      {BHK_OPTIONS.map((opt) => (
                        <option key={opt} value={opt}>
                          {opt}
                        </option>
                      ))}
                    </select>
                    <PillGroup label="Room Configuration" options={BHK_OPTIONS} value={form.bhk} onChange={(v) => setForm({ ...form, bhk: v })} />
                  </div>
                  <PillGroup label="Bathrooms" options={BATHROOM_OPTIONS} value={form.bathrooms} onChange={(v) => setForm({ ...form, bathrooms: v })} />
                  <PillGroup label="Furnishing" options={FURNISHING_OPTIONS} value={form.furnishing_status} onChange={(v) => setForm({ ...form, furnishing_status: v })} />
                  <PillGroup
                    label="Project Status"
                    options={[
                      { label: "Ready to Move", value: "ready_to_move" },
                      { label: "Under Construction", value: "under_construction" },
                      { label: "New Launch", value: "new_launch" },
                    ]}
                    value={form.project_status}
                    onChange={(v) => setForm({ ...form, project_status: v })}
                  />
                  {!isAgent && (
                    <PillGroup
                      label="Listed by"
                      options={["Builder", "Dealer", "Owner"]}
                      value={form.listed_by_label}
                      onChange={(v) => setForm({ ...form, listed_by_label: v })}
                    />
                  )}
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Super Builtup area sqft *</label>
                      <input required type="number" min={1} value={form.super_builtup_sqft} onChange={(e) => setForm({ ...form, super_builtup_sqft: e.target.value })} placeholder="e.g. 1450" className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Carpet Area sqft *</label>
                      <input type="number" min={1} value={form.carpet_area_sqft} onChange={(e) => setForm({ ...form, carpet_area_sqft: e.target.value })} placeholder="e.g. 1150" className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Building Age</label>
                      <select value={form.building_age} onChange={(e) => setForm({ ...form, building_age: e.target.value })} className="input-premium mt-1">
                        {BUILDING_AGE_OPTIONS.map((a) => <option key={a} value={a}>{a}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Maintenance (Monthly ₹)</label>
                      <input type="number" min={0} value={form.maintenance_monthly} onChange={(e) => setForm({ ...form, maintenance_monthly: e.target.value })} placeholder="e.g. 3500" className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Total Floors</label>
                      <input type="number" min={0} value={form.total_floors} onChange={(e) => setForm({ ...form, total_floors: e.target.value })} placeholder="e.g. 12" className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Floor No</label>
                      <input type="number" min={0} value={form.floor_no} onChange={(e) => setForm({ ...form, floor_no: e.target.value })} placeholder="e.g. 4" className="input-premium mt-1" />
                    </div>
                  </div>
                  <PillGroup label="Car Parking" options={CAR_PARKING_OPTIONS} value={form.car_parking} onChange={(v) => setForm({ ...form, car_parking: v })} />
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Facing</label>
                      <select value={form.facing} onChange={(e) => setForm({ ...form, facing: e.target.value })} className="input-premium mt-1">
                        {FACING_OPTIONS.map((f) => <option key={f} value={f}>{f}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Project Name ({form.project_name.length} / 70)</label>
                      <input maxLength={70} value={form.project_name} onChange={(e) => setForm({ ...form, project_name: e.target.value })} placeholder="e.g. Prestige Lakeside Habitat" className="input-premium mt-1" />
                    </div>
                  </div>
                  <label className="flex items-center gap-2 rounded-xl border p-3 text-xs font-bold cursor-pointer" style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}>
                    <input type="checkbox" checked={form.is_resale} onChange={(e) => setForm({ ...form, is_resale: e.target.checked })} />
                    Mark as Resale Property
                  </label>
                </div>
              )}

              {/* === CATEGORY 2: FOR RENT: HOUSES & APARTMENTS === */}
              {selectedCategory === "rent_houses_apartments" && (
                <div className="space-y-5">
                  <PillGroup
                    label="Type"
                    required
                    options={RENT_HOUSE_TYPES.map((t) => t.label)}
                    value={form.property_type_label}
                    onChange={(label) => {
                      const found = RENT_HOUSE_TYPES.find((t) => t.label === label)!;
                      setForm({
                        ...form,
                        property_type_label: label,
                        backend_category: found.backendCategory,
                        property_subtype: found.subtype,
                      });
                    }}
                  />
                  <div>
                    <label className="mb-1.5 block text-xs font-extrabold uppercase tracking-wider text-slate-700">
                      Select Room Configuration *
                    </label>
                    <select
                      aria-label="Select Room Configuration"
                      data-testid="room-configuration-select"
                      value={form.bhk}
                      onChange={(e) => setForm({ ...form, bhk: e.target.value })}
                      className="input-premium mb-2 bg-white font-semibold"
                    >
                      {BHK_OPTIONS.map((opt) => (
                        <option key={opt} value={opt}>
                          {opt}
                        </option>
                      ))}
                    </select>
                    <PillGroup label="Room Configuration" options={BHK_OPTIONS} value={form.bhk} onChange={(v) => setForm({ ...form, bhk: v })} />
                  </div>
                  <PillGroup label="Bathrooms" options={BATHROOM_OPTIONS} value={form.bathrooms} onChange={(v) => setForm({ ...form, bathrooms: v })} />
                  <PillGroup label="Furnishing" options={FURNISHING_OPTIONS} value={form.furnishing_status} onChange={(v) => setForm({ ...form, furnishing_status: v })} />
                  {!isAgent && (
                    <PillGroup
                      label="Listed by"
                      options={["Builder", "Dealer", "Owner"]}
                      value={form.listed_by_label}
                      onChange={(v) => setForm({ ...form, listed_by_label: v })}
                    />
                  )}
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Super Builtup area sqft *</label>
                      <input required type="number" min={1} value={form.super_builtup_sqft} onChange={(e) => setForm({ ...form, super_builtup_sqft: e.target.value })} placeholder="e.g. 1200" className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Carpet Area sqft *</label>
                      <input type="number" min={1} value={form.carpet_area_sqft} onChange={(e) => setForm({ ...form, carpet_area_sqft: e.target.value })} placeholder="e.g. 980" className="input-premium mt-1" />
                    </div>
                  </div>
                  <PillGroup label="Bachelors Allowed" options={["No", "Yes"]} value={form.bachelors_allowed} onChange={(v) => setForm({ ...form, bachelors_allowed: v })} />
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Building Age</label>
                      <select value={form.building_age} onChange={(e) => setForm({ ...form, building_age: e.target.value })} className="input-premium mt-1">
                        {BUILDING_AGE_OPTIONS.map((a) => <option key={a} value={a}>{a}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Maintenance (Monthly ₹)</label>
                      <input type="number" min={0} value={form.maintenance_monthly} onChange={(e) => setForm({ ...form, maintenance_monthly: e.target.value })} placeholder="e.g. 3000" className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Total Floors</label>
                      <input type="number" min={0} value={form.total_floors} onChange={(e) => setForm({ ...form, total_floors: e.target.value })} className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Floor No</label>
                      <input type="number" min={0} value={form.floor_no} onChange={(e) => setForm({ ...form, floor_no: e.target.value })} className="input-premium mt-1" />
                    </div>
                  </div>
                  <PillGroup label="Car Parking" options={CAR_PARKING_OPTIONS} value={form.car_parking} onChange={(v) => setForm({ ...form, car_parking: v })} />
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Facing</label>
                      <select value={form.facing} onChange={(e) => setForm({ ...form, facing: e.target.value })} className="input-premium mt-1">
                        {FACING_OPTIONS.map((f) => <option key={f} value={f}>{f}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Project Name ({form.project_name.length} / 70)</label>
                      <input maxLength={70} value={form.project_name} onChange={(e) => setForm({ ...form, project_name: e.target.value })} className="input-premium mt-1" />
                    </div>
                  </div>
                </div>
              )}

              {/* === CATEGORY 3: FOR SALE: NEW PROJECTS & PROPERTIES === */}
              {selectedCategory === "sale_new_projects" && (
                <div className="space-y-5">
                  <div>
                    <label className="text-xs font-bold text-[var(--color-text-muted)]">Project Name ({form.project_name.length} / 70)</label>
                    <input maxLength={70} value={form.project_name} onChange={(e) => setForm({ ...form, project_name: e.target.value })} placeholder="e.g. Brigade Sanctuary" className="input-premium mt-1" />
                  </div>
                  <PillGroup label="Project Type" required options={["Residential", "Commercial"]} value={form.project_type} onChange={(v) => setForm({ ...form, project_type: v })} />
                  <PillGroup
                    label="Project Status"
                    required
                    options={[
                      { label: "New Launch", value: "new_launch" },
                      { label: "Under Construction", value: "under_construction" },
                    ]}
                    value={form.project_status}
                    onChange={(v) => setForm({ ...form, project_status: v })}
                  />
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Type of Property *</label>
                      <select
                        value={form.property_type_label}
                        onChange={(e) => {
                          const found = NEW_PROJECT_PROPERTY_TYPES.find((t) => t.label === e.target.value)!;
                          setForm({ ...form, property_type_label: found.label, backend_category: found.backendCategory });
                        }}
                        className="input-premium mt-1"
                      >
                        {NEW_PROJECT_PROPERTY_TYPES.map((t) => <option key={t.label} value={t.label}>{t.label}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Developer / Builder Name</label>
                      <input value={form.developer_name} onChange={(e) => setForm({ ...form, developer_name: e.target.value })} placeholder="e.g. Prestige Group" className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Carpet Area sqft *</label>
                      <input type="number" min={1} value={form.carpet_area_sqft} onChange={(e) => setForm({ ...form, carpet_area_sqft: e.target.value })} className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Super Builtup area sqft *</label>
                      <input required type="number" min={1} value={form.super_builtup_sqft} onChange={(e) => setForm({ ...form, super_builtup_sqft: e.target.value })} className="input-premium mt-1" />
                    </div>
                    <div className="sm:col-span-2">
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">RERA Registration No</label>
                      <input value={form.rera_number} onChange={(e) => setForm({ ...form, rera_number: e.target.value })} placeholder="e.g. PRM/KA/RERA/1251/446/PR/..." className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Project Launch Month</label>
                      <select value={form.launch_month} onChange={(e) => setForm({ ...form, launch_month: e.target.value })} className="input-premium mt-1">
                        <option value="">Select month...</option>
                        {MONTHS.map((m) => <option key={m} value={m}>{m}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Project Launch Year</label>
                      <input type="number" min={2015} max={2035} value={form.launch_year} onChange={(e) => setForm({ ...form, launch_year: e.target.value })} placeholder="e.g. 2026" className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Expected Possession Month</label>
                      <select value={form.possession_month} onChange={(e) => setForm({ ...form, possession_month: e.target.value })} className="input-premium mt-1">
                        <option value="">Select month...</option>
                        {MONTHS.map((m) => <option key={m} value={m}>{m}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Expected Possession Year</label>
                      <input type="number" min={2026} max={2040} value={form.possession_year} onChange={(e) => setForm({ ...form, possession_year: e.target.value })} placeholder="e.g. 2029" className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Price from (₹) *</label>
                      <input required type="number" min={1} value={form.price_from} onChange={(e) => setForm({ ...form, price_from: e.target.value })} placeholder="e.g. 9500000" className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Price to (₹)</label>
                      <input type="number" min={0} value={form.price_to} onChange={(e) => setForm({ ...form, price_to: e.target.value })} placeholder="e.g. 18500000" className="input-premium mt-1" />
                    </div>
                  </div>
                  <PillGroup label="Pricing Type" options={["All Inclusive", "Base Price"]} value={form.pricing_type} onChange={(v) => setForm({ ...form, pricing_type: v })} />
                  <div>
                    <label className="text-xs font-bold text-[var(--color-text-muted)]">Key Amenities (comma-separated)</label>
                    <input value={form.key_amenities_text} onChange={(e) => setForm({ ...form, key_amenities_text: e.target.value })} placeholder="Clubhouse, Rooftop Pool, EV Charging, Jogging Track" className="input-premium mt-1" />
                  </div>
                  <PillGroup label="No. of Towers" options={TOWERS_OPTIONS} value={form.no_of_towers} onChange={(v) => setForm({ ...form, no_of_towers: v })} />
                  <PillGroup label="No. of Floors" options={FLOORS_RANGE_OPTIONS} value={form.no_of_floors_range} onChange={(v) => setForm({ ...form, no_of_floors_range: v })} />
                  <div className="grid gap-4 sm:grid-cols-3">
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Total Units</label>
                      <input type="number" min={1} value={form.total_units} onChange={(e) => setForm({ ...form, total_units: e.target.value })} className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Facing</label>
                      <select value={form.facing} onChange={(e) => setForm({ ...form, facing: e.target.value })} className="input-premium mt-1">
                        {FACING_OPTIONS.map((f) => <option key={f} value={f}>{f}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Open Area (in %)</label>
                      <input type="number" min={0} max={100} value={form.open_area_pct} onChange={(e) => setForm({ ...form, open_area_pct: e.target.value })} placeholder="e.g. 75" className="input-premium mt-1" />
                    </div>
                  </div>
                  {!isAgent && (
                    <PillGroup label="Listed by" required options={["Channel Partner", "Builder", "Individual"]} value={form.listed_by_label} onChange={(v) => setForm({ ...form, listed_by_label: v })} />
                  )}
                </div>
              )}

              {/* === CATEGORY 4: LANDS & PLOTS === */}
              {selectedCategory === "lands_plots" && (
                <div className="space-y-5">
                  <PillGroup
                    label="Type"
                    required
                    options={["For Rent", "For Sale"]}
                    value={form.plot_purpose}
                    onChange={(v) => setForm({ ...form, plot_purpose: v, listing_type: v === "For Rent" ? "rent" : "buy" })}
                  />
                  {!isAgent && (
                    <PillGroup label="Listed by" options={["Builder", "Dealer", "Owner"]} value={form.listed_by_label} onChange={(v) => setForm({ ...form, listed_by_label: v })} />
                  )}
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Plot Area *</label>
                      <div className="mt-1 flex gap-2">
                        <input required type="number" min={1} value={form.plot_area} onChange={(e) => setForm({ ...form, plot_area: e.target.value })} placeholder="e.g. 1200" className="input-premium flex-1" />
                        <select value={form.area_unit} onChange={(e) => setForm({ ...form, area_unit: e.target.value })} className="input-premium w-28">
                          {AREA_UNITS.map((u) => <option key={u.value} value={u.value}>{u.label}</option>)}
                        </select>
                      </div>
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Facing</label>
                      <select value={form.facing} onChange={(e) => setForm({ ...form, facing: e.target.value })} className="input-premium mt-1">
                        {FACING_OPTIONS.map((f) => <option key={f} value={f}>{f}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Length (ft)</label>
                      <input type="number" min={1} value={form.plot_length} onChange={(e) => setForm({ ...form, plot_length: e.target.value })} placeholder="e.g. 40" className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Breadth (ft)</label>
                      <input type="number" min={1} value={form.plot_breadth} onChange={(e) => setForm({ ...form, plot_breadth: e.target.value })} placeholder="e.g. 30" className="input-premium mt-1" />
                    </div>
                    <div className="sm:col-span-2">
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Project / Layout Name ({form.project_name.length} / 70)</label>
                      <input maxLength={70} value={form.project_name} onChange={(e) => setForm({ ...form, project_name: e.target.value })} placeholder="e.g. BDA Approved Layout" className="input-premium mt-1" />
                    </div>
                  </div>
                </div>
              )}

              {/* === CATEGORY 5 & 6: FOR RENT / FOR SALE: SHOPS & OFFICES === */}
              {(selectedCategory === "rent_shops_offices" || selectedCategory === "sale_shops_offices") && (
                <div className="space-y-5">
                  <PillGroup
                    label="Commercial Type"
                    required
                    options={COMMERCIAL_SUBTYPES.map((t) => t.label)}
                    value={form.property_type_label}
                    onChange={(label) => {
                      const found = COMMERCIAL_SUBTYPES.find((t) => t.label === label)!;
                      setForm({ ...form, property_type_label: label, property_subtype: found.subtype });
                    }}
                  />
                  <PillGroup label="Furnishing" options={FURNISHING_OPTIONS} value={form.furnishing_status} onChange={(v) => setForm({ ...form, furnishing_status: v })} />
                  {selectedCategory === "sale_shops_offices" && (
                    <PillGroup
                      label="Project Status"
                      options={[
                        { label: "New Launch", value: "new_launch" },
                        { label: "Ready to Move", value: "ready_to_move" },
                        { label: "Under Construction", value: "under_construction" },
                      ]}
                      value={form.project_status}
                      onChange={(v) => setForm({ ...form, project_status: v })}
                    />
                  )}
                  {!isAgent && (
                    <PillGroup label="Listed by" options={["Builder", "Dealer", "Owner"]} value={form.listed_by_label} onChange={(v) => setForm({ ...form, listed_by_label: v })} />
                  )}
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Super Builtup area sqft *</label>
                      <input required type="number" min={1} value={form.super_builtup_sqft} onChange={(e) => setForm({ ...form, super_builtup_sqft: e.target.value })} placeholder="e.g. 2200" className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Carpet Area sqft *</label>
                      <input type="number" min={1} value={form.carpet_area_sqft} onChange={(e) => setForm({ ...form, carpet_area_sqft: e.target.value })} placeholder="e.g. 1800" className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Maintenance (Monthly ₹)</label>
                      <input type="number" min={0} value={form.maintenance_monthly} onChange={(e) => setForm({ ...form, maintenance_monthly: e.target.value })} className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Washrooms</label>
                      <input type="number" min={0} value={form.washrooms} onChange={(e) => setForm({ ...form, washrooms: e.target.value })} placeholder="e.g. 2" className="input-premium mt-1" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Building Age</label>
                      <select value={form.building_age} onChange={(e) => setForm({ ...form, building_age: e.target.value })} className="input-premium mt-1">
                        {BUILDING_AGE_OPTIONS.map((a) => <option key={a} value={a}>{a}</option>)}
                      </select>
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Project / Tech Park Name ({form.project_name.length} / 70)</label>
                      <input maxLength={70} value={form.project_name} onChange={(e) => setForm({ ...form, project_name: e.target.value })} className="input-premium mt-1" />
                    </div>
                  </div>
                  <PillGroup label="Car Parking" options={CAR_PARKING_OPTIONS} value={form.car_parking} onChange={(v) => setForm({ ...form, car_parking: v })} />
                </div>
              )}

              {/* === CATEGORY 7: PG & GUEST HOUSES === */}
              {selectedCategory === "pg_guest_houses" && (
                <div className="space-y-5">
                  <PillGroup
                    label="Subtype"
                    required
                    options={PG_SUBTYPES.map((t) => t.label)}
                    value={form.property_type_label}
                    onChange={(label) => {
                      const found = PG_SUBTYPES.find((t) => t.label === label)!;
                      setForm({ ...form, property_type_label: label, property_subtype: found.subtype });
                    }}
                  />
                  <PillGroup label="Furnishing" options={FURNISHING_OPTIONS} value={form.furnishing_status} onChange={(v) => setForm({ ...form, furnishing_status: v })} />
                  {!isAgent && (
                    <PillGroup label="Listed by" options={["Builder", "Dealer", "Owner"]} value={form.listed_by_label} onChange={(v) => setForm({ ...form, listed_by_label: v })} />
                  )}
                  <PillGroup label="Car Parking" options={CAR_PARKING_OPTIONS} value={form.car_parking} onChange={(v) => setForm({ ...form, car_parking: v })} />
                  <PillGroup label="Meals Included" options={["No", "Yes"]} value={form.meals_included} onChange={(v) => setForm({ ...form, meals_included: v })} />
                </div>
              )}

              {/* AMENITIES CHIPS */}
              {selectedCategory !== "lands_plots" && (
                <div>
                  <label className="text-xs font-bold text-[var(--color-text-muted)]">Amenities</label>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {COMMON_AMENITIES.map((am) => {
                      const active = form.amenities.includes(am);
                      return (
                        <button
                          key={am}
                          type="button"
                          onClick={() => toggleAmenity(am)}
                          className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                            active
                              ? "border-emerald-500 bg-emerald-50 text-emerald-700"
                              : "bg-[var(--color-card)] text-[var(--color-text-muted)] hover:bg-[var(--color-surface)]"
                          }`}
                          style={!active ? { borderColor: "var(--color-border)" } : undefined}
                        >
                          {active ? "✓ " : "+ "}
                          {am}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              {/* SMART SUGGESTED AD TITLE & DESCRIPTION ("Write for me") */}
              <div className="rounded-2xl border border-purple-200 bg-gradient-to-br from-purple-50/70 via-white to-blue-50/60 p-4 sm:p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-purple-100 px-3 py-1 text-[11px] font-extrabold text-purple-700">
                    <Sparkles className="h-3.5 w-3.5" /> Indian Homes Smart Assist
                  </span>
                  <button
                    type="button"
                    onClick={handleWriteForMe}
                    className="inline-flex items-center gap-1.5 rounded-full border border-purple-300 bg-white px-3.5 py-1.5 text-xs font-extrabold text-purple-700 shadow-sm transition hover:bg-purple-50"
                  >
                    <Sparkles className="h-3.5 w-3.5" /> Write for me
                  </button>
                </div>

                <div>
                  <div className="flex items-center justify-between">
                    <label className="text-xs font-bold text-slate-700">Ad title *</label>
                    <span className="text-[11px] text-slate-400">{form.title.length} / 70</span>
                  </div>
                  <input
                    required
                    maxLength={70}
                    value={form.title}
                    onChange={(e) => setForm({ ...form, title: e.target.value })}
                    placeholder="Mention key features of your property (e.g. 3 BHK Semi-Furnished Flat in Whitefield)"
                    className="input-premium mt-1 bg-white"
                  />
                </div>

                <div>
                  <div className="flex items-center justify-between">
                    <label className="text-xs font-bold text-slate-700">Description *</label>
                    <span className="text-[11px] text-slate-400">{form.description.length} / 4096</span>
                  </div>
                  <textarea
                    required
                    rows={4}
                    maxLength={4096}
                    value={form.description}
                    onChange={(e) => setForm({ ...form, description: e.target.value })}
                    placeholder="Include condition, features, nearby metro/schools, and highlights..."
                    className="input-premium mt-1 bg-white"
                  />
                </div>
              </div>
            </div>

            {/* SET A PRICE (Hidden for New Projects which has Price from / Price to) */}
            {selectedCategory !== "sale_new_projects" && (
              <div className="p-6 space-y-3">
                <h3 className="text-base font-extrabold uppercase tracking-wide text-[var(--color-text)]">
                  Set a Price
                </h3>
                <div className="max-w-md">
                  <label className="text-xs font-bold text-[var(--color-text-muted)]">
                    {form.listing_type === "rent" || form.listing_type === "pg" ? "Monthly Rent (₹) *" : "Price (₹) *"}
                  </label>
                  <div className="relative mt-1">
                    <span className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-sm font-extrabold text-slate-500">
                      ₹
                    </span>
                    <input
                      required
                      type="number"
                      min={1}
                      value={form.price_inr}
                      onChange={(e) => setForm({ ...form, price_inr: e.target.value })}
                      placeholder={form.listing_type === "rent" ? "e.g. 35000" : "e.g. 9500000"}
                      className="input-premium pl-8"
                    />
                  </div>
                  {Number(form.price_inr) > 0 && (
                    <p className="mt-1 text-xs font-bold text-emerald-700">
                      Formatted: {formatINR(Number(form.price_inr))}
                      {form.listing_type === "rent" || form.listing_type === "pg" ? " / month" : ""}
                    </p>
                  )}
                </div>
              </div>
            )}

            {/* UPLOAD UP TO 20 PHOTOS */}
            <div className="p-6">
              <PhotoUploadGrid
                files={uploadFiles}
                previewUrls={previewUrls}
                uploadProgress={uploadProgress}
                onAddFiles={(newFiles, newUrls) => {
                  setUploadFiles((prev) => [...prev, ...newFiles]);
                  setPreviewUrls((prev) => [...prev, ...newUrls]);
                }}
                onRemoveAt={(idx) => {
                  setUploadFiles((prev) => prev.filter((_, i) => i !== idx));
                  setPreviewUrls((prev) => prev.filter((_, i) => i !== idx));
                }}
                onMove={movePhoto}
                onSetPrimary={setPrimaryPhoto}
              />
            </div>

            {/* CONFIRM YOUR LOCATION (STRICT BENGALURU ONLY) */}
            <div className="p-6">
              <BengaluruLocationPicker
                regions={regions}
                regionId={form.region_id}
                locationId={form.location_id}
                locality={form.locality}
                pincode={form.pincode}
                address={form.address}
                onSelectRegion={(regionId, regionName) =>
                  setForm((f) => ({
                    ...f,
                    region_id: regionId,
                    region_name: regionName,
                    location_id: "",
                    locality: "",
                    pincode: "",
                  }))
                }
                onSelectLocality={(loc: BengaluruLocality) =>
                  setForm((f) => ({
                    ...f,
                    region_id: String(loc.region_id),
                    region_name: loc.region_name,
                    location_id: String(loc.id),
                    locality: loc.locality,
                    pincode: loc.pincode,
                    latitude: loc.latitude != null ? String(loc.latitude) : "",
                    longitude: loc.longitude != null ? String(loc.longitude) : "",
                  }))
                }
                onChangePincode={(pincode) => setForm((f) => ({ ...f, pincode }))}
                onChangeAddress={(address) => setForm((f) => ({ ...f, address }))}
              />
            </div>

            {/* REVIEW YOUR DETAILS (Agent vs Owner Separation) */}
            <div className="p-6 space-y-5">
              <h3 className="text-base font-extrabold uppercase tracking-wide text-[var(--color-text)]">
                Review Your Details
              </h3>

              {!user ? (
                <div className="rounded-2xl border p-5 space-y-3" style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}>
                  <p className="text-sm font-extrabold text-[var(--color-text)]">
                    Sign in to publish your property &amp; manage it in My Properties
                  </p>
                  <p className="text-xs text-[var(--color-text-muted)]">
                    Your draft is automatically saved. Sign in with your verified mobile number and you will return right here.
                  </p>
                  <div className="flex flex-wrap gap-3 pt-1">
                    <Link href="/login?next=/post-property" className="btn-gradient-primary !py-2.5 text-xs">
                      Login with Mobile OTP
                    </Link>
                    <Link href="/register?next=/post-property&role=owner" className="btn-outline-light !py-2.5 text-xs">
                      Create Free Account
                    </Link>
                  </div>
                </div>
              ) : isAgent ? (
                <div className="space-y-4">
                  {/* Agent Public Contact Banner */}
                  <div className="rounded-2xl border-2 border-blue-200 bg-blue-50/70 p-4 space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 text-xs font-extrabold uppercase text-blue-800">
                        <UserCheck className="h-4 w-4" /> Posting as Authorized Agent
                      </span>
                      <span className="rounded-full bg-blue-600 px-2.5 py-0.5 text-[10px] font-bold text-white">
                        Agent – Indian Homes Properties
                      </span>
                    </div>
                    <p className="text-sm font-bold text-slate-900">
                      Posted By: {user.full_name} &nbsp;•&nbsp; Public Call Number:{" "}
                      <span className="font-mono text-blue-700">{user.phone || "Not configured"}</span>
                    </p>
                    <p className="text-xs text-slate-600">
                      Customer calls &amp; WhatsApp messages will go <strong>only to your verified agent mobile number</strong>. The property owner&apos;s private number will never be shown publicly.
                    </p>
                  </div>

                  {/* Internal Property Owner Details (Admin Only) */}
                  <div className="rounded-2xl border p-4 space-y-3" style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}>
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-xs font-extrabold uppercase text-[var(--color-text)]">
                        Property Owner Details (Internal Admin Reference Only)
                      </p>
                      <span className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-700">
                        <Lock className="h-3 w-3" /> Hidden from Public
                      </span>
                    </div>
                    <div className="grid gap-3 sm:grid-cols-3">
                      <div>
                        <label className="text-xs font-semibold text-[var(--color-text-muted)]">Actual Owner Name</label>
                        <input
                          value={form.internal_owner_name}
                          onChange={(e) => setForm({ ...form, internal_owner_name: e.target.value })}
                          placeholder="e.g. Rajesh Kumar"
                          className="input-premium mt-1"
                        />
                      </div>
                      <div>
                        <label className="text-xs font-semibold text-[var(--color-text-muted)]">Actual Owner Mobile (Private)</label>
                        <input
                          value={form.internal_owner_phone}
                          onChange={(e) => setForm({ ...form, internal_owner_phone: e.target.value })}
                          placeholder="+91XXXXXXXXXX"
                          className="input-premium mt-1"
                        />
                      </div>
                      <div>
                        <label className="text-xs font-semibold text-[var(--color-text-muted)]">Actual Owner Email (Optional)</label>
                        <input
                          type="email"
                          value={form.internal_owner_email}
                          onChange={(e) => setForm({ ...form, internal_owner_email: e.target.value })}
                          placeholder="owner@example.com"
                          className="input-premium mt-1"
                        />
                      </div>
                    </div>
                  </div>
                </div>
              ) : (
                /* Direct Owner / Builder Review Details (matching Image 3) */
                <div className="flex flex-col gap-5 sm:flex-row sm:items-start">
                  <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-blue-600 to-indigo-600 text-xl font-extrabold text-white shadow">
                    {(form.contact_name || user.full_name || "U").slice(0, 2).toUpperCase()}
                  </div>
                  <div className="flex-1 space-y-4">
                    <div className="max-w-md">
                      <div className="flex items-center justify-between">
                        <label className="text-xs font-bold text-[var(--color-text-muted)]">Name *</label>
                        <span className="text-[11px] text-slate-400">{form.contact_name.length} / 30</span>
                      </div>
                      <input
                        required
                        maxLength={30}
                        value={form.contact_name}
                        onChange={(e) => setForm({ ...form, contact_name: e.target.value })}
                        className="input-premium mt-1"
                      />
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-2 max-w-md border-t pt-3" style={{ borderColor: "var(--color-border)" }}>
                      <span className="text-xs font-semibold text-[var(--color-text-muted)]">Your phone number</span>
                      <span className="font-mono text-sm font-extrabold text-[var(--color-text)]">
                        {user.phone || form.contact_phone || "Not set"}
                      </span>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* POST NOW SUBMIT FOOTER */}
            <div className="p-6 bg-[var(--color-surface)]/40 flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-2 text-xs text-[var(--color-text-muted)]">
                <CheckCircle2 className="h-4 w-4 text-emerald-600 shrink-0" />
                <span>Saved securely to database &amp; persistent image storage.</span>
              </div>
              <button
                type="submit"
                disabled={submitting || !user}
                data-testid="post-property-submit-btn"
                className="btn-gradient-primary min-w-[180px] justify-center disabled:opacity-50"
              >
                {submitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    {uploadProgress ? `Uploading ${uploadProgress.done}/${uploadProgress.total}...` : "Posting..."}
                  </>
                ) : (
                  "Post now"
                )}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
