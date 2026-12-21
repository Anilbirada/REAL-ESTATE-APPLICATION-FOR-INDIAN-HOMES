"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import {
  CheckCircle2, MapPin, ShieldCheck, Eye, ArrowRight, ArrowLeft, Upload,
  ChevronLeft, ChevronRight, Home, KeyRound, Briefcase,
} from "lucide-react";
import { apiFetch, formatINR } from "@/lib/api";
import { BUILDING_AGE_OPTIONS } from "@/lib/constants";
import {
  BengaluruRegion,
  BengaluruLocality,
  fetchBengaluruRegions,
  fetchBengaluruLocalities,
} from "@/lib/locations";
import { useAuth } from "@/context/AuthContext";

const STEPS = [
  "Purpose",
  "Property Type",
  "Location",
  "Details",
  "Photos",
  "Contact",
  "Preview",
];

const DRAFT_KEY = "ih_post_property_draft_v2";

const PURPOSE_OPTIONS = [
  { id: "sell", label: "Sell", desc: "List a home, villa, or plot for sale", icon: Home },
  { id: "rent", label: "Rent", desc: "Find tenants for your flat or house", icon: KeyRound },
  { id: "commercial", label: "Commercial", desc: "Lease or sell office, shop, or space", icon: Briefcase },
] as const;

const TYPE_OPTIONS = [
  { id: "apartment", label: "Apartment", subtype: "apartment" },
  { id: "independent_house", label: "House", subtype: "independent_house" },
  { id: "villa", label: "Villa", subtype: "villa" },
  { id: "plot", label: "Plot", subtype: "plot" },
  { id: "office", label: "Office", subtype: "office", backendCategory: "commercial" },
  { id: "shop", label: "Shop", subtype: "shop", backendCategory: "commercial" },
];

export default function FreePostPropertyPage() {
  const router = useRouter();
  const { user, register, login } = useAuth();
  const [step, setStep] = useState(0);
  const [purpose, setPurpose] = useState<"sell" | "rent" | "commercial">("sell");
  const [selectedTypeId, setSelectedTypeId] = useState("apartment");

  // Quick Auth (Step 6 when not logged in)
  const [authMode, setAuthMode] = useState<"register" | "login">("register");
  const [authForm, setAuthForm] = useState({ full_name: "", email: "", phone: "", password: "", role: "owner" });

  // Location data
  const [regions, setRegions] = useState<BengaluruRegion[]>([]);
  const [localities, setLocalities] = useState<BengaluruLocality[]>([]);

  // Property Form
  const [form, setForm] = useState({
    listing_type: "buy",
    category: "apartment",
    property_subtype: "apartment",
    posted_by_type: "owner",
    is_zero_brokerage: true,
    is_resale: false,
    title: "",
    description: "",
    price_inr: "9500000",
    bedrooms: "3",
    bathrooms: "2",
    balconies: "1",
    built_up_area_sqft: "1450",
    carpet_area_sqft: "",
    furnishing_status: "semi_furnished",
    floor_number: "2",
    total_floors: "8",
    parking_count: "1",
    property_age_years: "0",
    building_age: "New Building",
    possession_status: "ready_to_move",
    preferred_tenants: "Family / Working Professionals",
    amenities: ["24x7 Security", "Power Backup", "Covered Parking"],
    region_id: "",
    location_id: "",
    locality: "",
    pincode: "",
    address: "",
    latitude: "",
    longitude: "",
    image_urls: [""],
    video_url: "",
    owner_contact_name: "",
    owner_contact_phone: "",
    owner_contact_email: "",
    preferred_contact_method: "phone_whatsapp",
  });

  const [uploadFiles, setUploadFiles] = useState<File[]>([]);
  const [previewUrls, setPreviewUrls] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [publishedProp, setPublishedProp] = useState<any>(null);

  // Restore draft
  useEffect(() => {
    try {
      const saved = localStorage.getItem(DRAFT_KEY);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (parsed.form) setForm((f) => ({ ...f, ...parsed.form }));
        if (parsed.purpose) setPurpose(parsed.purpose);
        if (parsed.selectedTypeId) setSelectedTypeId(parsed.selectedTypeId);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  // Save draft
  useEffect(() => {
    try {
      localStorage.setItem(DRAFT_KEY, JSON.stringify({ form, purpose, selectedTypeId }));
    } catch {
      // ignore storage errors
    }
  }, [form, purpose, selectedTypeId]);

  useEffect(() => {
    fetchBengaluruRegions(false).then(setRegions).catch(() => {});
  }, []);

  useEffect(() => {
    if (user) {
      setForm((f) => ({
        ...f,
        posted_by_type: user.role === "agent" ? "agent" : "owner",
        is_zero_brokerage: user.role !== "agent",
        owner_contact_name: f.owner_contact_name || user.full_name,
        owner_contact_phone: f.owner_contact_phone || user.phone || "",
        owner_contact_email: f.owner_contact_email || user.email || "",
      }));
    }
  }, [user]);

  useEffect(() => {
    if (!form.region_id) {
      setLocalities([]);
      return;
    }
    fetchBengaluruLocalities({ region_id: form.region_id }).then(setLocalities).catch(() => {});
  }, [form.region_id]);

  const handlePurposeSelect = (p: "sell" | "rent" | "commercial") => {
    setPurpose(p);
    if (p === "commercial") {
      setSelectedTypeId("office");
      setForm((f) => ({
        ...f,
        listing_type: "rent",
        category: "commercial",
        property_subtype: "office",
      }));
    } else {
      const nextListing = p === "rent" ? "rent" : "buy";
      setForm((f) => ({
        ...f,
        listing_type: nextListing,
        category: f.category === "commercial" ? "apartment" : f.category,
        property_subtype: f.category === "commercial" ? "apartment" : f.property_subtype,
      }));
      if (selectedTypeId === "office" || selectedTypeId === "shop") {
        setSelectedTypeId("apartment");
      }
    }
  };

  const handleTypeSelect = (t: (typeof TYPE_OPTIONS)[number]) => {
    setSelectedTypeId(t.id);
    const cat = t.backendCategory || t.id;
    setForm((f) => ({
      ...f,
      category: cat,
      property_subtype: t.subtype,
    }));
  };

  const handleLocalitySelect = (locId: string) => {
    const found = localities.find((l) => String(l.id) === locId);
    setForm((f) => ({
      ...f,
      location_id: locId,
      locality: found?.locality || "",
      pincode: found?.pincode || "",
      latitude: found?.latitude != null ? String(found.latitude) : "",
      longitude: found?.longitude != null ? String(found.longitude) : "",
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

  const validateAndNext = (currentStep: number) => {
    setError("");
    if (currentStep === 2) {
      if (!form.region_id || !form.location_id) {
        setError("Please select both a Bangalore zone and a locality.");
        return;
      }
      if (!form.address.trim()) {
        setError("Please enter the property address or landmark.");
        return;
      }
    }
    if (currentStep === 3) {
      if (!form.price_inr || Number(form.price_inr) <= 0) {
        setError("Please enter a valid price.");
        return;
      }
      if (!form.built_up_area_sqft || Number(form.built_up_area_sqft) <= 0) {
        setError("Please enter a valid built-up area in sq.ft.");
        return;
      }
      if (!form.description.trim() || form.description.trim().length < 20) {
        setError("Please provide a short description (at least 20 characters).");
        return;
      }
    }
    if (currentStep === 5) {
      if (!user) {
        setError("Please sign in or create an account first so your property appears in My Properties.");
        return;
      }
      if (!form.owner_contact_name.trim() || !form.owner_contact_phone.trim()) {
        setError("Please fill in your name and mobile number so buyers/tenants can reach you.");
        return;
      }
    }
    setStep((s) => Math.min(STEPS.length - 1, s + 1));
  };

  const handleQuickAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      if (authMode === "register") {
        await register({ ...authForm, terms_accepted: true });
        router.push("/register?next=/post-property");
      } else {
        await login(authForm.email, authForm.password);
        router.push("/login?next=/post-property");
      }
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    }
  };

  const handlePublishFree = async () => {
    if (submitting) return;
    setError("");
    setSubmitting(true);
    try {
      const customUrls = form.image_urls.map((u) => u.trim()).filter(Boolean);
      const initialImageUrls = uploadFiles.length > 0 ? [] : customUrls;

      const created = await apiFetch("/properties/free-post", {
        method: "POST",
        auth: Boolean(user),
        body: JSON.stringify({
          title: form.title,
          description: form.description,
          listing_type: form.listing_type,
          category: form.category,
          property_subtype: form.property_subtype,
          posted_by_type: form.posted_by_type,
          is_zero_brokerage: form.is_zero_brokerage,
          is_resale: form.is_resale,
          state_name: "Karnataka",
          city_name: "Bengaluru",
          region_id: form.region_id ? Number(form.region_id) : null,
          location_id: form.location_id ? Number(form.location_id) : null,
          locality: form.locality,
          pincode: form.pincode,
          address: form.address,
          latitude: form.latitude ? Number(form.latitude) : null,
          longitude: form.longitude ? Number(form.longitude) : null,
          price_inr: Number(form.price_inr) || 0,
          bedrooms: Number(form.bedrooms) || 0,
          bathrooms: Number(form.bathrooms) || 0,
          balconies: Number(form.balconies) || 0,
          built_up_area_sqft: Number(form.built_up_area_sqft) || 0,
          carpet_area_sqft: Number(form.carpet_area_sqft) || null,
          furnishing_status: form.furnishing_status,
          floor_number: Number(form.floor_number) || 0,
          total_floors: Number(form.total_floors) || 1,
          parking_count: Number(form.parking_count) || 0,
          property_age_years: Number(form.property_age_years) || 0,
          building_age: form.building_age,
          possession_status: form.possession_status,
          preferred_tenants: form.preferred_tenants,
          amenity_names: form.amenities,
          image_urls: initialImageUrls,
          video_url: form.video_url || null,
          owner_contact_name: form.owner_contact_name,
          owner_contact_phone: form.owner_contact_phone,
          owner_contact_email: form.owner_contact_email,
          preferred_contact_method: form.preferred_contact_method,
          status: "published",
        }),
      });

      for (const file of uploadFiles) {
        const fd = new FormData();
        fd.append("file", file);
        await apiFetch(`/properties/${created.id}/images`, {
          method: "POST",
          auth: Boolean(user),
          body: fd,
        });
      }

      const refreshed = await apiFetch(`/properties/${created.slug}`, { auth: Boolean(user) }).catch(() => created);

      try {
        localStorage.removeItem(DRAFT_KEY);
      } catch {
        // ignore
      }
      setPublishedProp(refreshed);
    } catch (err: any) {
      setError(err.message || "Failed to submit property");
    } finally {
      setSubmitting(false);
    }
  };

  if (publishedProp) {
    return (
      <div className="min-h-screen bg-[var(--color-surface)] py-14">
        <div className="mx-auto max-w-2xl px-4">
          <div className="card-premium p-8 text-center">
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-emerald-100 text-emerald-600">
              <CheckCircle2 className="h-9 w-9" />
            </div>
            <span className="mt-4 inline-block rounded-full bg-emerald-600 px-3 py-1 text-xs font-extrabold uppercase text-white">
              Status: {publishedProp.status || "Submitted"} • 0% Brokerage
            </span>
            <h1 className="mt-3 text-2xl font-extrabold sm:text-3xl">Your Property Has Been Submitted!</h1>
            <p className="mt-2 text-sm text-[var(--color-text-muted)]">
              Property ID <strong className="font-mono">{publishedProp.property_code}</strong> in{" "}
              <strong>{publishedProp.locality}, Bengaluru</strong>.
            </p>
            <div className="mt-6 flex flex-wrap justify-center gap-3">
              <Link href={`/property/${publishedProp.slug}`} className="btn-gradient-primary">
                <Eye className="h-4 w-4" /> View Property
              </Link>
              <Link href="/dashboard?tab=properties" className="btn-outline-light">
                Manage in My Properties
              </Link>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-10">
      <div className="mx-auto max-w-4xl px-4 sm:px-6">
        <div className="text-center">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 px-3.5 py-1 text-xs font-extrabold text-white">
            Post Your Property for Free – 0% Brokerage
          </span>
          <h1 className="mt-3 text-2xl font-extrabold sm:text-4xl">
            Post Your Property for Free – 0% Brokerage
          </h1>
          <p className="mt-1.5 text-sm text-[var(--color-text-muted)]">
            Simple 7-step guided form. Connect directly with buyers and tenants in Bangalore.
          </p>
        </div>

        {/* 7-Step Progress Bar */}
        <div className="mt-6">
          <div className="mb-2 flex items-center justify-between text-xs font-bold text-[var(--color-text-muted)]">
            <span>Step {step + 1} of {STEPS.length}: {STEPS[step]}</span>
            <span>{Math.round(((step + 1) / STEPS.length) * 100)}% Complete</span>
          </div>
          <div className="grid grid-cols-7 gap-1.5">
            {STEPS.map((label, idx) => (
              <button
                key={label}
                type="button"
                onClick={() => setStep(idx)}
                className={`rounded-lg px-1.5 py-2 text-center text-[10px] font-bold transition sm:text-xs ${
                  step === idx
                    ? "btn-gradient-primary !px-1.5 !py-2"
                    : idx < step
                    ? "bg-emerald-100 text-emerald-800 border border-emerald-300"
                    : "border bg-[var(--color-card)] text-[var(--color-text-muted)]"
                }`}
                style={idx >= step && step !== idx ? { borderColor: "var(--color-border)" } : undefined}
              >
                <span className="hidden sm:inline">{idx + 1}. {label}</span>
                <span className="sm:hidden">{idx + 1}</span>
              </button>
            ))}
          </div>
        </div>

        {error && (
          <div className="mt-4 rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-xs font-bold text-rose-700">
            {error}
          </div>
        )}

        <div className="card-premium mt-6 p-5 sm:p-8">
          {/* STEP 1: Property Purpose */}
          {step === 0 && (
            <div className="space-y-5">
              <h2 className="text-lg font-extrabold">Step 1 – Property Purpose</h2>
              <div className="grid gap-3 sm:grid-cols-3">
                {PURPOSE_OPTIONS.map((opt) => {
                  const Icon = opt.icon;
                  const active = purpose === opt.id;
                  return (
                    <button
                      key={opt.id}
                      type="button"
                      onClick={() => handlePurposeSelect(opt.id)}
                      className={`flex flex-col items-start rounded-2xl border p-4 text-left transition ${
                        active ? "ring-2 ring-[var(--color-primary)]" : "hover:opacity-85"
                      }`}
                      style={{
                        borderColor: active ? "var(--color-primary)" : "var(--color-border)",
                        backgroundColor: active ? "var(--color-surface)" : "var(--color-card)",
                      }}
                    >
                      <Icon className="h-6 w-6" style={{ color: "var(--color-primary)" }} />
                      <p className="mt-3 text-base font-extrabold">{opt.label}</p>
                      <p className="mt-1 text-xs text-[var(--color-text-muted)]">{opt.desc}</p>
                    </button>
                  );
                })}
              </div>
              {purpose === "commercial" && (
                <div className="flex gap-3 text-xs font-bold">
                  <label className="flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="radio"
                      checked={form.listing_type === "buy"}
                      onChange={() => setForm({ ...form, listing_type: "buy" })}
                    />
                    For Sale
                  </label>
                  <label className="flex items-center gap-1.5 cursor-pointer">
                    <input
                      type="radio"
                      checked={form.listing_type === "rent"}
                      onChange={() => setForm({ ...form, listing_type: "rent" })}
                    />
                    For Rent / Lease
                  </label>
                </div>
              )}
              <div className="flex justify-end pt-2">
                <button type="button" onClick={() => validateAndNext(0)} className="btn-gradient-primary">
                  Next: Property Type <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}

          {/* STEP 2: Property Type */}
          {step === 1 && (
            <div className="space-y-5">
              <h2 className="text-lg font-extrabold">Step 2 – Property Type</h2>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                {TYPE_OPTIONS.map((t) => {
                  const active = selectedTypeId === t.id;
                  return (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => handleTypeSelect(t)}
                      className={`rounded-2xl border p-4 text-left text-sm font-extrabold transition ${
                        active ? "ring-2 ring-[var(--color-primary)]" : "hover:opacity-85"
                      }`}
                      style={{
                        borderColor: active ? "var(--color-primary)" : "var(--color-border)",
                        backgroundColor: active ? "var(--color-surface)" : "var(--color-card)",
                      }}
                    >
                      {t.label}
                    </button>
                  );
                })}
              </div>
              <div className="flex justify-between pt-2">
                <button type="button" onClick={() => setStep(0)} className="btn-outline-light">
                  <ArrowLeft className="h-4 w-4" /> Back
                </button>
                <button type="button" onClick={() => validateAndNext(1)} className="btn-gradient-primary">
                  Next: Location <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}

          {/* STEP 3: Property Location */}
          {step === 2 && (
            <div className="space-y-4">
              <h2 className="flex items-center gap-2 text-lg font-extrabold">
                <MapPin className="h-5 w-5" style={{ color: "var(--color-primary)" }} /> Step 3 – Property Location
              </h2>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="text-xs font-semibold text-[var(--color-text-muted)]">City</label>
                  <input value="Bengaluru (Bangalore)" disabled className="input-premium mt-1 opacity-75" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[var(--color-text-muted)]">Bangalore Zone *</label>
                  <select
                    required
                    value={form.region_id}
                    onChange={(e) => setForm({ ...form, region_id: e.target.value, location_id: "", locality: "" })}
                    className="input-premium mt-1"
                  >
                    <option value="">Select Zone...</option>
                    {regions.map((r) => (
                      <option key={r.id} value={r.id}>{r.name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-[var(--color-text-muted)]">Area / Locality *</label>
                  <select
                    required
                    disabled={!form.region_id}
                    value={form.location_id}
                    onChange={(e) => handleLocalitySelect(e.target.value)}
                    className="input-premium mt-1 disabled:opacity-60"
                  >
                    <option value="">{form.region_id ? "Select Locality..." : "Select Zone First"}</option>
                    {localities.map((l) => (
                      <option key={l.id} value={l.id}>{l.locality} ({l.pincode})</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-[var(--color-text-muted)]">PIN Code</label>
                  <input
                    value={form.pincode}
                    onChange={(e) => setForm({ ...form, pincode: e.target.value })}
                    className="input-premium mt-1"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="text-xs font-semibold text-[var(--color-text-muted)]">Complete Address / Landmark *</label>
                  <input
                    required
                    value={form.address}
                    onChange={(e) => setForm({ ...form, address: e.target.value })}
                    placeholder="House / Flat No., Street, Landmark"
                    className="input-premium mt-1"
                  />
                </div>
              </div>
              <div className="flex justify-between pt-2">
                <button type="button" onClick={() => setStep(1)} className="btn-outline-light">
                  <ArrowLeft className="h-4 w-4" /> Back
                </button>
                <button type="button" onClick={() => validateAndNext(2)} className="btn-gradient-primary">
                  Next: Property Details <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}

          {/* STEP 4: Property Details */}
          {step === 3 && (
            <div className="space-y-4">
              <h2 className="text-lg font-extrabold">Step 4 – Property Details</h2>
              <div>
                <label className="text-xs font-semibold text-[var(--color-text-muted)]">Property Title (optional — auto-generated if left blank)</label>
                <input
                  placeholder="e.g. Spacious 3 BHK Owner Flat in Whitefield"
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                  className="input-premium mt-1"
                />
              </div>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <div>
                  <label className="text-xs font-semibold text-[var(--color-text-muted)]">Bedrooms</label>
                  <input type="number" min={0} value={form.bedrooms} onChange={(e) => setForm({ ...form, bedrooms: e.target.value })} className="input-premium mt-1" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[var(--color-text-muted)]">Bathrooms</label>
                  <input type="number" min={0} value={form.bathrooms} onChange={(e) => setForm({ ...form, bathrooms: e.target.value })} className="input-premium mt-1" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[var(--color-text-muted)]">Built-up Area (sq.ft) *</label>
                  <input required type="number" min={1} value={form.built_up_area_sqft} onChange={(e) => setForm({ ...form, built_up_area_sqft: e.target.value })} className="input-premium mt-1" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[var(--color-text-muted)]">Building Age</label>
                  <select
                    value={form.building_age}
                    onChange={(e) => setForm({ ...form, building_age: e.target.value })}
                    className="input-premium mt-1"
                  >
                    {BUILDING_AGE_OPTIONS.map((age) => (
                      <option key={age} value={age}>
                        {age}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-[var(--color-text-muted)]">Furnishing</label>
                  <select value={form.furnishing_status} onChange={(e) => setForm({ ...form, furnishing_status: e.target.value })} className="input-premium mt-1">
                    <option value="semi_furnished">Semi Furnished</option>
                    <option value="fully_furnished">Fully Furnished</option>
                    <option value="unfurnished">Unfurnished</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-[var(--color-text-muted)]">
                    {form.listing_type === "rent" ? "Monthly Rent (₹) *" : "Expected Price (₹) *"}
                  </label>
                  <input required type="number" min={1} value={form.price_inr} onChange={(e) => setForm({ ...form, price_inr: e.target.value })} className="input-premium mt-1" />
                </div>
              </div>
              <div>
                <label className="flex items-center gap-2 rounded-xl border p-3 text-xs font-bold cursor-pointer" style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}>
                  <input
                    type="checkbox"
                    checked={form.is_resale}
                    onChange={(e) => setForm({ ...form, is_resale: e.target.checked })}
                  />
                  Mark as Resale Property
                </label>
              </div>
              <div>
                <label className="text-xs font-semibold text-[var(--color-text-muted)]">Description (minimum 20 characters) *</label>
                <textarea
                  required
                  rows={3}
                  placeholder="Describe your property, nearby metro/schools, natural light, etc..."
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  className="input-premium mt-1"
                />
              </div>
              <div className="flex justify-between pt-2">
                <button type="button" onClick={() => setStep(2)} className="btn-outline-light">
                  <ArrowLeft className="h-4 w-4" /> Back
                </button>
                <button type="button" onClick={() => validateAndNext(3)} className="btn-gradient-primary">
                  Next: Upload Photos <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}

          {/* STEP 5: Upload Photos */}
          {step === 4 && (
            <div className="space-y-4">
              <h2 className="flex items-center gap-2 text-lg font-extrabold">
                <Upload className="h-5 w-5" style={{ color: "var(--color-primary)" }} /> Step 5 – Upload Photos
              </h2>
              <p className="text-xs text-[var(--color-text-muted)]">
                Upload multiple property photos. The first photo becomes the cover image. Use arrows to reorder.
              </p>
              <input
                type="file"
                multiple
                accept="image/*"
                onChange={(e) => {
                  const files = Array.from(e.target.files || []);
                  if (files.length === 0) return;
                  setUploadFiles((prev) => [...prev, ...files]);
                  setPreviewUrls((prev) => [...prev, ...files.map((f) => URL.createObjectURL(f))]);
                }}
                className="input-premium"
              />
              {previewUrls.length > 0 && (
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  {previewUrls.map((src, idx) => (
                    <div key={idx} className="relative overflow-hidden rounded-xl border p-1.5" style={{ borderColor: "var(--color-border)" }}>
                      <img src={src} alt={`Property photo ${idx + 1}`} className="h-24 w-full rounded-lg object-cover" />
                      {idx === 0 && (
                        <span className="absolute left-2.5 top-2.5 rounded bg-blue-600 px-1.5 py-0.5 text-[9px] font-bold text-white">
                          Cover
                        </span>
                      )}
                      <div className="mt-1.5 flex items-center justify-between gap-1">
                        <div className="flex gap-1">
                          <button
                            type="button"
                            disabled={idx === 0}
                            onClick={() => movePhoto(idx, -1)}
                            aria-label="Move photo left"
                            className="rounded border px-1.5 py-0.5 text-xs disabled:opacity-30"
                          >
                            <ChevronLeft className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            disabled={idx === previewUrls.length - 1}
                            onClick={() => movePhoto(idx, 1)}
                            aria-label="Move photo right"
                            className="rounded border px-1.5 py-0.5 text-xs disabled:opacity-30"
                          >
                            <ChevronRight className="h-3.5 w-3.5" />
                          </button>
                        </div>
                        <button
                          type="button"
                          onClick={() => {
                            setUploadFiles((p) => p.filter((_, i) => i !== idx));
                            setPreviewUrls((p) => p.filter((_, i) => i !== idx));
                          }}
                          className="rounded bg-rose-600 px-2 py-0.5 text-[10px] font-bold text-white"
                        >
                          Remove
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
              <div className="flex justify-between pt-2">
                <button type="button" onClick={() => setStep(3)} className="btn-outline-light">
                  <ArrowLeft className="h-4 w-4" /> Back
                </button>
                <button type="button" onClick={() => validateAndNext(4)} className="btn-gradient-primary">
                  Next: Contact Info <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}

          {/* STEP 6: Contact Information */}
          {step === 5 && (
            <div className="space-y-4">
              <h2 className="text-lg font-extrabold">Step 6 – Contact Information</h2>
              {!user && (
                <div className="rounded-2xl border p-4 space-y-3" style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}>
                  <p className="text-xs font-bold">Sign in or create a free account to manage your listing later:</p>
                  <div className="flex gap-2">
                    <button type="button" onClick={() => setAuthMode("register")} className={`rounded-lg px-3 py-1.5 text-xs font-bold ${authMode === "register" ? "bg-blue-600 text-white" : "border"}`}>
                      New Account
                    </button>
                    <button type="button" onClick={() => setAuthMode("login")} className={`rounded-lg px-3 py-1.5 text-xs font-bold ${authMode === "login" ? "bg-blue-600 text-white" : "border"}`}>
                      Login
                    </button>
                  </div>
                  <form onSubmit={handleQuickAuth} className="grid gap-2.5 sm:grid-cols-2">
                    {authMode === "register" && (
                      <input required placeholder="Full Name" value={authForm.full_name} onChange={(e) => setAuthForm({ ...authForm, full_name: e.target.value })} className="input-premium" />
                    )}
                    <input required placeholder="Mobile (+91...)" value={authForm.phone} onChange={(e) => setAuthForm({ ...authForm, phone: e.target.value })} className="input-premium" />
                    <input required type="password" minLength={8} placeholder="Password" value={authForm.password} onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })} className="input-premium" />
                    <div className="sm:col-span-2">
                      <button type="submit" className="btn-gradient-primary !py-2 text-xs">
                        {authMode === "register" ? "Create Account & Verify Mobile OTP" : "Login with Mobile OTP"}
                      </button>
                    </div>
                  </form>
                </div>
              )}

              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <label className="text-xs font-semibold text-[var(--color-text-muted)]">Contact Name *</label>
                  <input required value={form.owner_contact_name} onChange={(e) => setForm({ ...form, owner_contact_name: e.target.value })} className="input-premium mt-1" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[var(--color-text-muted)]">Mobile Number *</label>
                  <input required value={form.owner_contact_phone} onChange={(e) => setForm({ ...form, owner_contact_phone: e.target.value })} className="input-premium mt-1" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[var(--color-text-muted)]">Email Address (optional)</label>
                  <input type="email" value={form.owner_contact_email} onChange={(e) => setForm({ ...form, owner_contact_email: e.target.value })} className="input-premium mt-1" />
                </div>
              </div>

              <div className="flex justify-between pt-2">
                <button type="button" onClick={() => setStep(4)} className="btn-outline-light">
                  <ArrowLeft className="h-4 w-4" /> Back
                </button>
                <button type="button" onClick={() => validateAndNext(5)} className="btn-gradient-primary">
                  Preview Listing <Eye className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}

          {/* STEP 7: Preview & Submit */}
          {step === 6 && (
            <div className="space-y-5">
              <h2 className="text-lg font-extrabold">Step 7 – Preview and Submit</h2>
              <div className="rounded-2xl border p-5 space-y-2 text-sm" style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-blue-600 px-2.5 py-0.5 text-xs font-bold uppercase text-white">{form.listing_type}</span>
                  <span className="rounded-full border px-2.5 py-0.5 text-xs font-bold capitalize">{form.category.replace("_", " ")}</span>
                  {form.is_zero_brokerage && <span className="rounded-full bg-emerald-600 px-2.5 py-0.5 text-xs font-bold text-white">0% Brokerage</span>}
                </div>
                <p className="text-xl font-extrabold">{form.title || `${form.bedrooms} BHK ${form.category.replace("_", " ")} in ${form.locality}`}</p>
                <p className="font-extrabold" style={{ color: "var(--color-primary)" }}>{formatINR(Number(form.price_inr) || 0)}</p>
                <p className="text-xs text-[var(--color-text-muted)]">
                  {form.locality}, Bengaluru ({form.pincode}) • {form.bedrooms} BHK • {form.bathrooms} Bath • {form.built_up_area_sqft} sq.ft • {form.furnishing_status.replace("_", " ")}
                </p>
                <p className="text-xs text-[var(--color-text-muted)]">{form.description}</p>
                <p className="text-xs font-semibold">Photos attached: {uploadFiles.length}</p>
              </div>

              <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs font-semibold text-emerald-800">
                <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-600" />
                <span>
                  <strong>Post Your Property for Free – 0% Brokerage</strong>. By submitting, you agree to our{" "}
                  <Link href="/terms-and-conditions" target="_blank" className="underline font-bold">Terms and Conditions</Link>.
                </span>
              </div>

              <div className="flex justify-between pt-2">
                <button type="button" onClick={() => setStep(5)} className="btn-outline-light">
                  <ArrowLeft className="h-4 w-4" /> Edit
                </button>
                <button type="button" disabled={submitting} onClick={handlePublishFree} className="btn-gradient-emerald px-8 py-3 text-sm font-extrabold disabled:opacity-50">
                  {submitting ? "Submitting..." : "Submit Property Free →"}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
