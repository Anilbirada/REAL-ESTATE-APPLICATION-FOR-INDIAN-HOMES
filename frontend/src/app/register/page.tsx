"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { UserPlus } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useSiteConfig } from "@/context/SiteConfigContext";

function RegisterForm() {
  const { register } = useAuth();
  const { config } = useSiteConfig();
  const router = useRouter();
  const params = useSearchParams();
  const nextUrl = params.get("next") || "/dashboard";

  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    role: params.get("role") || "buyer",
  });
  const [termsAccepted, setTermsAccepted] = useState(false);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSuccessMsg("");
    const cleanEmail = form.email.trim().toLowerCase();
    const cleanPhone = form.phone.trim();
    const phoneDigits = cleanPhone.replace(/\D/g, "");
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) {
      setError("Please enter a valid email address.");
      return;
    }
    if (phoneDigits.length < 10) {
      setError("Please enter a valid 10-digit mobile number.");
      return;
    }
    if (
      form.password.length < 8 ||
      !/[A-Z]/.test(form.password) ||
      !/[a-z]/.test(form.password) ||
      !/\d/.test(form.password) ||
      !/[^A-Za-z0-9]/.test(form.password)
    ) {
      setError("Password must be at least 8 characters and include uppercase, lowercase, number, and special character.");
      return;
    }
    if (!termsAccepted) {
      setError("Please agree to the Terms and Conditions and Privacy Policy before registering.");
      return;
    }
    setBusy(true);
    try {
      await register({
        ...form,
        email: cleanEmail,
        full_name: form.full_name.trim(),
        phone: cleanPhone,
        terms_accepted: true,
        terms_version: config.terms_version || "2026.1",
      });
      setSuccessMsg("Account created successfully! Redirecting to your dashboard...");
      router.push(nextUrl);
    } catch (err: any) {
      setError(err.message || "Registration failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-14 transition-colors duration-300">
      <div className="mx-auto max-w-lg px-4">
        <div className="card-premium p-6 sm:p-8">
          <span className="inline-flex items-center rounded-xl bg-white/95 px-3 py-1.5 shadow-sm">
            <img src="/logo.png" alt={config.brand_name} className="h-11 w-auto" />
          </span>
          <h1 className="mt-5 text-2xl font-extrabold text-slate-900">Create Your {config.brand_name} Account</h1>
          <p className="mt-1 text-sm text-slate-600">Join as a Buyer, Property Owner, Real Estate Agent, Builder, or Tenant.</p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="text-xs font-bold text-slate-700">Account Role</label>
              <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} className="input-premium mt-1">
                <option value="buyer">Buyer — Search, Shortlist &amp; Book Homes</option>
                <option value="owner">Property Owner / Seller — List &amp; Sell/Rent</option>
                <option value="agent">Real Estate Agent — CRM, Listings &amp; Commissions</option>
                <option value="builder">Builder / Developer — Manage Projects</option>
                <option value="tenant">Tenant — Rent &amp; Maintenance Portal</option>
              </select>
            </div>

            <div>
              <label className="text-xs font-bold text-slate-700">Full Name *</label>
              <input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} placeholder="e.g. Aarav Sharma" className="input-premium mt-1" />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="text-xs font-bold text-slate-700">Email Address *</label>
                <input required type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="aarav@example.com" className="input-premium mt-1" />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-700">Mobile Number (+91) *</label>
                <input required type="tel" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} placeholder="9876543210" className="input-premium mt-1" />
              </div>
            </div>

            <div>
              <label className="text-xs font-bold text-slate-700">Password (min 8 characters) *</label>
              <input required minLength={8} type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} placeholder="Create a strong password" className="input-premium mt-1" />
            </div>

            <label className="flex items-start gap-2.5 rounded-xl border p-3 text-xs cursor-pointer" style={{ borderColor: "var(--color-border)" }}>
              <input
                type="checkbox"
                checked={termsAccepted}
                onChange={(e) => setTermsAccepted(e.target.checked)}
                data-testid="terms-checkbox"
                className="mt-0.5 h-4 w-4 rounded"
              />
              <span className="leading-relaxed text-slate-700">
                I agree to the{" "}
                <Link href="/terms-and-conditions" target="_blank" className="font-bold text-blue-600 underline">
                  Terms and Conditions
                </Link>{" "}
                and Privacy Policy.
              </span>
            </label>

            {successMsg && (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-semibold text-emerald-700">
                <p>{successMsg}</p>
              </div>
            )}

            {error && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-xs font-semibold text-rose-700">
                <p>{error}</p>
                {(error.toLowerCase().includes("already exists") || error.toLowerCase().includes("log in")) && (
                  <div className="mt-2.5 flex flex-wrap gap-2">
                    <Link
                      href="/login"
                      className="inline-flex items-center rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-blue-700"
                    >
                      Login
                    </Link>
                    <Link
                      href="/forgot-password"
                      className="inline-flex items-center rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-bold text-rose-700 hover:bg-rose-100"
                    >
                      Forgot Password
                    </Link>
                  </div>
                )}
              </div>
            )}

            <button type="submit" disabled={busy} className="btn-gradient-primary w-full py-3">
              <UserPlus className="h-4 w-4" /> {busy ? "Creating Account..." : "Create Account"}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-600">
            Already have an account?{" "}
            <Link href={`/login${nextUrl !== "/dashboard" ? `?next=${encodeURIComponent(nextUrl)}` : ""}`} className="font-bold text-blue-600 hover:underline">
              Sign In with Mobile
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}

export default function RegisterPage() {
  return (
    <Suspense fallback={<div className="p-12 text-center text-slate-500">Loading...</div>}>
      <RegisterForm />
    </Suspense>
  );
}
