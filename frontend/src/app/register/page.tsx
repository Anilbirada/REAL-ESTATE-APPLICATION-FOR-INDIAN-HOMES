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
  ArrowLeft,
} from "lucide-react";
import { useAuth, OtpOnlySendResponse } from "@/context/AuthContext";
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
  const { sendOtpOnly, verifyOtpOnly } = useAuth();
  const { config } = useSiteConfig();
  const router = useRouter();
  const params = useSearchParams();
  const nextUrl = params.get("next") || "/dashboard";

  const [form, setForm] = useState({
    full_name: "",
    phone: "",
    country_code: "+91",
    role: params.get("role") || "buyer",
  });
  const [termsAccepted, setTermsAccepted] = useState(false);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const [otpState, setOtpState] = useState<OtpOnlySendResponse | null>(null);
  const [otpCode, setOtpCode] = useState("");
  const [cooldown, setCooldown] = useState(0);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setInterval(() => setCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => clearInterval(t);
  }, [cooldown]);

  const handleSendOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSuccessMsg("");
    if (form.full_name.trim().length < 2) {
      setError("Please enter your full name.");
      return;
    }
    const cleaned = form.phone.trim().replace(/\s+/g, "");
    const digits = cleaned.replace(/\D/g, "");
    if (form.country_code === "+91" && digits.length !== 10) {
      setError("Please enter a valid 10-digit Indian mobile number.");
      return;
    }
    if (digits.length < 8) {
      setError("Please enter a valid mobile number.");
      return;
    }
    if (!termsAccepted) {
      setError("Please agree to the Terms and Conditions and Privacy Policy before registering.");
      return;
    }
    setBusy(true);
    try {
      const res = await sendOtpOnly(cleaned, form.country_code);
      setOtpState(res);
      setOtpCode("");
      setCooldown(res.cooldown_seconds || 60);
      setSuccessMsg(
        res.is_existing_user
          ? "This mobile number is already registered. Enter the OTP to sign in to your existing account."
          : res.message || "OTP sent successfully to your mobile number."
      );
    } catch (err: any) {
      setError(err.message || "Unable to send OTP right now. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!otpState) return;
    setError("");
    setSuccessMsg("");
    if (otpCode.trim().length !== 6) {
      setError("Please enter the 6-digit OTP sent to your mobile number.");
      return;
    }
    setBusy(true);
    try {
      await verifyOtpOnly({
        phone: form.phone.trim().replace(/\s+/g, ""),
        country_code: form.country_code,
        otp_code: otpCode.trim(),
        full_name: form.full_name.trim(),
        role: form.role,
        terms_accepted: true,
        terms_version: config.terms_version || "2026.1",
      });
      setSuccessMsg(
        otpState.is_existing_user
          ? "Signed in to your existing account! Redirecting..."
          : "Congratulations! Your account has been verified and created."
      );
      setTimeout(() => {
        router.push(nextUrl);
      }, 600);
    } catch (err: any) {
      setError(err.message || "Invalid or expired OTP. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const handleResend = async () => {
    if (cooldown > 0 || busy) return;
    setError("");
    setSuccessMsg("");
    setBusy(true);
    try {
      const res = await sendOtpOnly(form.phone.trim().replace(/\s+/g, ""), form.country_code);
      setOtpState(res);
      setOtpCode("");
      setCooldown(res.cooldown_seconds || 60);
      setSuccessMsg("A new 6-digit OTP has been sent to your mobile number.");
    } catch (err: any) {
      setError(err.message || "Could not resend OTP.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-10 sm:py-14 transition-colors duration-300">
      <div className="mx-auto max-w-lg px-4">
        <div className="card-premium p-6 sm:p-8">
          <div className="flex items-center justify-between gap-3">
            <span className="inline-flex items-center rounded-xl bg-white/95 px-3 py-1.5 shadow-sm">
              <img src="/logo.png" alt={config.brand_name} className="h-11 w-auto" />
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600/10 px-2.5 py-1 text-[11px] font-bold text-emerald-700">
              <ShieldCheck className="h-3.5 w-3.5" /> Mobile OTP
            </span>
          </div>

          {!otpState ? (
            <>
              <h1 className="mt-5 text-2xl font-extrabold" style={{ color: "var(--color-text)" }}>
                Create Your {config.brand_name} Account
              </h1>
              <p className="mt-1 text-sm" style={{ color: "var(--color-text-muted)" }}>
                Register quickly with your mobile number and a 6-digit OTP — 0% brokerage.
              </p>

              <form onSubmit={handleSendOtp} className="mt-6 space-y-4">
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
                    <option value="owner">Property Owner / Seller — Post Property Free</option>
                    <option value="agent">Real Estate Agent — CRM &amp; Listings</option>
                    <option value="builder">Builder / Developer — Manage Projects</option>
                    <option value="tenant">Tenant — Rent Portal</option>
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
                    <div className="relative flex-1">
                      <Smartphone className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                      <input
                        required
                        type="tel"
                        inputMode="numeric"
                        maxLength={15}
                        value={form.phone}
                        onChange={(e) =>
                          setForm({ ...form, phone: e.target.value.replace(/[^\d\s-]/g, "") })
                        }
                        placeholder="9876543210"
                        className="input-premium pl-10"
                      />
                    </div>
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
                    <Link
                      href="/terms-and-conditions"
                      target="_blank"
                      className="font-bold underline"
                      style={{ color: "var(--color-primary)" }}
                    >
                      Terms and Conditions
                    </Link>{" "}
                    and Privacy Policy.
                  </span>
                </label>

                {error && (
                  <div
                    role="alert"
                    className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-xs font-semibold text-rose-700"
                  >
                    {error}
                  </div>
                )}

                <button type="submit" disabled={busy} className="btn-gradient-primary w-full py-3 font-extrabold">
                  <UserPlus className="h-4 w-4" /> {busy ? "Sending OTP..." : "Send OTP"}
                </button>
              </form>

              <p className="mt-6 text-center text-sm" style={{ color: "var(--color-text-muted)" }}>
                Already have an account?{" "}
                <Link
                  href={`/login${nextUrl !== "/dashboard" ? `?next=${encodeURIComponent(nextUrl)}` : ""}`}
                  className="font-bold underline"
                  style={{ color: "var(--color-primary)" }}
                >
                  Sign In with OTP
                </Link>
              </p>
            </>
          ) : (
            <form onSubmit={handleVerifyOtp} className="mt-5 space-y-5">
              <div>
                <h1 className="text-2xl font-extrabold" style={{ color: "var(--color-text)" }}>
                  Verify Your Mobile Number
                </h1>
                <p className="mt-1 text-xs" style={{ color: "var(--color-text-muted)" }}>
                  Enter the 6-digit OTP sent to{" "}
                  <span className="font-bold" style={{ color: "var(--color-text)" }}>
                    {otpState.masked_mobile}
                  </span>
                  . OTP expires in 5 minutes.
                </p>
              </div>

              {successMsg && (
                <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-semibold text-emerald-800">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  <span>{successMsg}</span>
                </div>
              )}

              {error && (
                <div
                  role="alert"
                  className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-semibold text-rose-700"
                >
                  {error}
                </div>
              )}

              <div>
                <label className="mb-2 block text-xs font-bold" style={{ color: "var(--color-text)" }}>
                  Enter 6-Digit OTP
                </label>
                <OtpInput value={otpCode} onChange={setOtpCode} disabled={busy} />
              </div>

              <button
                type="submit"
                disabled={busy || otpCode.length !== 6}
                className="btn-gradient-primary w-full py-3 font-extrabold"
              >
                <ShieldCheck className="h-4 w-4" />{" "}
                {busy
                  ? "Verifying..."
                  : otpState.is_existing_user
                  ? "Verify & Sign In"
                  : "Verify & Create Account"}
              </button>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
                <button
                  type="button"
                  onClick={() => {
                    setOtpState(null);
                    setOtpCode("");
                    setError("");
                    setSuccessMsg("");
                  }}
                  className="inline-flex items-center gap-1 font-semibold hover:underline"
                  style={{ color: "var(--color-text-muted)" }}
                >
                  <ArrowLeft className="h-3.5 w-3.5" /> Change Mobile Number
                </button>

                <button
                  type="button"
                  disabled={cooldown > 0 || busy}
                  onClick={handleResend}
                  className="inline-flex items-center gap-1 font-bold disabled:opacity-50"
                  style={{ color: "var(--color-primary)" }}
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  {cooldown > 0 ? `Resend OTP in ${cooldown}s` : "Resend OTP"}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}

export default function RegisterPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-[var(--color-surface)]" />}>
      <RegisterForm />
    </Suspense>
  );
}
