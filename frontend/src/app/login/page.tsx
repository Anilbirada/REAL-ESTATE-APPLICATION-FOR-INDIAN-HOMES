"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Lock, Mail, LogIn, ShieldCheck, Eye, EyeOff } from "lucide-react";
import { useAuth } from "@/context/AuthContext";

const DEMO_ACCOUNTS = [
  { role: "Super Admin", email: "superadmin@indianhomes.in" },
  { role: "Admin", email: "admin@indianhomes.in" },
  { role: "Property Manager", email: "pm@indianhomes.in" },
  { role: "Sales Manager", email: "sales@indianhomes.in" },
  { role: "Agent", email: "agent.rajesh@indianhomes.in" },
  { role: "Builder", email: "builder@indianhomes.in" },
  { role: "Owner", email: "owner@indianhomes.in" },
  { role: "Buyer", email: "buyer@indianhomes.in" },
  { role: "Tenant", email: "tenant@indianhomes.in" },
  { role: "Advertiser", email: "advertiser@indianhomes.in" },
];

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await login(email, password);
      router.push("/dashboard");
    } catch (err: any) {
      setError(err.message || "Login failed");
    } finally {
      setBusy(false);
    }
  };

  const fillDemo = (demoEmail: string) => {
    setEmail(demoEmail);
    setPassword("IndianHomes@2026");
  };

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-14 transition-colors duration-300">
      <div className="mx-auto grid max-w-5xl gap-8 px-4 sm:px-6 lg:grid-cols-12 lg:px-8">
        {/* Login Card */}
        <div className="card-premium p-8 lg:col-span-7">
          <div className="flex items-center gap-3">
            <span className="inline-flex rounded-xl bg-white/95 px-2.5 py-1">
              <img src="/logo.png" alt="INDIAN HOMES" className="h-9 w-auto" />
            </span>
          </div>
          <h1 className="mt-5 text-2xl font-extrabold text-slate-900">Sign in to INDIAN HOMES</h1>
          <p className="mt-1 text-sm text-slate-600">Access your role dashboard, CRM, bookings, rentals, and documents.</p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="text-xs font-bold text-slate-700">Email Address</label>
              <div className="relative mt-1">
                <Mail className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <input
                  required
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@indianhomes.in"
                  className="input-premium pl-10"
                />
              </div>
            </div>

            <div>
              <label className="text-xs font-bold text-slate-700">Password</label>
              <div className="relative mt-1">
                <Lock className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <input
                  required
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="input-premium pl-10 pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((s) => !s)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-3 top-2.5 text-slate-400 hover:text-[var(--color-text)]"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            {error && <p className="rounded-xl bg-rose-50 px-3.5 py-2.5 text-xs font-semibold text-rose-600">{error}</p>}

            <button type="submit" disabled={busy} className="btn-gradient-primary w-full py-3">
              <LogIn className="h-4 w-4" /> {busy ? "Signing In..." : "Sign In"}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-600">
            New to INDIAN HOMES?{" "}
            <Link href="/register" className="font-bold text-blue-600 hover:underline">
              Create an Account
            </Link>
          </p>
        </div>

        {/* Demo Accounts Quick-Fill Panel */}
        <div className="card-premium border-blue-100 bg-blue-50/40 p-6 lg:col-span-5">
          <div className="flex items-center gap-2 text-sm font-bold text-blue-900">
            <ShieldCheck className="h-4 w-4 text-blue-600" /> Demo Role Accounts (RBAC)
          </div>
          <p className="mt-1 text-xs text-slate-600">
            Click any role below to auto-fill credentials (password: <code className="font-mono font-bold text-slate-800">IndianHomes@2026</code>):
          </p>
          <div className="mt-4 grid grid-cols-1 gap-2">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.email}
                type="button"
                onClick={() => fillDemo(acc.email)}
                className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-left text-xs transition hover:border-blue-400 hover:bg-blue-50/60"
              >
                <span className="font-bold text-slate-900">{acc.role}</span>
                <span className="font-mono text-[11px] text-slate-500">{acc.email}</span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
