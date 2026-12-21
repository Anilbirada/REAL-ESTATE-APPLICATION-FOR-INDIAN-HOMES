"use client";

import React, { useEffect, useState } from "react";
import { Megaphone, CheckCircle2, ExternalLink } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { BengaluruRegion, BengaluruLocality, fetchBengaluruRegions, fetchBengaluruLocalities } from "@/lib/locations";
import { useAuth } from "@/context/AuthContext";

export default function AdvertisePage() {
  const { user } = useAuth();
  const [regions, setRegions] = useState<BengaluruRegion[]>([]);
  const [localities, setLocalities] = useState<BengaluruLocality[]>([]);
  const [submitted, setSubmitted] = useState<any>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const today = new Date().toISOString().slice(0, 10);
  const nextMonth = new Date(Date.now() + 86400000 * 30).toISOString().slice(0, 10);

  const [form, setForm] = useState({
    advertiser_name: "",
    business_name: "",
    contact_person: "",
    mobile: "",
    email: "",
    whatsapp: "",
    title: "",
    description: "",
    category: "real_estate_projects",
    ad_format: "horizontal_banner",
    image_url: "https://images.unsplash.com/photo-1600585154340-be6161a56a0c?auto=format&fit=crop&w=1200&q=80",
    video_url: "",
    destination_url: "https://indianhomes.in",
    placement: "homepage_below_search",
    target_region_id: "",
    target_locality_id: "",
    target_audience: "Bengaluru Homebuyers & Investors",
    start_date: today,
    end_date: nextMonth,
    package_type: "free_promo",
  });

  useEffect(() => {
    fetchBengaluruRegions(false).then(setRegions).catch(() => {});
  }, []);

  useEffect(() => {
    if (user) {
      setForm((f) => ({
        ...f,
        advertiser_name: f.advertiser_name || user.full_name,
        email: f.email || user.email || "",
        mobile: f.mobile || user.phone || "",
      }));
    }
  }, [user]);

  useEffect(() => {
    if (!form.target_region_id) {
      setLocalities([]);
      return;
    }
    fetchBengaluruLocalities({ region_id: form.target_region_id }).then(setLocalities).catch(() => {});
  }, [form.target_region_id]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const res = await apiFetch("/ads/submit", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          target_region_id: form.target_region_id ? Number(form.target_region_id) : null,
          target_locality_id: form.target_locality_id ? Number(form.target_locality_id) : null,
        }),
      });
      setSubmitted(res);
    } catch (err: any) {
      setError(err.message || "Failed to submit advertisement");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50/70 py-12">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
        <div className="text-center">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-purple-100 px-3.5 py-1 text-xs font-extrabold text-purple-800">
            <Megaphone className="h-3.5 w-3.5" /> ADVERTISE WITH INDIAN HOMES
          </span>
          <h1 className="mt-3 text-3xl font-extrabold text-slate-900 sm:text-4xl">
            Reach High-Intent Bengaluru Property Seekers
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Promote real estate projects, home loans, interior design, builders, or property services across targeted Bengaluru regions &amp; localities.
          </p>
        </div>

        {submitted ? (
          <div className="card-premium mx-auto mt-10 max-w-xl p-8 text-center">
            <CheckCircle2 className="mx-auto h-12 w-12 text-emerald-500" />
            <h2 className="mt-3 text-2xl font-extrabold text-slate-900">Your Advertisement Is Live Now!</h2>
            <p className="mt-2 text-sm text-slate-600">
              Campaign ID <strong className="font-mono text-blue-700">{submitted.ad_code}</strong> has been published immediately (status: <strong>{submitted.status}</strong>) and is now active in your selected Bengaluru placement with real-time impression &amp; click tracking.
            </p>
          </div>
        ) : (
          <div className="mt-10 grid gap-8 lg:grid-cols-12">
            <form onSubmit={handleSubmit} className="card-premium p-6 sm:p-8 space-y-4 lg:col-span-7">
              <h2 className="text-lg font-bold text-slate-900">Campaign Submission Form</h2>
              <div className="grid gap-3 sm:grid-cols-2">
                <input required placeholder="Advertiser Name *" value={form.advertiser_name} onChange={(e) => setForm({ ...form, advertiser_name: e.target.value })} className="input-premium" />
                <input required placeholder="Business / Brand Name *" value={form.business_name} onChange={(e) => setForm({ ...form, business_name: e.target.value })} className="input-premium" />
                <input required placeholder="Mobile Number *" value={form.mobile} onChange={(e) => setForm({ ...form, mobile: e.target.value })} className="input-premium" />
                <input required type="email" placeholder="Email Address *" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="input-premium" />
              </div>

              <input required placeholder="Advertisement Headline / Title *" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="input-premium" />
              <textarea required rows={3} placeholder="Advertisement Description *" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="input-premium" />

              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="text-xs font-semibold text-slate-600">Category</label>
                  <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="input-premium mt-1">
                    <option value="real_estate_projects">Real Estate Projects</option>
                    <option value="apartments">Apartments</option>
                    <option value="villas">Villas</option>
                    <option value="residential_plots">Residential Plots</option>
                    <option value="builders">Builders</option>
                    <option value="home_loans">Home Loans</option>
                    <option value="interior_designers">Interior Designers</option>
                    <option value="home_furniture">Home Furniture</option>
                    <option value="property_services">Property Services</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Preferred Placement</label>
                  <select value={form.placement} onChange={(e) => setForm({ ...form, placement: e.target.value })} className="input-premium mt-1">
                    <option value="homepage_below_search">Homepage Below Search Banner</option>
                    <option value="between_sections">Between Property Sections</option>
                    <option value="property_detail">Property Details Sidebar</option>
                    <option value="search_results">Search Results Page</option>
                    <option value="locality_page">Bengaluru Locality Pages</option>
                    <option value="sidebar">General Sidebar</option>
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Target Bengaluru Region</label>
                  <select value={form.target_region_id} onChange={(e) => setForm({ ...form, target_region_id: e.target.value, target_locality_id: "" })} className="input-premium mt-1">
                    <option value="">All Bengaluru Regions</option>
                    {regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Target Locality</label>
                  <select disabled={!form.target_region_id} value={form.target_locality_id} onChange={(e) => setForm({ ...form, target_locality_id: e.target.value })} className="input-premium mt-1 disabled:bg-slate-100">
                    <option value="">All Localities in Region</option>
                    {localities.map((l) => <option key={l.id} value={l.id}>{l.locality}</option>)}
                  </select>
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">Start Date *</label>
                  <input required type="date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} className="input-premium mt-1" />
                </div>
                <div>
                  <label className="text-xs font-semibold text-slate-600">End Date *</label>
                  <input required type="date" value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} className="input-premium mt-1" />
                </div>
              </div>

              <input placeholder="Banner Image URL" value={form.image_url} onChange={(e) => setForm({ ...form, image_url: e.target.value })} className="input-premium" />
              <input required placeholder="Destination URL (https://...)" value={form.destination_url} onChange={(e) => setForm({ ...form, destination_url: e.target.value })} className="input-premium" />

              {error && <p className="text-xs font-bold text-rose-600">{error}</p>}

              <button type="submit" disabled={busy} className="btn-gradient-primary w-full py-3">
                {busy ? "Publishing..." : "Publish Advertisement Live Now"}
              </button>
              <p className="text-center text-xs text-slate-500">
                By submitting an advertisement, you agree to the INDIAN HOMES PROPERTIES{" "}
                <a href="/terms-and-conditions" target="_blank" className="font-semibold underline text-blue-600">
                  Terms and Conditions
                </a>.
              </p>
            </form>

            {/* Live Ad Preview */}
            <div className="lg:col-span-5 space-y-4">
              <div className="card-premium sticky top-24 overflow-hidden border-indigo-100">
                <div className="bg-slate-50 px-4 py-2.5 text-[11px] font-extrabold uppercase tracking-wider text-indigo-600">
                  Live Sponsored Ad Preview
                </div>
                {form.image_url && <img src={form.image_url} alt="Ad preview" className="h-48 w-full object-cover" />}
                <div className="p-5">
                  <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[10px] font-bold uppercase text-indigo-700">
                    Sponsored • {form.business_name || "Your Brand Name"}
                  </span>
                  <h3 className="mt-2.5 text-lg font-extrabold text-slate-900">
                    {form.title || "Your Campaign Headline Appears Here"}
                  </h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
                    {form.description || "Describe your Bengaluru real estate offer, home loan rate, or interior service."}
                  </p>
                  <div className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-blue-600 to-purple-600 px-4 py-2 text-xs font-bold text-white">
                    Explore Offer <ExternalLink className="h-3.5 w-3.5" />
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
