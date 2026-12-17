"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, Eye, EyeOff, KeyRound, Mail, RefreshCw, Smartphone } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useSiteConfig } from "@/context/SiteConfigContext";

const COUNTRY_CODES = [
  { code: "+91", label: "IN (+91)" },
  { code: "+1", label: "US (+1)" },
  { code: "+44", label: "UK (+44)" },
  { code: "+971", label: "UAE (+971)" },
  { code: "+65", label: "SG (+65)" },
];

export default function ForgotPasswordPage() {
  const { config } = useSiteConfig();

  const [step, setStep] = useState<1 | 2 | 3 | 4>(1);
  const [channel, setChannel] = useState<"email" | "sms">("email");
  const [identifier, setIdentifier] = useState("");
  const [countryCode, setCountryCode] = useState("+91");
  const [otpCode, setOtpCode] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showNewPw, setShowNewPw] = useState(false);
  const [showConfirmPw, setShowConfirmPw] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [methods, setMethods] = useState<{ email_enabled: boolean; sms_enabled: boolean }>({
    email_enabled: true,
    sms_enabled: true,
  });

  useEffect(() => {
    apiFetch("/auth/forgot-password/methods")
      .then((res) => {
        if (res && typeof res.email_enabled === "boolean") {
          setMethods(res);
          if (!res.email_enabled && res.sms_enabled) setChannel("sms");
        }
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setInterval(() => setCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => clearInterval(t);
  }, [cooldown]);

  const handleSendOtp = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setError("");
    setMessage("");
    const clean = identifier.trim();
    if (!clean) {
      setError(channel === "email" ? "Please enter your registered email address." : "Please enter your registered mobile number.");
      return;
    }
    setBusy(true);
    try {
      const res = await apiFetch("/auth/forgot-password/send-otp", {
        method: "POST",
        body: JSON.stringify({
          identifier: clean,
          channel,
          country_code: countryCode,
        }),
      });
      setMessage(res.message || "OTP sent successfully.");
      setCooldown(res.cooldown_seconds || 60);
      setStep(2);
    } catch (err: any) {
      setError(err.message || "Unable to send recovery OTP.");
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    setBusy(true);
    try {
      const res = await apiFetch("/auth/forgot-password/verify-otp", {
        method: "POST",
        body: JSON.stringify({
          identifier: identifier.trim(),
          channel,
          country_code: countryCode,
          otp_code: otpCode.trim(),
        }),
      });
      setResetToken(res.reset_token);
      setMessage("OTP verified. Please set your new password.");
      setStep(3);
    } catch (err: any) {
      setError(err.message || "Invalid OTP. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const handleResetPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (
      newPassword.length < 8 ||
      !/[A-Z]/.test(newPassword) ||
      !/[a-z]/.test(newPassword) ||
      !/\d/.test(newPassword) ||
      !/[^A-Za-z0-9]/.test(newPassword)
    ) {
      setError("Password must be at least 8 characters with uppercase, lowercase, number, and special character.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      const res = await apiFetch("/auth/forgot-password/reset-password", {
        method: "POST",
        body: JSON.stringify({
          reset_token: resetToken,
          new_password: newPassword,
          confirm_password: confirmPassword,
        }),
      });
      setMessage(res.message || "Your password has been reset successfully. Please log in using your new password.");
      setStep(4);
    } catch (err: any) {
      setError(err.message || "Password reset failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-12 sm:py-16 transition-colors duration-300">
      <div className="mx-auto max-w-md px-4 sm:px-6">
        <div className="card-premium p-6 sm:p-8">
          <Link href="/login" className="inline-flex items-center gap-1.5 text-xs font-bold text-blue-600 hover:underline">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Login
          </Link>

          <div className="mt-4 flex items-center gap-2.5">
            <KeyRound className="h-6 w-6" style={{ color: "var(--color-accent)" }} />
            <h1 className="text-2xl font-extrabold text-slate-900">Account Recovery</h1>
          </div>
          <p className="mt-1 text-xs text-slate-600">
            Recover your {config.brand_name} account using your registered email or mobile number.
          </p>

          {step === 1 && (
            <form onSubmit={handleSendOtp} className="mt-6 space-y-4">
              <div>
                <label className="text-xs font-bold text-slate-700">Recovery Method</label>
                <div className="mt-1.5 grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setChannel("email");
                      setIdentifier("");
                      setError("");
                    }}
                    className={`flex items-center justify-center gap-2 rounded-xl border px-3 py-2.5 text-xs font-bold transition ${
                      channel === "email"
                        ? "border-blue-600 bg-blue-50 text-blue-700"
                        : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    <Mail className="h-4 w-4" /> Email OTP
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setChannel("sms");
                      setIdentifier("");
                      setError("");
                    }}
                    className={`flex items-center justify-center gap-2 rounded-xl border px-3 py-2.5 text-xs font-bold transition ${
                      channel === "sms"
                        ? "border-blue-600 bg-blue-50 text-blue-700"
                        : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    <Smartphone className="h-4 w-4" /> SMS OTP
                  </button>
                </div>
                {((channel === "email" && !methods.email_enabled) || (channel === "sms" && !methods.sms_enabled)) && (
                  <p className="mt-1.5 text-[11px] font-medium text-amber-700">
                    {channel === "email" ? "Email SMTP" : "SMS gateway"} delivery is not configured in this environment.
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="recovery-identifier" className="text-xs font-bold text-slate-700">
                  {channel === "email" ? "Registered Email Address" : "Registered Mobile Number"}
                </label>
                <div className="mt-1 flex gap-2">
                  {channel === "sms" && (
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
                  <input
                    id="recovery-identifier"
                    required
                    type={channel === "email" ? "email" : "tel"}
                    value={identifier}
                    onChange={(e) => setIdentifier(e.target.value)}
                    placeholder={channel === "email" ? "you@example.com" : "9876543210"}
                    className="input-premium flex-1"
                  />
                </div>
              </div>

              {error && <p className="rounded-xl bg-rose-50 px-3.5 py-2.5 text-xs font-semibold text-rose-600">{error}</p>}

              <button type="submit" disabled={busy} className="btn-gradient-primary w-full py-3 font-extrabold">
                {busy ? "Sending OTP..." : "Send Recovery OTP"}
              </button>
            </form>
          )}

          {step === 2 && (
            <form onSubmit={handleVerifyOtp} className="mt-6 space-y-4">
              {message && <p className="rounded-xl bg-emerald-50 px-3.5 py-2.5 text-xs font-semibold text-emerald-700">{message}</p>}
              <div>
                <label htmlFor="recovery-otp" className="text-xs font-bold text-slate-700">
                  Enter 6-Digit OTP (valid for 5 minutes)
                </label>
                <input
                  id="recovery-otp"
                  required
                  inputMode="numeric"
                  maxLength={6}
                  value={otpCode}
                  onChange={(e) => setOtpCode(e.target.value)}
                  placeholder="6-digit OTP"
                  className="input-premium mt-1 font-mono tracking-widest"
                />
              </div>

              {error && <p className="rounded-xl bg-rose-50 px-3.5 py-2.5 text-xs font-semibold text-rose-600">{error}</p>}

              <div className="flex items-center justify-between gap-2">
                <button
                  type="button"
                  disabled={cooldown > 0 || busy}
                  onClick={() => handleSendOtp()}
                  className="inline-flex items-center gap-1.5 text-xs font-bold text-blue-600 disabled:opacity-50"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  {cooldown > 0 ? `Resend OTP in ${cooldown}s` : "Resend OTP"}
                </button>
                <button type="submit" disabled={busy} className="btn-gradient-primary">
                  {busy ? "Verifying..." : "Verify OTP"}
                </button>
              </div>
            </form>
          )}

          {step === 3 && (
            <form onSubmit={handleResetPassword} className="mt-6 space-y-4">
              {message && <p className="rounded-xl bg-emerald-50 px-3.5 py-2.5 text-xs font-semibold text-emerald-700">{message}</p>}
              <div>
                <label htmlFor="new-password" className="text-xs font-bold text-slate-700">
                  New Password
                </label>
                <div className="relative mt-1">
                  <input
                    id="new-password"
                    required
                    minLength={8}
                    type={showNewPw ? "text" : "password"}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Min 8 chars, upper, lower, number, symbol"
                    className="input-premium pr-10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowNewPw((s) => !s)}
                    aria-label={showNewPw ? "Hide password" : "Show password"}
                    className="absolute right-3 top-2.5 text-slate-400"
                  >
                    {showNewPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              <div>
                <label htmlFor="confirm-password" className="text-xs font-bold text-slate-700">
                  Confirm New Password
                </label>
                <div className="relative mt-1">
                  <input
                    id="confirm-password"
                    required
                    minLength={8}
                    type={showConfirmPw ? "text" : "password"}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Re-enter new password"
                    className="input-premium pr-10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowConfirmPw((s) => !s)}
                    aria-label={showConfirmPw ? "Hide password" : "Show password"}
                    className="absolute right-3 top-2.5 text-slate-400"
                  >
                    {showConfirmPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              {error && <p className="rounded-xl bg-rose-50 px-3.5 py-2.5 text-xs font-semibold text-rose-600">{error}</p>}

              <button type="submit" disabled={busy} className="btn-gradient-emerald w-full py-3 font-extrabold">
                {busy ? "Resetting Password..." : "Reset Password"}
              </button>
            </form>
          )}

          {step === 4 && (
            <div className="mt-6 space-y-4">
              <div className="flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-xs font-semibold text-emerald-800">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
                <p>{message}</p>
              </div>
              <Link href="/login" className="btn-gradient-primary w-full justify-center py-3 font-extrabold">
                Go to Login
              </Link>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
