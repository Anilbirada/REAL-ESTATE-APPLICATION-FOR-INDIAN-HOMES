"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ShieldCheck, Wallet, ClipboardCheck, Wrench, FileText, UserCheck,
  CheckCircle2, ArrowRight, Globe2, Building2, Handshake, X, Loader2,
} from "lucide-react";
import { apiFetch } from "@/lib/api";

const COUNTRY_CODES = [
  { code: "+91", label: "🇮🇳 +91 (India)" },
  { code: "+1", label: "🇺🇸 +1 (USA / Canada)" },
  { code: "+44", label: "🇬🇧 +44 (UK)" },
  { code: "+971", label: "🇦🇪 +971 (UAE)" },
  { code: "+65", label: "🇸🇬 +65 (Singapore)" },
  { code: "+61", label: "🇦🇺 +61 (Australia)" },
  { code: "+49", label: "🇩🇪 +49 (Germany)" },
];

const SERVICES = [
  "Rent My Property",
  "Sell My Property",
  "Complete Property Management",
  "Tenant Verification",
  "Rent Collection",
  "Property Inspection",
  "Home Maintenance",
  "Buy Property",
];

const WHY_CHOOSE = [
  { icon: Building2, title: "Property Management", desc: "End-to-end Bengaluru property care with a dedicated local relationship manager." },
  { icon: ShieldCheck, title: "Buy Property", desc: "Verified Bengaluru residential & investment properties with remote legal due diligence." },
  { icon: Globe2, title: "Rent Property", desc: "Zero-brokerage rental marketing, tenant screening, and fast occupancy." },
  { icon: UserCheck, title: "Tenant Management", desc: "KYC verification, background checks, and remote owner approval before move-in." },
  { icon: FileText, title: "Rental Agreements", desc: "Drafting, versioned owner review, Karnataka e-Stamping & registration workflows." },
  { icon: CheckCircle2, title: "Online Digital Signing", desc: "Mobile-friendly remote signing links with version lock and SHA-256 audit trail." },
  { icon: Wallet, title: "Rent Management", desc: "Structured INR rent tracking, verified receipts, overdue reminders & statements." },
  { icon: Wrench, title: "Property Maintenance", desc: "Painting, plumbing, electrical & cleaning with upfront quotes approved by you first." },
  { icon: ClipboardCheck, title: "Property Inspections", desc: "Scheduled move-in, periodic & move-out inspections with photo-backed PDF reports." },
  { icon: Wallet, title: "Financial Reports", desc: "Official INR net rental income statements with indicative GBP/USD/AED/SGD display." },
  { icon: ShieldCheck, title: "Legal Document Management", desc: "Private encrypted document vault for deeds, agreements, receipts & inspection PDFs." },
];

export default function PropertyManagementLanding() {
  const [categories, setCategories] = useState<any[]>([]);
  const [form, setForm] = useState({
    full_name: "",
    country_code: "+44",
    mobile_number: "",
    email: "",
    property_location: "",
    property_type: "Apartment",
    required_service: "Complete Property Management",
    additional_requirements: "",
  });
  const [busy, setBusy] = useState(false);
  const [submittedCode, setSubmittedCode] = useState("");
  const [err, setErr] = useState("");

  // Become a Partner modal state
  const [partnerOpen, setPartnerOpen] = useState(false);
  const [partnerForm, setPartnerForm] = useState({
    full_name: "",
    mobile_number: "",
    email: "",
    service_category: "Home Maintenance",
    city: "Bengaluru",
    experience_years: "3",
    business_info: "",
  });
  const [partnerMsg, setPartnerMsg] = useState("");
  const [partnerErr, setPartnerErr] = useState("");

  useEffect(() => {
    apiFetch("/property-management/service-categories")
      .then((res) => setCategories(res?.items || []))
      .catch(() => {});
  }, []);

  const handleEnquirySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setErr("");
    setSubmittedCode("");
    try {
      const res = await apiFetch("/property-management/enquiries", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setSubmittedCode(res.enquiry_code);
      setForm((f) => ({ ...f, full_name: "", mobile_number: "", email: "", property_location: "", additional_requirements: "" }));
    } catch (ex: any) {
      setErr(ex?.message || "Failed to submit enquiry. Please check your details.");
    } finally {
      setBusy(false);
    }
  };

  const handlePartnerSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setPartnerErr("");
    setPartnerMsg("");
    try {
      const res = await apiFetch("/property-management/partners/apply", {
        method: "POST",
        body: JSON.stringify({ ...partnerForm, experience_years: Number(partnerForm.experience_years) || 1 }),
      });
      setPartnerMsg(`Application submitted! Reference: ${res.partner_code}. Only admin-approved partners receive assignments.`);
    } catch (ex: any) {
      setPartnerErr(ex?.message || "Partner submission failed.");
    }
  };

  return (
    <div className="min-h-screen bg-[var(--color-background)] text-[var(--color-text)] pb-16">
      {/* HERO SECTION + RIGHT-SIDE INTERNATIONAL ENQUIRY FORM */}
      <section className="relative overflow-hidden bg-gradient-to-br from-[#0B2245] via-[#133A6E] to-[#0D6E5B] text-white py-12 lg:py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid gap-8 lg:grid-cols-12 items-start">
            {/* Left Value Prop */}
            <div className="lg:col-span-7 space-y-5 pt-2">
              <span className="inline-flex items-center gap-2 rounded-full bg-white/15 px-3.5 py-1 text-xs font-extrabold uppercase tracking-wider text-amber-300 backdrop-blur-sm">
                <Globe2 className="h-4 w-4" /> Indian Homes NRI &amp; Property Management • Bengaluru
              </span>
              <h1 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold leading-tight tracking-tight">
                MANAGE YOUR INDIAN PROPERTY FROM ANYWHERE IN THE WORLD.
              </h1>
              <p className="text-base sm:text-lg font-bold text-amber-300">
                &ldquo;Your Property in India. Our Responsibility. Your Control From Anywhere.&rdquo;
              </p>
              <p className="text-sm sm:text-base text-slate-100/90 leading-relaxed max-w-2xl">
                Complete Bengaluru NRI Property Management: Buy, Rent, Verified Tenant Management, Remote Rental Agreements, Online Digital Signing, Rent Management, Owner-Approved Maintenance, Inspections, Financial Reports &amp; Legal Document Vault.
              </p>

              <div className="flex flex-wrap gap-3 pt-2">
                <Link href="/my-property-services" className="btn-gradient-emerald !px-5 !py-3 text-xs sm:text-sm font-extrabold">
                  <Building2 className="h-4 w-4" /> GET STARTED – NRI PROPERTY MANAGEMENT
                </Link>
                <Link href="/register?next=/my-property-services" className="rounded-xl border border-amber-300/60 bg-amber-400/20 px-4 py-3 text-xs sm:text-sm font-extrabold text-amber-200 backdrop-blur-sm transition hover:bg-amber-400/30">
                  NRI Owner Register / Login
                </Link>
                <Link href="/nri-demo" className="rounded-xl border border-white/30 bg-white/10 px-4 py-3 text-xs sm:text-sm font-bold text-white backdrop-blur-sm transition hover:bg-white/20">
                  NRI Demo Mode (5 Sample Cases)
                </Link>
                <button
                  type="button"
                  onClick={() => setPartnerOpen(true)}
                  className="rounded-xl border border-white/30 bg-white/10 px-4 py-3 text-xs sm:text-sm font-bold text-white backdrop-blur-sm transition hover:bg-white/20 inline-flex items-center gap-2"
                >
                  <Handshake className="h-4 w-4" /> Become a Partner
                </button>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 pt-4 text-xs">
                {[
                  "Remote Rental Agreements & PDF",
                  "Owner Approval Before Signing",
                  "0% Brokerage Property Listings",
                ].map((tag) => (
                  <div key={tag} className="flex items-center gap-2 rounded-xl bg-white/10 px-3 py-2.5 backdrop-blur-sm">
                    <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-300" />
                    <span className="font-semibold">{tag}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Right Floating Enquiry Form */}
            <div className="lg:col-span-5">
              <div className="rounded-3xl bg-white p-6 text-slate-900 shadow-2xl border border-slate-200">
                <h2 className="text-lg font-extrabold text-slate-900">Contact Our Bengaluru Property Experts</h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  International &amp; Indian phone numbers supported. Transparent service fees disclosed upfront.
                </p>

                {submittedCode ? (
                  <div className="mt-4 rounded-2xl bg-emerald-50 border border-emerald-200 p-5 text-center space-y-2">
                    <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-600" />
                    <p className="text-sm font-extrabold text-emerald-900">Enquiry Submitted Successfully!</p>
                    <p className="text-xs font-mono font-bold text-emerald-800">Enquiry ID: {submittedCode}</p>
                    <p className="text-xs text-emerald-700">
                      Our Bengaluru Property Management team has been notified and will reach out shortly.
                    </p>
                    <button
                      type="button"
                      onClick={() => setSubmittedCode("")}
                      className="mt-2 text-xs font-bold text-indigo-700 underline"
                    >
                      Submit Another Enquiry
                    </button>
                  </div>
                ) : (
                  <form onSubmit={handleEnquirySubmit} className="mt-4 space-y-3">
                    <input
                      required
                      placeholder="Full Name *"
                      value={form.full_name}
                      onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                      className="input-premium text-xs"
                    />
                    <div className="grid grid-cols-12 gap-2">
                      <select
                        value={form.country_code}
                        onChange={(e) => setForm({ ...form, country_code: e.target.value })}
                        className="input-premium col-span-5 text-xs"
                      >
                        {COUNTRY_CODES.map((c) => (
                          <option key={c.code} value={c.code}>{c.label}</option>
                        ))}
                      </select>
                      <input
                        required
                        placeholder="Mobile Number *"
                        value={form.mobile_number}
                        onChange={(e) => setForm({ ...form, mobile_number: e.target.value })}
                        className="input-premium col-span-7 text-xs"
                      />
                    </div>
                    <input
                      required
                      type="email"
                      placeholder="Email Address *"
                      value={form.email}
                      onChange={(e) => setForm({ ...form, email: e.target.value })}
                      className="input-premium text-xs"
                    />
                    <div className="grid grid-cols-2 gap-2">
                      <input
                        required
                        placeholder="Bengaluru Locality *"
                        value={form.property_location}
                        onChange={(e) => setForm({ ...form, property_location: e.target.value })}
                        className="input-premium text-xs"
                      />
                      <select
                        value={form.property_type}
                        onChange={(e) => setForm({ ...form, property_type: e.target.value })}
                        className="input-premium text-xs"
                      >
                        <option value="Apartment">Apartment</option>
                        <option value="Villa">Villa</option>
                        <option value="Independent House">Independent House</option>
                        <option value="Commercial">Commercial</option>
                        <option value="Plot">Plot</option>
                      </select>
                    </div>
                    <select
                      value={form.required_service}
                      onChange={(e) => setForm({ ...form, required_service: e.target.value })}
                      className="input-premium text-xs"
                    >
                      {SERVICES.map((s) => (
                        <option key={s} value={s}>{s}</option>
                      ))}
                    </select>
                    <textarea
                      rows={2}
                      placeholder="Additional requirements (optional)..."
                      value={form.additional_requirements}
                      onChange={(e) => setForm({ ...form, additional_requirements: e.target.value })}
                      className="input-premium text-xs"
                    />
                    {err && <p className="rounded-xl bg-rose-50 p-2.5 text-xs font-bold text-rose-700">{err}</p>}
                    <button type="submit" disabled={busy} className="btn-gradient-primary w-full !py-3 text-xs font-extrabold">
                      {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : "Request Property Management Consultation"}
                    </button>
                  </form>
                )}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* WHY CHOOSE INDIAN HOMES (6 SERVICE CARDS) */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="text-center max-w-2xl mx-auto">
          <h2 className="text-2xl sm:text-3xl font-extrabold">Why Choose Indian Homes Properties</h2>
          <p className="mt-2 text-sm text-[var(--color-text-muted)]">
            Complete on-ground Bengaluru execution while you retain full financial &amp; legal control from anywhere.
          </p>
        </div>
        <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {WHY_CHOOSE.map((item) => (
            <div key={item.title} className="card-premium p-6 space-y-3 transition hover:shadow-lg">
              <span className="inline-flex h-11 w-11 items-center justify-center rounded-2xl bg-indigo-600/10 text-indigo-700">
                <item.icon className="h-5 w-5" />
              </span>
              <h3 className="text-base font-extrabold">{item.title}</h3>
              <p className="text-xs sm:text-sm text-[var(--color-text-muted)] leading-relaxed">{item.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* TRANSPARENT SERVICE CHARGES (ADMIN CONFIGURABLE) */}
      {categories.length > 0 && (
        <section className="bg-[var(--color-surface)] py-12 border-y" style={{ borderColor: "var(--color-border)" }}>
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <h2 className="text-2xl font-extrabold">Transparent Service Charges</h2>
            <p className="mt-1 text-xs sm:text-sm text-[var(--color-text-muted)]">
              While basic property listings remain 100% Free with 0% brokerage, managed NRI services carry clear, upfront fees configured by administration.
            </p>
            <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {categories.map((c) => (
                <div key={c.id} className="card-premium p-5 flex flex-col justify-between">
                  <div>
                    <p className="text-sm font-extrabold">{c.name}</p>
                    <p className="mt-1 text-xs text-[var(--color-text-muted)]">{c.description}</p>
                  </div>
                  <div className="mt-4 border-t pt-3" style={{ borderColor: "var(--color-border)" }}>
                    <p className="text-lg font-extrabold text-[var(--color-primary)]">
                      ₹{Math.round(c.base_fee_inr).toLocaleString("en-IN")}{" "}
                      <span className="text-[11px] font-semibold text-[var(--color-text-muted)]">({c.fee_model.replace(/_/g, " ")})</span>
                    </p>
                    {c.fee_disclosure && <p className="mt-1 text-[11px] text-[var(--color-text-muted)]">{c.fee_disclosure}</p>}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* BUY, SELL & RENT DEDICATED SERVICE SECTIONS */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <h2 className="text-2xl sm:text-3xl font-extrabold">Buy, Sell &amp; Rent in Bengaluru</h2>
        <div className="mt-6 grid gap-6 md:grid-cols-3">
          <div className="card-premium p-6 flex flex-col justify-between space-y-4">
            <div>
              <span className="rounded-full bg-blue-100 px-3 py-1 text-[11px] font-extrabold text-blue-800">BUY PROPERTY</span>
              <h3 className="mt-3 text-lg font-extrabold">Verified Bengaluru Discovery</h3>
              <p className="mt-1.5 text-xs text-[var(--color-text-muted)]">
                Browse verified apartments, villas &amp; plots, schedule site visits, and request legal document checks remotely.
              </p>
            </div>
            <Link href="/properties?listing_type=buy" className="btn-gradient-primary !py-2.5 text-xs">
              Explore Buy Properties <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          <div className="card-premium p-6 flex flex-col justify-between space-y-4">
            <div>
              <span className="rounded-full bg-emerald-100 px-3 py-1 text-[11px] font-extrabold text-emerald-800">SELL PROPERTY</span>
              <h3 className="mt-3 text-lg font-extrabold">Free Listing &amp; Assisted Sales</h3>
              <p className="mt-1.5 text-xs text-[var(--color-text-muted)]">
                List your Bengaluru property free with photo galleries, buyer enquiry routing, and coordinated site visits.
              </p>
            </div>
            <Link href="/post-property" className="btn-gradient-emerald !py-2.5 text-xs">
              Post Property Free <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          <div className="card-premium p-6 flex flex-col justify-between space-y-4">
            <div>
              <span className="rounded-full bg-amber-100 px-3 py-1 text-[11px] font-extrabold text-amber-800">RENT &amp; AGREEMENTS</span>
              <h3 className="mt-3 text-lg font-extrabold">Remote Rental &amp; Digital Signing</h3>
              <p className="mt-1.5 text-xs text-[var(--color-text-muted)]">
                Approve tenants, review draft PDFs, sign online from abroad, and track Karnataka e-Stamping &amp; monthly rent.
              </p>
            </div>
            <Link href="/my-property-services" className="btn-outline-light !py-2.5 text-xs">
              Manage Rentals &amp; Agreements <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </section>

      {/* BECOME A PARTNER MODAL */}
      {partnerOpen && (
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-950/65 p-4 backdrop-blur-sm"
          onClick={(e) => e.target === e.currentTarget && setPartnerOpen(false)}
        >
          <div className="relative w-full max-w-lg rounded-3xl bg-white p-6 text-slate-900 shadow-2xl">
            <button type="button" onClick={() => setPartnerOpen(false)} className="absolute right-4 top-4 rounded-full bg-slate-100 p-2">
              <X className="h-4 w-4" />
            </button>
            <h3 className="text-lg font-extrabold">Become a Verified Service Partner</h3>
            <p className="text-xs text-slate-500 mt-1">
              Plumbing, electrical, painting, cleaning, inspection &amp; property-care professionals in Bengaluru.
            </p>
            {partnerMsg ? (
              <div className="mt-4 rounded-2xl bg-emerald-50 p-4 text-xs font-bold text-emerald-800">{partnerMsg}</div>
            ) : (
              <form onSubmit={handlePartnerSubmit} className="mt-4 space-y-3">
                <input required placeholder="Full Name *" value={partnerForm.full_name} onChange={(e) => setPartnerForm({ ...partnerForm, full_name: e.target.value })} className="input-premium text-xs" />
                <div className="grid grid-cols-2 gap-2">
                  <input required placeholder="Mobile Number *" value={partnerForm.mobile_number} onChange={(e) => setPartnerForm({ ...partnerForm, mobile_number: e.target.value })} className="input-premium text-xs" />
                  <input required type="email" placeholder="Email *" value={partnerForm.email} onChange={(e) => setPartnerForm({ ...partnerForm, email: e.target.value })} className="input-premium text-xs" />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <select value={partnerForm.service_category} onChange={(e) => setPartnerForm({ ...partnerForm, service_category: e.target.value })} className="input-premium text-xs">
                    {["Home Maintenance", "Plumbing", "Electrical Repairs", "Painting", "Deep Cleaning", "Property Inspection", "Pest Control", "Legal / Documentation"].map((cat) => (
                      <option key={cat} value={cat}>{cat}</option>
                    ))}
                  </select>
                  <input type="number" min={0} placeholder="Experience (Years)" value={partnerForm.experience_years} onChange={(e) => setPartnerForm({ ...partnerForm, experience_years: e.target.value })} className="input-premium text-xs" />
                </div>
                <textarea rows={2} placeholder="Business info & Bengaluru areas covered..." value={partnerForm.business_info} onChange={(e) => setPartnerForm({ ...partnerForm, business_info: e.target.value })} className="input-premium text-xs" />
                {partnerErr && <p className="text-xs font-bold text-rose-600">{partnerErr}</p>}
                <button type="submit" className="btn-gradient-primary w-full !py-2.5 text-xs">Submit Partner Application</button>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
