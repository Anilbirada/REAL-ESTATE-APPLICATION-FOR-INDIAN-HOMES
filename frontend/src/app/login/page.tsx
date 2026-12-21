"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Smartphone,
  ShieldCheck,
  RefreshCw,
  ArrowLeft,
  CheckCircle2,
  UserCheck,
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

function LoginInner() {
  const { sendOtpOnly, verifyOtpOnly } = useAuth();
  const { config } = useSiteConfig();
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextUrl = searchParams.get("next") || "/dashboard";

  const [countryCode, setCountryCode] = useState("+91");
  const [phone, setPhone] = useState("");
  const [otpState, setOtpState] = useState<OtpOnlySendResponse | null>(null);
  const [otpCode, setOtpCode] = useState("");
  const [cooldown, setCooldown] = useState(0);

  // Onboarding fields shown only if mobile number is new (not yet registered)
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState("buyer");
  const [termsAccepted, setTermsAccepted] = useState(false);

  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setInterval(() => setCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => clearInterval(t);
  }, [cooldown]);

  const handleSendOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSuccessMsg("");
    const cleaned = phone.trim().replace(/\s+/g, "");
    const digits = cleaned.replace(/\D/g, "");
    if (countryCode === "+91" && digits.length !== 10) {
      setError("Please enter a valid 10-digit Indian mobile number.");
      return;
    }
    if (digits.length < 8) {
      setError("Please enter a valid mobile number.");
      return;
    }
    setBusy(true);
    try {
      const res = await sendOtpOnly(cleaned, countryCode);
      setOtpState(res);
      setOtpCode("");
      setCooldown(res.cooldown_seconds || 60);
      setSuccessMsg(res.message || "OTP sent successfully to your mobile number.");
    } catch (err: any) {
      setError(err.message || "Unable to send OTP right now. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const handleResendOtp = async () => {
    if (cooldown > 0 || busy) return;
    setError("");
    setSuccessMsg("");
    setBusy(true);
    try {
      const res = await sendOtpOnly(phone.trim().replace(/\s+/g, ""), countryCode);
      setOtpState(res);
      setOtpCode("");
      setCooldown(res.cooldown_seconds || 60);
      setSuccessMsg("A new 6-digit OTP has been sent to your mobile number.");
    } catch (err: any) {
      setError(err.message || "Could not resend OTP. Please try again.");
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
    if (!otpState.is_existing_user) {
      if (fullName.trim().length < 2) {
        setError("Please enter your full name to create your account.");
        return;
      }
      if (!termsAccepted) {
        setError("Please accept the Terms and Conditions and Privacy Policy.");
        return;
      }
    }
    setBusy(true);
    try {
      await verifyOtpOnly({
        phone: phone.trim().replace(/\s+/g, ""),
        country_code: countryCode,
        otp_code: otpCode.trim(),
        full_name: otpState.is_existing_user ? undefined : fullName.trim(),
        role: otpState.is_existing_user ? undefined : role,
        terms_accepted: otpState.is_existing_user ? undefined : termsAccepted,
        terms_version: config.terms_version || "2026.1",
      });
      setSuccessMsg(
        otpState.is_existing_user
          ? "Login successful. Welcome to Indian Homes Properties!"
          : "Account created & verified! Redirecting to your dashboard..."
      );
      setTimeout(() => {
        router.push(nextUrl);
      }, 500);
    } catch (err: any) {
      setError(err.message || "Invalid or expired OTP. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-10 sm:py-16 transition-colors duration-300">
      <div className="mx-auto max-w-md px-4 sm:px-6">
        <div className="card-premium p-6 sm:p-8">
          <div className="flex items-center justify-between gap-3">
            <span className="inline-flex items-center rounded-xl bg-white/95 px-3 py-1.5 shadow-sm">
              <img src="/logo.png" alt={config.brand_name} className="h-11 w-auto" />
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600/10 px-2.5 py-1 text-[11px] font-bold text-emerald-700">
              <ShieldCheck className="h-3.5 w-3.5" /> OTP Secured
            </span>
          </div>

          {!otpState ? (
            <>
              <h1 className="mt-5 text-2xl font-extrabold" style={{ color: "var(--color-text)" }}>
                Sign in with Mobile OTP
              </h1>
              <p className="mt-1.5 text-sm" style={{ color: "var(--color-text-muted)" }}>
                Enter your mobile number to receive a secure 6-digit OTP. No password required.
              </p>

              <form onSubmit={handleSendOtp} className="mt-6 space-y-4">
                <div>
                  <label htmlFor="login-mobile" className="text-xs font-bold" style={{ color: "var(--color-text)" }}>
                    Mobile Number
                  </label>
                  <div className="mt-1.5 flex gap-2">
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
                    <div className="relative flex-1">
                      <Smartphone className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                      <input
                        id="login-mobile"
                        required
                        type="tel"
                        inputMode="numeric"
                        autoComplete="tel-national"
                        maxLength={15}
                        value={phone}
                        onChange={(e) => setPhone(e.target.value.replace(/[^\d\s-]/g, ""))}
                        placeholder="9876543210"
                        className="input-premium pl-10"
                      />
                    </div>
                  </div>
                </div>

                {error && (
                  <div
                    role="alert"
                    className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-semibold text-rose-700"
                  >
                    {error}
                  </div>
                )}

                <button
                  type="submit"
                  disabled={busy}
                  data-testid="send-otp-btn"
                  className="btn-gradient-primary w-full py-3 font-extrabold"
                >
                  <Smartphone className="h-4 w-4" /> {busy ? "Sending OTP..." : "Send OTP"}
                </button>
              </form>

              <div className="mt-6 space-y-2 text-center text-sm" style={{ color: "var(--color-text-muted)" }}>
                <p>
                  New to {config.brand_name}?{" "}
                  <Link
                    href={`/register${nextUrl !== "/dashboard" ? `?next=${encodeURIComponent(nextUrl)}` : ""}`}
                    className="font-bold underline"
                    style={{ color: "var(--color-primary)" }}
                  >
                    Create Free Account
                  </Link>
                </p>
                <p className="text-xs">
                  By continuing, you agree to our{" "}
                  <Link href="/terms-and-conditions" className="font-semibold underline">
                    Terms and Conditions
                  </Link>
                  .
                </p>
              </div>
            </>
          ) : (
            <form onSubmit={handleVerifyOtp} className="mt-5 space-y-5">
              <div>
                <h1 className="text-2xl font-extrabold" style={{ color: "var(--color-text)" }}>
                  Verify 6-Digit OTP
                </h1>
                <p className="mt-1 text-xs" style={{ color: "var(--color-text-muted)" }}>
                  Enter the OTP sent to{" "}
                  <span className="font-bold" style={{ color: "var(--color-text)" }}>
                    {otpState.masked_mobile}
                  </span>
                  . Code expires in 5 minutes.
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

              {!otpState.is_existing_user && (
                <div
                  className="space-y-3 rounded-xl border p-4"
                  style={{ borderColor: "var(--color-border)", background: "var(--color-surface)" }}
                >
                  <p className="text-xs font-bold" style={{ color: "var(--color-text)" }}>
                    New mobile number — complete your profile:
                  </p>
                  <div>
                    <label htmlFor="otp-fullname" className="text-xs font-bold" style={{ color: "var(--color-text)" }}>
                      Full Name *
                    </label>
                    <input
                      id="otp-fullname"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="e.g. Aarav Sharma"
                      className="input-premium mt-1"
                    />
                  </div>
                  <div>
                    <label htmlFor="otp-role" className="text-xs font-bold" style={{ color: "var(--color-text)" }}>
                      Account Role
                    </label>
                    <select
                      id="otp-role"
                      value={role}
                      onChange={(e) => setRole(e.target.value)}
                      className="input-premium mt-1"
                    >
                      <option value="buyer">Buyer — Search &amp; Shortlist Homes</option>
                      <option value="owner">Property Owner — Post Property Free</option>
                      <option value="agent">Real Estate Agent</option>
                      <option value="builder">Builder / Developer</option>
                      <option value="tenant">Tenant</option>
                    </select>
                  </div>
                  <label className="flex items-start gap-2 text-xs cursor-pointer">
                    <input
                      type="checkbox"
                      checked={termsAccepted}
                      onChange={(e) => setTermsAccepted(e.target.checked)}
                      className="mt-0.5 h-4 w-4 rounded"
                    />
                    <span style={{ color: "var(--color-text-muted)" }}>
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
                </div>
              )}

              <button
                type="submit"
                disabled={busy || otpCode.length !== 6}
                data-testid="verify-otp-btn"
                className="btn-gradient-primary w-full py-3 font-extrabold"
              >
                <UserCheck className="h-4 w-4" />{" "}
                {busy
                  ? "Verifying OTP..."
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
                  onClick={handleResendOtp}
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

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-[var(--color-surface)]" />}>
      <LoginInner />
    </Suspense>
  );
}
