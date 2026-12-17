"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Lock, Smartphone, LogIn, Eye, EyeOff } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useSiteConfig } from "@/context/SiteConfigContext";

const COUNTRY_CODES = [
  { code: "+91", label: "IN (+91)" },
  { code: "+1", label: "US (+1)" },
  { code: "+44", label: "UK (+44)" },
  { code: "+971", label: "UAE (+971)" },
  { code: "+65", label: "SG (+65)" },
];

function LoginInner() {
  const { login } = useAuth();
  const { config } = useSiteConfig();
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextUrl = searchParams.get("next") || "/dashboard";

  const [countryCode, setCountryCode] = useState("+91");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    const raw = phone.trim();
    if (!raw) {
      setError("Please enter your registered mobile number or email.");
      return;
    }
    const isEmail = raw.includes("@");
    const cleaned = isEmail ? raw.toLowerCase() : raw.replace(/\s+/g, "");
    if (isEmail) {
      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleaned)) {
        setError("Please enter a valid email address.");
        return;
      }
    } else if (cleaned.replace(/\D/g, "").length < 10) {
      setError("Please enter a valid 10-digit mobile number.");
      return;
    }
    setBusy(true);
    try {
      await login(cleaned, password, countryCode);
      router.push(nextUrl);
    } catch (err: any) {
      setError(err.message || "Invalid mobile number/email or password");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-12 sm:py-16 transition-colors duration-300">
      <div className="mx-auto max-w-md px-4 sm:px-6">
        <div className="card-premium p-6 sm:p-8">
          <div className="flex items-center gap-3">
            <span className="inline-flex items-center rounded-xl bg-white/95 px-3 py-1.5 shadow-sm">
              <img src="/logo.png" alt={config.brand_name} className="h-11 w-auto" />
            </span>
          </div>

          <h1 className="mt-5 text-2xl font-extrabold text-slate-900">Sign in to Your Account</h1>
          <p className="mt-1 text-sm text-slate-600">
            Enter your registered mobile number or email and password to access your {config.brand_name} dashboard.
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label htmlFor="login-phone" className="text-xs font-bold text-slate-700">
                Mobile Number or Email
              </label>
              <div className="mt-1 flex gap-2">
                {!phone.includes("@") && (
                  <select
                    aria-label="Country Code"
                    value={countryCode}
                    onChange={(e) => setCountryCode(e.target.value)}
                    className="input-premium !w-28 shrink-0 font-semibold"
                  >
                    {COUNTRY_CODES.map((c) => (
                      <option key={c.code} value={c.code}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                )}
                <div className="relative flex-1">
                  <Smartphone className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                  <input
                    id="login-phone"
                    required
                    type="text"
                    autoComplete="username"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="9876543210 or you@example.com"
                    className="input-premium pl-10"
                  />
                </div>
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label htmlFor="login-password" className="text-xs font-bold text-slate-700">
                  Password
                </label>
                <Link
                  href="/forgot-password"
                  data-testid="forgot-password-link"
                  className="text-xs font-bold text-blue-600 hover:underline"
                >
                  Forgot Password?
                </Link>
              </div>
              <div className="relative mt-1">
                <Lock className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                <input
                  id="login-password"
                  required
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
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

            <button type="submit" disabled={busy} className="btn-gradient-primary w-full py-3 font-extrabold">
              <LogIn className="h-4 w-4" /> {busy ? "Signing In..." : "LOGIN"}
            </button>
          </form>

          <div className="mt-6 space-y-2 text-center text-sm text-slate-600">
            <p>
              New to {config.brand_name}?{" "}
              <Link href={`/register${nextUrl !== "/dashboard" ? `?next=${encodeURIComponent(nextUrl)}` : ""}`} className="font-bold text-blue-600 hover:underline">
                Create an Account
              </Link>
            </p>
            <p className="text-xs text-slate-500">
              By signing in, you agree to our{" "}
              <Link href="/terms-and-conditions" className="font-semibold underline hover:text-blue-600">
                Terms and Conditions
              </Link>
              .
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="p-16 text-center text-sm text-slate-500">Loading sign in...</div>}>
      <LoginInner />
    </Suspense>
  );
}
