"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  UserPlus,
  CheckCircle2,
  Smartphone,
  ShieldCheck,
  RefreshCw,
  Edit3,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth, RegisterChallenge } from "@/context/AuthContext";
import { useSiteConfig } from "@/context/SiteConfigContext";
import OtpInput from "@/components/OtpInput";

const COUNTRY_CODES = [
  { code: "+91", label: "IN (+91)" },
  { code: "+1", label: "US (+1)" },
  { code: "+44", label: "UK (+44)" },
  { code: "+971", label: "UAE (+971)" },
  { code: "+65", label: "SG (+65)" },
];

function RegisterForm() {
  const { register } = useAuth();
  const { config } = useSiteConfig();
  const router = useRouter();
  const params = useSearchParams();
  const nextUrl = params.get("next") || "/dashboard";

  const [form, setForm] = useState({
    full_name: "",
    phone: "",
    country_code: "+91",
    password: "",
    confirm_password: "",
    role: params.get("role") || "buyer",
  });
  const [termsAccepted, setTermsAccepted] = useState(false);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [busy, setBusy] = useState(false);

  // Step 2: Mobile OTP verification state
  const [challenge, setChallenge] = useState<RegisterChallenge | null>(null);
  const [mobileOtp, setMobileOtp] = useState("");
  const [mobileVerified, setMobileVerified] = useState(false);
  const [mobileCooldown, setMobileCooldown] = useState(0);
  const [verifyingMobile, setVerifyingMobile] = useState(false);

  // Change mobile inline editor (allowed before verification)
  const [editingMobile, setEditingMobile] = useState(false);
  const [newMobile, setNewMobile] = useState("");

  useEffect(() => {
    if (mobileCooldown <= 0) return;
    const t = setInterval(() => setMobileCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => clearInterval(t);
  }, [mobileCooldown]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSuccessMsg("");
    const cleanPhone = form.phone.trim();
    const phoneDigits = cleanPhone.replace(/\D/g, "");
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
      setError(
        "Password must be at least 8 characters and include uppercase, lowercase, number, and special character."
      );
      return;
    }
    if (form.password !== form.confirm_password) {
      setError("Password and Confirm Password do not match.");
      return;
    }
    if (!termsAccepted) {
      setError("Please agree to the Terms and Conditions and Privacy Policy before registering.");
      return;
    }
    setBusy(true);
    try {
      const res = await register({
        full_name: form.full_name.trim(),
        phone: cleanPhone,
        country_code: form.country_code,
        password: form.password,
        confirm_password: form.confirm_password,
        role: form.role,
        terms_accepted: true,
        terms_version: config.terms_version || "2026.1",
      });
      if (res.otp_required === false || res.account_activated) {
        setSuccessMsg(res.message || "Congratulations! Your account has been created successfully. Redirecting to login...");
        setTimeout(() => {
          router.push(`/login${nextUrl !== "/dashboard" ? `?next=${encodeURIComponent(nextUrl)}` : ""}`);
        }, 1200);
        return;
      }
      setChallenge(res);
      setMobileVerified(res.mobile_verified);
      setMobileCooldown(res.cooldown_seconds || 60);
      setSuccessMsg("OTP sent successfully to your mobile number.");
    } catch (err: any) {
      setError(err.message || "Registration failed");
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyMobile = async () => {
    if (!challenge || mobileOtp.length !== 6) {
      setError("Please enter the 6-digit mobile OTP.");
      return;
    }
    setError("");
    setSuccessMsg("");
    setVerifyingMobile(true);
    try {
      const res = await apiFetch("/auth/register/verify-mobile", {
        method: "POST",
        body: JSON.stringify({
          registration_token: challenge.registration_token,
          otp_code: mobileOtp,
        }),
      });
      setMobileVerified(true);
      setSuccessMsg(res.message || "Congratulations! Your account has been successfully verified and created.");
      if (res.account_activated) {
        setTimeout(() => {
          router.push(`/login${nextUrl !== "/dashboard" ? `?next=${encodeURIComponent(nextUrl)}` : ""}`);
        }, 1600);
      }
    } catch (err: any) {
      setError(err.message || "Invalid mobile OTP.");
    } finally {
      setVerifyingMobile(false);
    }
  };

  const handleResend = async () => {
    if (!challenge) return;
    setError("");
    setSuccessMsg("");
    try {
      const res = await apiFetch("/auth/register/resend-otp", {
        method: "POST",
        body: JSON.stringify({
          registration_token: challenge.registration_token,
          channel: "sms",
        }),
      });
      setMobileCooldown(res.cooldown_seconds || 60);
      setSuccessMsg(res.message || "OTP sent successfully.");
    } catch (err: any) {
      setError(err.message || "Could not resend OTP.");
    }
  };

  const handleUpdateMobile = async () => {
    if (!challenge) return;
    setError("");
    setSuccessMsg("");
    try {
      const res = await apiFetch("/auth/register/update-contact", {
        method: "POST",
        body: JSON.stringify({
          registration_token: challenge.registration_token,
          phone: newMobile.trim(),
          country_code: form.country_code,
        }),
      });
      setChallenge((prev) =>
        prev
          ? {
              ...prev,
              masked_mobile: res.masked_mobile,
            }
          : prev
      );
      setEditingMobile(false);
      setMobileOtp("");
      setMobileCooldown(60);
      setSuccessMsg(res.message || "Mobile updated and fresh OTP sent.");
    } catch (err: any) {
      setError(err.message || "Failed to update mobile number.");
    }
  };

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-12 transition-colors duration-300">
      <div className="mx-auto max-w-lg px-4">
        <div className="card-premium p-6 sm:p-8">
          <span className="inline-flex items-center rounded-xl bg-white/95 px-3 py-1.5 shadow-sm">
            <img src="/logo.png" alt={config.brand_name} className="h-11 w-auto" />
          </span>

          {!challenge ? (
            <>
              <h1 className="mt-5 text-2xl font-extrabold" style={{ color: "var(--color-text)" }}>
                Create Your {config.brand_name} Account
              </h1>
              <p className="mt-1 text-sm" style={{ color: "var(--color-text-muted)" }}>
                Register using your mobile number and password to list or find properties with 0% brokerage.
              </p>

              <form onSubmit={handleSubmit} className="mt-6 space-y-4">
                <div>
                  <label className="text-xs font-bold" style={{ color: "var(--color-text)" }}>
                    Account Role
                  </label>
                  <select
                    value={form.role}
                    onChange={(e) => setForm({ ...form, role: e.target.value })}
                    className="input-premium mt-1"
                  >
                    <option value="buyer">Buyer — Search, Shortlist &amp; Save Homes</option>
                    <option value="owner">Property Owner / Seller — List &amp; Sell/Rent</option>
                    <option value="agent">Real Estate Agent — CRM, Listings &amp; Commissions</option>
                    <option value="builder">Builder / Developer — Manage Projects</option>
                    <option value="tenant">Tenant — Rent &amp; Maintenance Portal</option>
                  </select>
                </div>

                <div>
                  <label className="text-xs font-bold" style={{ color: "var(--color-text)" }}>
                    Full Name *
                  </label>
                  <input
                    required
                    value={form.full_name}
                    onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                    placeholder="e.g. Aarav Sharma"
                    className="input-premium mt-1"
                  />
                </div>

                <div>
                  <label className="text-xs font-bold" style={{ color: "var(--color-text)" }}>
                    Mobile Number *
                  </label>
                  <div className="mt-1 flex gap-2">
                    <select
                      aria-label="Country Code"
                      value={form.country_code}
                      onChange={(e) => setForm({ ...form, country_code: e.target.value })}
                      className="input-premium !w-28 shrink-0 font-semibold"
                    >
                      {COUNTRY_CODES.map((c) => (
                        <option key={c.code} value={c.code}>
                          {c.label}
                        </option>
                      ))}
                    </select>
                    <input
                      required
                      type="tel"
                      value={form.phone}
                      onChange={(e) => setForm({ ...form, phone: e.target.value })}
                      placeholder="9876543210"
                      className="input-premium flex-1"
                    />
                  </div>
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="text-xs font-bold" style={{ color: "var(--color-text)" }}>
                      Password *
                    </label>
                    <input
                      required
                      minLength={8}
                      type="password"
                      value={form.password}
                      onChange={(e) => setForm({ ...form, password: e.target.value })}
                      placeholder="Min 8 chars, strong"
                      className="input-premium mt-1"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-bold" style={{ color: "var(--color-text)" }}>
                      Confirm Password *
                    </label>
                    <input
                      required
                      minLength={8}
                      type="password"
                      value={form.confirm_password}
                      onChange={(e) => setForm({ ...form, confirm_password: e.target.value })}
                      placeholder="Re-enter password"
                      className="input-premium mt-1"
                    />
                  </div>
                </div>

                <label
                  className="flex items-start gap-2.5 rounded-xl border p-3 text-xs cursor-pointer"
                  style={{ borderColor: "var(--color-border)" }}
                >
                  <input
                    type="checkbox"
                    checked={termsAccepted}
                    onChange={(e) => setTermsAccepted(e.target.checked)}
                    data-testid="terms-checkbox"
                    className="mt-0.5 h-4 w-4 rounded"
                  />
                  <span className="leading-relaxed" style={{ color: "var(--color-text-muted)" }}>
                    I agree to the{" "}
                    <Link href="/terms-and-conditions" target="_blank" className="font-bold underline" style={{ color: "var(--color-primary)" }}>
                      Terms and Conditions
                    </Link>{" "}
                    and Privacy Policy.
                  </span>
                </label>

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

                {successMsg && (
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-3 text-xs font-semibold text-emerald-800">
                    {successMsg}
                  </div>
                )}

                <button type="submit" disabled={busy} className="btn-gradient-primary w-full py-3">
                  <UserPlus className="h-4 w-4" /> {busy ? "Creating Account..." : "Create Free Account"}
                </button>
              </form>

              <p className="mt-6 text-center text-sm" style={{ color: "var(--color-text-muted)" }}>
                Already have an account?{" "}
                <Link
                  href={`/login${nextUrl !== "/dashboard" ? `?next=${encodeURIComponent(nextUrl)}` : ""}`}
                  className="font-bold underline"
                  style={{ color: "var(--color-primary)" }}
                >
                  Sign In
                </Link>
              </p>
            </>
          ) : (
            <div className="mt-5 space-y-5">
              <div>
                <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 px-3 py-1 text-[11px] font-extrabold text-white">
                  <ShieldCheck className="h-3.5 w-3.5" /> Mandatory Mobile OTP Verification
                </span>
                <h1 className="mt-3 text-2xl font-extrabold" style={{ color: "var(--color-text)" }}>
                  Verify Your Mobile Number
                </h1>
                <p className="mt-1 text-xs" style={{ color: "var(--color-text-muted)" }}>
                  Enter the 6-digit OTP sent to your mobile number. OTP expires in 5 minutes.
                </p>
              </div>

              {successMsg && (
                <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-semibold text-emerald-800">
                  {successMsg}
                </div>
              )}
              {error && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-semibold text-rose-700">
                  {error}
                </div>
              )}

              <div
                className="rounded-2xl border p-4 space-y-3"
                style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Smartphone className="h-4 w-4" style={{ color: "var(--color-primary)" }} />
                    <div>
                      <p className="text-xs font-extrabold">Mobile Verification</p>
                      <p className="text-[11px]" style={{ color: "var(--color-text-muted)" }}>
                        {challenge.masked_mobile}
                      </p>
                    </div>
                  </div>
                  {mobileVerified ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600 px-2.5 py-0.5 text-[11px] font-bold text-white">
                      <CheckCircle2 className="h-3 w-3" /> Verified
                    </span>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setEditingMobile((v) => !v)}
                      className="inline-flex items-center gap-1 text-[11px] font-bold underline"
                      style={{ color: "var(--color-primary)" }}
                    >
                      <Edit3 className="h-3 w-3" /> Change Mobile
                    </button>
                  )}
                </div>

                {editingMobile && !mobileVerified && (
                  <div className="flex gap-2">
                    <input
                      type="tel"
                      value={newMobile}
                      onChange={(e) => setNewMobile(e.target.value)}
                      placeholder="New mobile number"
                      className="input-premium flex-1 !py-1.5 text-xs"
                    />
                    <button
                      type="button"
                      onClick={handleUpdateMobile}
                      className="btn-gradient-primary !px-3 !py-1.5 text-xs"
                    >
                      Update
                    </button>
                  </div>
                )}

                {!mobileVerified && (
                  <>
                    <OtpInput
                      value={mobileOtp}
                      onChange={setMobileOtp}
                      label="Mobile OTP"
                      idPrefix="reg-mobile-otp"
                    />
                    <div className="flex items-center justify-between gap-2">
                      <button
                        type="button"
                        disabled={mobileCooldown > 0}
                        onClick={handleResend}
                        className="inline-flex items-center gap-1 text-xs font-bold disabled:opacity-50"
                        style={{ color: "var(--color-primary)" }}
                      >
                        <RefreshCw className="h-3.5 w-3.5" />
                        {mobileCooldown > 0 ? `Resend in ${mobileCooldown}s` : "Resend Mobile OTP"}
                      </button>
                      <button
                        type="button"
                        disabled={verifyingMobile || mobileOtp.length !== 6}
                        onClick={handleVerifyMobile}
                        className="btn-gradient-emerald !px-4 !py-2 text-xs font-extrabold disabled:opacity-50"
                      >
                        {verifyingMobile ? "Verifying..." : "Verify & Create Account"}
                      </button>
                    </div>
                  </>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default function RegisterPage() {
  return (
    <Suspense fallback={<div className="p-16 text-center text-sm text-slate-500">Loading registration...</div>}>
      <RegisterForm />
    </Suspense>
  );
}
