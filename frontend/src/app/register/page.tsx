"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { UserPlus } from "lucide-react";
import { useAuth } from "@/context/AuthContext";

function RegisterForm() {
  const { register } = useAuth();
  const router = useRouter();
  const params = useSearchParams();

  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    role: params.get("role") || "buyer",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await register(form);
      router.push("/dashboard");
    } catch (err: any) {
      setError(err.message || "Registration failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-14 transition-colors duration-300">
      <div className="mx-auto max-w-lg px-4">
        <div className="card-premium p-8">
          <span className="inline-flex rounded-xl bg-white/95 px-2.5 py-1">
            <img src="/logo.png" alt="INDIAN HOMES" className="h-9 w-auto" />
          </span>
          <h1 className="mt-5 text-2xl font-extrabold text-slate-900">Create Your INDIAN HOMES Account</h1>
          <p className="mt-1 text-sm text-slate-600">Join as a Buyer, Property Owner, Real Estate Agent, Builder, or Tenant.</p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="text-xs font-bold text-slate-700">Account Role</label>
              <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} className="input-premium mt-1">
                <option value="buyer">Buyer — Search, Shortlist & Book Homes</option>
                <option value="owner">Property Owner / Seller — List & Sell/Rent</option>
                <option value="agent">Real Estate Agent — CRM, Listings & Commissions</option>
                <option value="builder">Builder / Developer — Manage Projects</option>
                <option value="tenant">Tenant — Rent & Maintenance Portal</option>
              </select>
            </div>

            <div>
              <label className="text-xs font-bold text-slate-700">Full Name</label>
              <input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} placeholder="e.g. Aarav Sharma" className="input-premium mt-1" />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="text-xs font-bold text-slate-700">Email Address</label>
                <input required type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="aarav@example.com" className="input-premium mt-1" />
              </div>
              <div>
                <label className="text-xs font-bold text-slate-700">Phone (+91)</label>
                <input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} placeholder="+91-9876543210" className="input-premium mt-1" />
              </div>
            </div>

            <div>
              <label className="text-xs font-bold text-slate-700">Password (min 8 characters)</label>
              <input required minLength={8} type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} placeholder="Create a strong password" className="input-premium mt-1" />
            </div>

            {error && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-semibold text-rose-700">
                <p>{error}</p>
                {(error.toLowerCase().includes("already") || error.toLowerCase().includes("log in")) && (
                  <Link href="/login" className="mt-1 inline-block font-bold underline">
                    Go to Sign In →
                  </Link>
                )}
              </div>
            )}

            <button type="submit" disabled={busy} className="btn-gradient-primary w-full py-3">
              <UserPlus className="h-4 w-4" /> {busy ? "Creating Account..." : "Create Account"}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-600">
            Already have an account?{" "}
            <Link href="/login" className="font-bold text-blue-600 hover:underline">
              Sign In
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
