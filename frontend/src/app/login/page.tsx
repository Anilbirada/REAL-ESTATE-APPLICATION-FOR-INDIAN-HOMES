"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Lock, Smartphone, LogIn, ShieldCheck, Eye, EyeOff, KeyRound, ArrowLeft, CheckCircle2, RefreshCw,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useSiteConfig } from "@/context/SiteConfigContext";

const DEMO_ACCOUNTS = [
  { role: "Super Admin", phone: "9800000001", email: "superadmin@indianhomes.in" },
  { role: "Admin", phone: "9800000002", email: "admin@indianhomes.in" },
  { role: "Property Manager", phone: "9800000003", email: "pm@indianhomes.in" },
  { role: "Sales Manager", phone: "9800000004", email: "sales@indianhomes.in" },
  { role: "Agent", phone: "9800000011", email: "agent.rajesh@indianhomes.in" },
  { role: "Builder", phone: "9800000021", email: "builder@indianhomes.in" },
  { role: "Owner", phone: "9800000031", email: "owner@indianhomes.in" },
  { role: "Buyer", phone: "9800000041", email: "buyer@indianhomes.in" },
  { role: "Tenant", phone: "9800000051", email: "tenant@indianhomes.in" },
  { role: "Advertiser", phone: "9800000061", email: "advertiser@indianhomes.in" },
];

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

  // Login State
  const [countryCode, setCountryCode] = useState("+91");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  // Forgot Password via Mobile OTP State
  const [forgotMode, setForgotMode] = useState(false);
  const [otpStep, setOtpStep] = useState<1 | 2 | 3>(1);
  const [resetPhone, setResetPhone] = useState("");
  const [resetCode, setResetCode] = useState("+91");
  const [otpCode, setOtpCode] = useState("");
  const [devOtpHint, setDevOtpHint] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [cooldown, setCooldown] = useState(0);
  const [otpMsg, setOtpMsg] = useState("");
  const [otpErr, setOtpErr] = useState("");
  const [otpBusy, setOtpBusy] = useState(false);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setInterval(() => setCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => clearInterval(t);
  }, [cooldown]);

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
      setError(err.message || "Login failed");
    } finally {
      setBusy(false);
    }
  };

  const fillDemo = (demoPhone: string) => {
    setForgotMode(false);
    setCountryCode("+91");
    setPhone(demoPhone);
    setPassword("IndianHomes@2026");
  };

  const handleSendResetOtp = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setOtpErr("");
    setOtpMsg("");
    setDevOtpHint("");
    setOtpBusy(true);
    try {
      const res = await apiFetch("/auth/forgot-password/otp/send", {
        method: "POST",
        body: JSON.stringify({ phone: resetPhone.trim(), country_code: resetCode }),
      });
      setOtpMsg(res.message || "OTP sent to your mobile number.");
      if (res.dev_otp_preview) setDevOtpHint(res.dev_otp_preview);
      setCooldown(res.cooldown_seconds || 60);
      setOtpStep(2);
    } catch (err: any) {
      setOtpErr(err.message || "Could not send OTP");
    } finally {
      setOtpBusy(false);
    }
  };

  const handleVerifyResetOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setOtpErr("");
    setOtpBusy(true);
    try {
      const res = await apiFetch("/auth/forgot-password/otp/verify", {
        method: "POST",
        body: JSON.stringify({
          phone: resetPhone.trim(),
          country_code: resetCode,
          otp_code: otpCode.trim(),
        }),
      });
      setResetToken(res.reset_token);
      setOtpStep(3);
      setOtpMsg("OTP verified! Set your new password below.");
    } catch (err: any) {
      setOtpErr(err.message || "Invalid OTP");
    } finally {
      setOtpBusy(false);
    }
  };

  const handleResetPasswordConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    setOtpErr("");
    if (newPassword.length < 8) {
      setOtpErr("Password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setOtpErr("Passwords do not match.");
      return;
    }
    setOtpBusy(true);
    try {
      const res = await apiFetch("/auth/forgot-password/reset", {
        method: "POST",
        body: JSON.stringify({
          reset_token: resetToken,
          new_password: newPassword,
          confirm_password: confirmPassword,
        }),
      });
      setForgotMode(false);
      setOtpStep(1);
      setOtpCode("");
      setNewPassword("");
      setConfirmPassword("");
      setCountryCode(resetCode);
      setPhone(resetPhone.trim());
      setError("");
      setOtpMsg("");
      alert(res.message || "Password updated successfully. Please sign in with your new password.");
    } catch (err: any) {
      setOtpErr(err.message || "Password reset failed");
    } finally {
      setOtpBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-12 sm:py-14 transition-colors duration-300">
      <div className="mx-auto grid max-w-5xl gap-8 px-4 sm:px-6 lg:grid-cols-12 lg:px-8">
        {/* Login / Forgot Password Card */}
        <div className="card-premium p-6 sm:p-8 lg:col-span-7">
          <div className="flex items-center gap-3">
            <span className="inline-flex items-center rounded-xl bg-white/95 px-3 py-1.5 shadow-sm">
              <img src="/logo.png" alt={config.brand_name} className="h-11 w-auto" />
            </span>
          </div>

          {!forgotMode ? (
            <>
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
                    <button
                      type="button"
                      onClick={() => {
                        setForgotMode(true);
                        setOtpStep(1);
                        setResetPhone(phone);
                        setResetCode(countryCode);
                        setOtpErr("");
                        setOtpMsg("");
                      }}
                      data-testid="forgot-password-link"
                      className="text-xs font-bold text-blue-600 hover:underline"
                    >
                      Forgot Password?
                    </button>
                  </div>
                  <div className="relative mt-1">
                    <Lock className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
                    <input
                      id="login-password"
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
            </>
          ) : (
            /* FORGOT PASSWORD VIA MOBILE OTP */
            <div className="mt-5 space-y-4">
              <button
                type="button"
                onClick={() => setForgotMode(false)}
                className="inline-flex items-center gap-1.5 text-xs font-bold text-blue-600 hover:underline"
              >
                <ArrowLeft className="h-3.5 w-3.5" /> Back to Mobile Login
              </button>
              <div className="flex items-center gap-2">
                <KeyRound className="h-5 w-5" style={{ color: "var(--color-accent)" }} />
                <h1 className="text-xl font-extrabold text-slate-900">Reset Password via Mobile OTP</h1>
              </div>
              <p className="text-xs text-slate-600">
                Step {otpStep} of 3: {otpStep === 1 ? "Enter your registered mobile number" : otpStep === 2 ? "Verify the OTP sent to your mobile" : "Create your new password"}
              </p>

              {otpStep === 1 && (
                <form onSubmit={handleSendResetOtp} className="space-y-4">
                  <div className="flex gap-2">
                    <select
                      value={resetCode}
                      onChange={(e) => setResetCode(e.target.value)}
                      className="input-premium !w-28 shrink-0 font-semibold"
                    >
                      {COUNTRY_CODES.map((c) => (
                        <option key={c.code} value={c.code}>{c.label}</option>
                      ))}
                    </select>
                    <input
                      required
                      type="tel"
                      value={resetPhone}
                      onChange={(e) => setResetPhone(e.target.value)}
                      placeholder="Registered 10-digit mobile number"
                      className="input-premium flex-1"
                    />
                  </div>
                  {otpErr && <p className="rounded-xl bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-600">{otpErr}</p>}
                  <button type="submit" disabled={otpBusy} className="btn-gradient-primary w-full py-2.5">
                    {otpBusy ? "Sending OTP..." : "Send OTP"}
                  </button>
                </form>
              )}

              {otpStep === 2 && (
                <form onSubmit={handleVerifyResetOtp} className="space-y-4">
                  {otpMsg && <p className="rounded-xl bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-700">{otpMsg}</p>}
                  {devOtpHint && (
                    <div className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800">
                      Development OTP Preview (SMS provider unconfigured): <span className="font-mono font-extrabold">{devOtpHint}</span>
                    </div>
                  )}
                  <div>
                    <label className="text-xs font-bold">Enter 6-Digit OTP</label>
                    <input
                      required
                      inputMode="numeric"
                      value={otpCode}
                      onChange={(e) => setOtpCode(e.target.value)}
                      placeholder="6-digit OTP"
                      className="input-premium mt-1 font-mono tracking-widest"
                    />
                  </div>
                  {otpErr && <p className="rounded-xl bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-600">{otpErr}</p>}
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <button
                      type="button"
                      disabled={cooldown > 0 || otpBusy}
                      onClick={() => handleSendResetOtp()}
                      className="inline-flex items-center gap-1.5 text-xs font-bold text-blue-600 disabled:opacity-50"
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                      {cooldown > 0 ? `Resend OTP in ${cooldown}s` : "Resend OTP"}
                    </button>
                    <button type="submit" disabled={otpBusy} className="btn-gradient-primary">
                      {otpBusy ? "Verifying..." : "Verify OTP"}
                    </button>
                  </div>
                </form>
              )}

              {otpStep === 3 && (
                <form onSubmit={handleResetPasswordConfirm} className="space-y-4">
                  <p className="flex items-center gap-1.5 rounded-xl bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-700">
                    <CheckCircle2 className="h-4 w-4" /> Mobile verified. Enter your new password.
                  </p>
                  <div>
                    <label className="text-xs font-bold">New Password (min 8 chars)</label>
                    <input
                      required
                      minLength={8}
                      type="password"
                      value={newPassword}
                      onChange={(e) => setNewPassword(e.target.value)}
                      className="input-premium mt-1"
                    />
                  </div>
                  <div>
                    <label className="text-xs font-bold">Confirm New Password</label>
                    <input
                      required
                      minLength={8}
                      type="password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      className="input-premium mt-1"
                    />
                  </div>
                  {otpErr && <p className="rounded-xl bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-600">{otpErr}</p>}
                  <button type="submit" disabled={otpBusy} className="btn-gradient-emerald w-full py-2.5">
                    {otpBusy ? "Updating Password..." : "Update Password"}
                  </button>
                </form>
              )}
            </div>
          )}
        </div>

        {/* Demo Accounts Quick-Fill Panel */}
        <div className="card-premium border-blue-100 bg-blue-50/40 p-6 lg:col-span-5">
          <div className="flex items-center gap-2 text-sm font-bold text-blue-900">
            <ShieldCheck className="h-4 w-4 text-blue-600" /> Demo Role Accounts (RBAC)
          </div>
          <p className="mt-1 text-xs text-slate-600">
            Click any role below to auto-fill its registered mobile number (password: <code className="font-mono font-bold text-slate-800">IndianHomes@2026</code>):
          </p>
          <div className="mt-4 grid grid-cols-1 gap-2">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.phone}
                type="button"
                onClick={() => fillDemo(acc.phone)}
                className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-left text-xs transition hover:border-blue-400 hover:bg-blue-50/60"
              >
                <span className="font-bold text-slate-900">{acc.role}</span>
                <span className="font-mono text-[11px] text-slate-500">+91 {acc.phone}</span>
              </button>
            ))}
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
