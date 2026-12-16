"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  CheckCircle2, MapPin, ShieldCheck, Smartphone, Eye, ArrowRight, ArrowLeft, Upload, Sparkles,
} from "lucide-react";
import { apiFetch, formatINR } from "@/lib/api";
import {
  BengaluruRegion,
  BengaluruLocality,
  fetchBengaluruRegions,
  fetchBengaluruLocalities,
} from "@/lib/locations";
import { useAuth } from "@/context/AuthContext";

const STEPS = ["Account & OTP", "Category & Details", "Bengaluru Location", "Media & Contact", "Preview & Publish"];

export default function FreePostPropertyPage() {
  const { user, register, login } = useAuth();
  const [step, setStep] = useState(1);

  // Step 0: Auth + Mobile OTP
  const [authMode, setAuthMode] = useState<"register" | "login">("register");
  const [authForm, setAuthForm] = useState({ full_name: "", email: "", phone: "", password: "", role: "owner" });
  const [otpPhone, setOtpPhone] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [devOtpHint, setDevOtpHint] = useState("");
  const [otpVerified, setOtpVerified] = useState(false);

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
    title: "",
    description: "",
    price_inr: "12500000",
    bedrooms: "3",
    bathrooms: "3",
    balconies: "2",
    built_up_area_sqft: "1650",
    carpet_area_sqft: "1320",
    furnishing_status: "semi_furnished",
    floor_number: "4",
    total_floors: "12",
    parking_count: "1",
    property_age_years: "1",
    possession_status: "ready_to_move",
    preferred_tenants: "Family / Working Professionals",
    amenities: ["24x7 Security", "Power Backup", "Covered Parking", "High-Speed Lift"],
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

  useEffect(() => {
    fetchBengaluruRegions(false).then(setRegions).catch(() => {});
  }, []);

  useEffect(() => {
    if (user) {
      setOtpPhone(user.phone || "");
      setForm((f) => ({
        ...f,
        posted_by_type: user.role === "agent" ? "agent" : "owner",
        is_zero_brokerage: user.role !== "agent",
        owner_contact_name: f.owner_contact_name || user.full_name,
        owner_contact_phone: f.owner_contact_phone || user.phone || "",
        owner_contact_email: f.owner_contact_email || user.email,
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

  const handleQuickAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      if (authMode === "register") {
        await register(authForm);
        setOtpPhone(authForm.phone);
      } else {
        await login(authForm.email, authForm.password);
      }
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    }
  };

  const handleSendOtp = async () => {
    setError("");
    try {
      const res = await apiFetch(`/auth/otp/send?phone=${encodeURIComponent(otpPhone)}`, { method: "POST" });
      if (res.dev_otp_preview) setDevOtpHint(res.dev_otp_preview);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleVerifyOtp = async () => {
    setError("");
    try {
      await apiFetch(`/auth/otp/verify?phone=${encodeURIComponent(otpPhone)}&otp_code=${encodeURIComponent(otpCode)}`, {
        method: "POST",
      });
      setOtpVerified(true);
      setStep(1);
    } catch (err: any) {
      setError(err.message);
    }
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

  const handlePublishFree = async () => {
    setError("");
    setSubmitting(true);
    try {
      const customUrls = form.image_urls.map((u) => u.trim()).filter(Boolean);
      // Only use uploaded files as primary if user selected files; don't inject a default placeholder ahead of them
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
          possession_status: form.possession_status,
          preferred_tenants: form.preferred_tenants,
          amenity_names: form.amenities,
          image_urls: initialImageUrls,
          video_url: form.video_url || null,
          owner_contact_name: form.owner_contact_name,
          owner_contact_phone: form.owner_contact_phone || otpPhone,
          owner_contact_email: form.owner_contact_email,
          preferred_contact_method: form.preferred_contact_method,
          status: "published",
        }),
      });

      // Upload all user-selected local image files so they become the live property images
      for (const file of uploadFiles) {
        const fd = new FormData();
        fd.append("file", file);
        await apiFetch(`/properties/${created.id}/images`, {
          method: "POST",
          auth: Boolean(user),
          body: fd,
        });
      }

      setPublishedProp(created);
    } catch (err: any) {
      setError(err.message || "Failed to publish property");
    } finally {
      setSubmitting(false);
    }
  };

  if (publishedProp) {
    return (
      <div className="min-h-screen bg-gradient-to-br from-emerald-50 via-white to-blue-50 py-16">
        <div className="mx-auto max-w-2xl px-4">
          <div className="card-premium p-8 text-center">
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-emerald-100 text-emerald-600">
              <CheckCircle2 className="h-9 w-9" />
            </div>
            <span className="mt-4 inline-block rounded-full bg-emerald-50 px-3 py-1 text-xs font-extrabold uppercase text-emerald-700">
              Published FREE • Live Immediately
            </span>
            <h1 className="mt-3 text-3xl font-extrabold text-slate-900">Your Bengaluru Property Is Live!</h1>
            <p className="mt-2 text-sm text-slate-600">
              Property ID <strong className="font-mono text-blue-700">{publishedProp.property_code}</strong> is now live in public search and{" "}
              <strong>{publishedProp.locality}, {publishedProp.region_name}</strong>.
            </p>
            <div className="mt-6 flex flex-wrap justify-center gap-3">
              <Link href={`/property/${publishedProp.slug}`} className="btn-gradient-primary">
                <Eye className="h-4 w-4" /> View Live Listing
              </Link>
              <Link href="/dashboard?tab=properties" className="btn-outline-light">
                Manage in My Dashboard
              </Link>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50/70 py-10">
      <div className="mx-auto max-w-4xl px-4 sm:px-6">
        <div className="text-center">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-3.5 py-1 text-xs font-extrabold text-emerald-800">
            <Sparkles className="h-3.5 w-3.5" /> 100% FREE LISTING • ZERO HIDDEN FEES • INSTANT LIVE PUBLISHING
          </span>
          <h1 className="mt-3 text-3xl font-extrabold text-slate-900 sm:text-4xl">Post Your Bengaluru Property FREE</h1>
          <p className="mt-1.5 text-sm text-slate-600">
            Anyone — owners, landlords, buyers, tenants, agents, or builders — can publish Bengaluru properties at ₹0 listing fee.
          </p>
        </div>

        {/* Stepper */}
        <div className="mt-8 grid grid-cols-5 gap-2">
          {STEPS.map((label, idx) => (
            <button
              key={label}
              type="button"
              onClick={() => setStep(idx)}
              className={`rounded-xl px-2 py-2.5 text-center text-[11px] font-bold transition ${
                step === idx
                  ? "bg-gradient-to-r from-blue-600 to-purple-600 text-white shadow"
                  : idx < step
                  ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                  : "bg-white text-slate-500 border border-slate-200"
              }`}
            >
              {idx + 1}. {label}
            </button>
          ))}
        </div>

        {error && <div className="mt-4 rounded-xl bg-rose-50 px-4 py-3 text-xs font-bold text-rose-600">{error}</div>}

        <div className="card-premium mt-6 p-6 sm:p-8">
          {/* STEP 0: Account + Mobile OTP */}
          {step === 0 && (
            <div className="space-y-6">
              {!user ? (
                <form onSubmit={handleQuickAuth} className="space-y-4">
                  <div className="flex gap-2">
                    <button type="button" onClick={() => setAuthMode("register")} className={`rounded-xl px-4 py-2 text-xs font-bold ${authMode === "register" ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-700"}`}>
                      New User Registration
                    </button>
                    <button type="button" onClick={() => setAuthMode("login")} className={`rounded-xl px-4 py-2 text-xs font-bold ${authMode === "login" ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-700"}`}>
                      Existing User Sign In
                    </button>
                  </div>
                  {authMode === "register" && (
                    <div className="grid gap-3 sm:grid-cols-2">
                      <input required placeholder="Full Name" value={authForm.full_name} onChange={(e) => setAuthForm({ ...authForm, full_name: e.target.value })} className="input-premium" />
                      <input required placeholder="Mobile Number (+91...)" value={authForm.phone} onChange={(e) => setAuthForm({ ...authForm, phone: e.target.value })} className="input-premium" />
                    </div>
                  )}
                  <div className="grid gap-3 sm:grid-cols-2">
                    <input required type="email" placeholder="Email Address" value={authForm.email} onChange={(e) => setAuthForm({ ...authForm, email: e.target.value })} className="input-premium" />
                    <input required type="password" minLength={8} placeholder="Password" value={authForm.password} onChange={(e) => setAuthForm({ ...authForm, password: e.target.value })} className="input-premium" />
                  </div>
                  <button type="submit" className="btn-gradient-primary">
                    {authMode === "register" ? "Create Free Account & Continue" : "Sign In & Continue"}
                  </button>
                </form>
              ) : (
                <div className="space-y-4">
                  <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 text-xs font-semibold text-emerald-800">
                    Signed in as <strong>{user.full_name}</strong> ({user.email} • {user.role_display})
                  </div>

                  <div className="space-y-3">
                    <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
                      <Smartphone className="h-4 w-4 text-blue-600" /> Mobile Number OTP Verification
                    </h2>
                    <div className="flex flex-wrap gap-2">
                      <input
                        placeholder="Mobile Number (+9198...)"
                        value={otpPhone}
                        onChange={(e) => setOtpPhone(e.target.value)}
                        className="input-premium !w-64"
                      />
                      <button type="button" onClick={handleSendOtp} className="btn-outline-light">
                        Send OTP
                      </button>
                    </div>
                    {devOtpHint && (
                      <p className="text-xs font-semibold text-blue-700">
                        Dev/Test OTP Preview: <code className="rounded bg-blue-50 px-2 py-0.5 font-mono font-bold">{devOtpHint}</code>
                      </p>
                    )}
                    <div className="flex flex-wrap gap-2">
                      <input
                        placeholder="Enter 6-digit OTP"
                        value={otpCode}
                        onChange={(e) => setOtpCode(e.target.value)}
                        className="input-premium !w-48"
                      />
                      <button type="button" onClick={handleVerifyOtp} className="btn-gradient-emerald">
                        Verify OTP &amp; Next
                      </button>
                      {otpVerified && <span className="self-center text-xs font-bold text-emerald-600">✓ Verified</span>}
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* STEP 1: Category & Details */}
          {step === 1 && (
            <div className="space-y-4">
              <h2 className="text-lg font-bold text-slate-900">Property Category &amp; Specifications</h2>
              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <label className="text-xs font-semibold text-slate-600">Listing Category</label>
                  <select value={form.listing_type} onChange={(e) => setForm({ ...form, listing_type: e.target.value })} className="input-premium mt-1">
                    <option value="buy">Sell Property</option>
                    <option value="rent">Rent Property</option>
                    <option value="pg">PG / Co-Living</option>
                    <option value="flatmate">Flatmate</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Property Type</label>
                  <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value, property_subtype: e.target.value })} className="input-premium mt-1">
                    <option value="apartment">Apartment / Flat</option>
                    <option value="villa">Villa</option>
                    <option value="independent_house">Independent House</option>
                    <option value="plot">Residential Plot</option>
                    <option value="commercial">Commercial Office / Shop / Warehouse</option>
                    <option value="pg_coliving">PG / Co-Living</option>
                    <option value="flatmate">Shared Flatmate Room</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">
                    {form.listing_type === "buy" ? "Expected Sale Price (₹ INR)" : "Expected Monthly Rent (₹ INR)"}
                  </label>
                  <input required type="number" value={form.price_inr} onChange={(e) => setForm({ ...form, price_inr: e.target.value })} className="input-premium mt-1" />
                </div>
              </div>

              <input required placeholder="Property Title (e.g. Spacious 3 BHK Owner Flat near Whitefield Metro)" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="input-premium" />
              <textarea required rows={3} placeholder="Describe your property (minimum 20 characters)..." value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="input-premium" />

              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div>
                  <label className="text-xs font-semibold text-slate-600">Bedrooms</label>
                  <input type="number" value={form.bedrooms} onChange={(e) => setForm({ ...form, bedrooms: e.target.value })} className="input-premium mt-1" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Bathrooms</label>
                  <input type="number" value={form.bathrooms} onChange={(e) => setForm({ ...form, bathrooms: e.target.value })} className="input-premium mt-1" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Built-up (sq.ft)</label>
                  <input type="number" value={form.built_up_area_sqft} onChange={(e) => setForm({ ...form, built_up_area_sqft: e.target.value })} className="input-premium mt-1" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Furnishing</label>
                  <select value={form.furnishing_status} onChange={(e) => setForm({ ...form, furnishing_status: e.target.value })} className="input-premium mt-1">
                    <option value="semi_furnished">Semi Furnished</option>
                    <option value="fully_furnished">Fully Furnished</option>
                    <option value="unfurnished">Unfurnished</option>
                  </select>
                </div>
              </div>

              {user?.role !== "agent" && (
                <label className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs font-bold text-emerald-800 cursor-pointer">
                  <input type="checkbox" checked={form.is_zero_brokerage} onChange={(e) => setForm({ ...form, is_zero_brokerage: e.target.checked })} />
                  Direct Owner Listing — Eligible for Zero Brokerage Badge (0% Brokerage)
                </label>
              )}

              <div className="flex justify-between pt-3">
                <button type="button" onClick={() => setStep(0)} className="btn-outline-light"><ArrowLeft className="h-4 w-4" /> Back</button>
                <button type="button" onClick={() => setStep(2)} className="btn-gradient-primary">Next: Location <ArrowRight className="h-4 w-4" /></button>
              </div>
            </div>
          )}

          {/* STEP 2: Bengaluru Location */}
          {step === 2 && (
            <div className="space-y-4">
              <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900">
                <MapPin className="h-5 w-5 text-blue-600" /> Bengaluru Location Details
              </h2>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="text-xs font-semibold text-slate-600">State</label>
                  <input value="Karnataka" disabled className="input-premium mt-1 bg-slate-100" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">City</label>
                  <input value="Bengaluru" disabled className="input-premium mt-1 bg-slate-100" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Bengaluru Region *</label>
                  <select required value={form.region_id} onChange={(e) => setForm({ ...form, region_id: e.target.value, location_id: "", locality: "" })} className="input-premium mt-1">
                    <option value="">Select Region...</option>
                    {regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Locality *</label>
                  <select required disabled={!form.region_id} value={form.location_id} onChange={(e) => handleLocalitySelect(e.target.value)} className="input-premium mt-1 disabled:bg-slate-100">
                    <option value="">{form.region_id ? "Select Locality..." : "Select Region First"}</option>
                    {localities.map((l) => <option key={l.id} value={l.id}>{l.locality} ({l.pincode})</option>)}
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">PIN Code *</label>
                  <input required value={form.pincode} onChange={(e) => setForm({ ...form, pincode: e.target.value })} className="input-premium mt-1" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Complete Property Address *</label>
                  <input required value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} placeholder="Flat/Plot No., Street, Landmark" className="input-premium mt-1" />
                </div>
              </div>
              <div className="flex justify-between pt-3">
                <button type="button" onClick={() => setStep(1)} className="btn-outline-light"><ArrowLeft className="h-4 w-4" /> Back</button>
                <button type="button" onClick={() => setStep(3)} className="btn-gradient-primary">Next: Media &amp; Contact <ArrowRight className="h-4 w-4" /></button>
              </div>
            </div>
          )}

          {/* STEP 3: Media & Contact */}
          {step === 3 && (
            <div className="space-y-4">
              <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900">
                <Upload className="h-5 w-5 text-purple-600" /> Photos, Video &amp; Owner Contact
              </h2>
              <div>
                <label className="text-xs font-semibold text-slate-600">Upload Property Photos (JPG/PNG/WEBP — select one or multiple)</label>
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
                  className="input-premium mt-1"
                />
                {previewUrls.length > 0 && (
                  <div className="mt-3 grid grid-cols-3 gap-2.5 sm:grid-cols-5">
                    {previewUrls.map((src, idx) => (
                      <div key={idx} className="relative overflow-hidden rounded-xl border border-slate-200 bg-slate-100">
                        <img src={src} alt={`Selected ${idx + 1}`} className="h-20 w-full object-cover" />
                        {idx === 0 && (
                          <span className="absolute left-1 top-1 rounded bg-blue-600 px-1.5 py-0.5 text-[9px] font-bold text-white">
                            Primary
                          </span>
                        )}
                        <button
                          type="button"
                          onClick={() => {
                            setUploadFiles((p) => p.filter((_, i) => i !== idx));
                            setPreviewUrls((p) => p.filter((_, i) => i !== idx));
                          }}
                          className="absolute right-1 top-1 rounded-full bg-rose-600 px-1.5 text-[10px] font-bold text-white"
                        >
                          ×
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <input placeholder="Or Paste Image URL (optional)" value={form.image_urls[0]} onChange={(e) => setForm({ ...form, image_urls: [e.target.value] })} className="input-premium" />
                <input placeholder="Property Video URL (MP4 / YouTube, optional)" value={form.video_url} onChange={(e) => setForm({ ...form, video_url: e.target.value })} className="input-premium" />
              </div>
              <div className="grid gap-3 sm:grid-cols-3 pt-2">
                <input required placeholder="Owner / Contact Name" value={form.owner_contact_name} onChange={(e) => setForm({ ...form, owner_contact_name: e.target.value })} className="input-premium" />
                <input required placeholder="Mobile Number" value={form.owner_contact_phone} onChange={(e) => setForm({ ...form, owner_contact_phone: e.target.value })} className="input-premium" />
                <input required type="email" placeholder="Contact Email" value={form.owner_contact_email} onChange={(e) => setForm({ ...form, owner_contact_email: e.target.value })} className="input-premium" />
              </div>
              <div className="flex justify-between pt-3">
                <button type="button" onClick={() => setStep(2)} className="btn-outline-light"><ArrowLeft className="h-4 w-4" /> Back</button>
                <button type="button" onClick={() => setStep(4)} className="btn-gradient-primary">Preview Listing <Eye className="h-4 w-4" /></button>
              </div>
            </div>
          )}

          {/* STEP 4: Preview & Submit FREE */}
          {step === 4 && (
            <div className="space-y-5">
              <h2 className="text-lg font-bold text-slate-900">Preview Your Free Listing</h2>
              <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-5 space-y-2 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-blue-600 px-2.5 py-0.5 text-xs font-bold uppercase text-white">{form.listing_type}</span>
                  {form.is_zero_brokerage && <span className="rounded-full bg-emerald-600 px-2.5 py-0.5 text-xs font-bold text-white">Zero Brokerage</span>}
                  <span className="rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-xs font-bold text-emerald-700">Live Immediately • Free Listing</span>
                </div>
                <p className="text-xl font-extrabold text-slate-900">{form.title || "(Untitled Property)"}</p>
                <p className="font-bold text-blue-700">{formatINR(Number(form.price_inr) || 0)}</p>
                <p className="text-xs text-slate-600">
                  {form.locality}, Bengaluru ({form.pincode}) • {form.bedrooms} BHK • {form.built_up_area_sqft} sq.ft • {form.furnishing_status.replace("_", " ")}
                </p>
                <p className="text-xs text-slate-600">{form.description}</p>
              </div>

              <div className="flex items-center gap-2 rounded-xl bg-emerald-50 border border-emerald-200 p-3.5 text-xs font-semibold text-emerald-800">
                <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-600" />
                <span>
                  Listing Fee: <strong>₹0 (100% FREE)</strong>. Your property will go live immediately upon submission. By publishing, you agree to our{" "}
                  <Link href="/terms-and-conditions" target="_blank" className="underline font-bold">Terms and Conditions</Link>.
                </span>
              </div>

              <div className="flex justify-between pt-2">
                <button type="button" onClick={() => setStep(3)} className="btn-outline-light"><ArrowLeft className="h-4 w-4" /> Edit</button>
                <button type="button" disabled={submitting} onClick={handlePublishFree} className="btn-gradient-emerald px-8 py-3 text-sm font-extrabold">
                  {submitting ? "Publishing..." : "Publish Property FREE Now →"}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
