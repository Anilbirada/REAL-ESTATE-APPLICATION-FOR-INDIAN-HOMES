"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Lock,
  Smartphone,
  LogIn,
  Eye,
  EyeOff,
  ShieldCheck,
  Mail,
  RefreshCw,
  ArrowLeft,
} from "lucide-react";
import { useAuth, LoginChallenge } from "@/context/AuthContext";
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
  const { login, verifyLoginOtp, resendLoginOtp } = useAuth();
  const { config } = useSiteConfig();
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextUrl = searchParams.get("next") || "/dashboard";

  const [countryCode, setCountryCode] = useState("+91");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [busy, setBusy] = useState(false);

  // Step 2: Mandatory Login OTP state
  const [challenge, setChallenge] = useState<LoginChallenge | null>(null);
  const [channel, setChannel] = useState<"sms" | "email">("sms");
  const [otpCode, setOtpCode] = useState("");
  const [cooldown, setCooldown] = useState(0);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setInterval(() => setCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => clearInterval(t);
  }, [cooldown]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSuccessMsg("");
    const raw = phone.trim().replace(/\s+/g, "");
    if (!raw || raw.replace(/\D/g, "").length < 10) {
      setError("Please enter a valid 10-digit registered mobile number.");
      return;
    }
    const cleaned = raw;
    setBusy(true);
    try {
      const res = await login(cleaned, password, countryCode);
      if (!res.otp_required && res.user) {
        setSuccessMsg(res.message || "Login successful. Welcome to Indian Homes Properties!");
        setTimeout(() => {
          router.push(nextUrl);
        }, 400);
        return;
      }
      setChallenge(res);
      setChannel((res.channel as "sms" | "email") || "sms");
      setCooldown(res.cooldown_seconds || 60);
      setOtpCode("");
      setSuccessMsg(res.message || "OTP sent successfully.");
    } catch (err: any) {
      setError(err.message || "Invalid mobile number/email or password");
    } finally {
      setBusy(false);
    }
  };

  const handleVerifyOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!challenge || !challenge.challenge_token || otpCode.length !== 6) {
      setError("Please enter the 6-digit login OTP.");
      return;
    }
    setError("");
    setSuccessMsg("");
    setBusy(true);
    try {
      await verifyLoginOtp(challenge.challenge_token, otpCode, channel);
      setSuccessMsg("Login successful. Welcome to Indian Homes Properties!");
      setTimeout(() => {
        router.push(nextUrl);
      }, 600);
    } catch (err: any) {
      setError(err.message || "Invalid OTP. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  const handleChannelSwitch = async (nextChannel: "sms" | "email") => {
    if (!challenge || !challenge.challenge_token || nextChannel === channel) return;
    setError("");
    setSuccessMsg("");
    setBusy(true);
    try {
      const res = await resendLoginOtp(challenge.challenge_token, nextChannel);
      setChannel(nextChannel);
      setOtpCode("");
      setCooldown(res.cooldown_seconds || 60);
      setSuccessMsg(res.message || "OTP sent successfully.");
    } catch (err: any) {
      setError(err.message || `Could not send OTP to ${nextChannel}.`);
    } finally {
      setBusy(false);
    }
  };

  const handleResend = async () => {
    if (!challenge || !challenge.challenge_token || cooldown > 0) return;
    setError("");
    setSuccessMsg("");
    try {
      const res = await resendLoginOtp(challenge.challenge_token, channel);
      setCooldown(res.cooldown_seconds || 60);
      setSuccessMsg(res.message || "OTP sent successfully.");
    } catch (err: any) {
      setError(err.message || "Could not resend OTP.");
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

          {!challenge ? (
            <>
              <h1 className="mt-5 text-2xl font-extrabold" style={{ color: "var(--color-text)" }}>
                Sign in to Your Account
              </h1>
              <p className="mt-1 text-sm" style={{ color: "var(--color-text-muted)" }}>
                Enter your registered mobile number and password to access your account.
              </p>

              <form onSubmit={handleSubmit} className="mt-6 space-y-4">
                <div>
                  <label htmlFor="login-phone" className="text-xs font-bold" style={{ color: "var(--color-text)" }}>
                    Mobile Number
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
                        type="tel"
                        autoComplete="tel"
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        placeholder="9876543210"
                        className="input-premium pl-10"
                      />
                    </div>
                  </div>
                </div>

                <div>
                  <div className="flex items-center justify-between">
                    <label htmlFor="login-password" className="text-xs font-bold" style={{ color: "var(--color-text)" }}>
                      Password
                    </label>
                    <Link
                      href="/forgot-password"
                      data-testid="forgot-password-link"
                      className="text-xs font-bold underline"
                      style={{ color: "var(--color-primary)" }}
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

                {error && (
                  <p className="rounded-xl bg-rose-50 px-3.5 py-2.5 text-xs font-semibold text-rose-600">
                    {error}
                  </p>
                )}

                {successMsg && (
                  <p className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-semibold text-emerald-800">
                    {successMsg}
                  </p>
                )}

                <button type="submit" disabled={busy} className="btn-gradient-primary w-full py-3 font-extrabold">
                  <LogIn className="h-4 w-4" /> {busy ? "Signing In..." : "Sign In"}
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
                    Create an Account
                  </Link>
                </p>
                <p className="text-xs">
                  By signing in, you agree to our{" "}
                  <Link href="/terms-and-conditions" className="font-semibold underline">
                    Terms and Conditions
                  </Link>
                  .
                </p>
              </div>
            </>
          ) : (
            <div className="mt-5 space-y-5">
              <div>
                <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 px-3 py-1 text-[11px] font-extrabold text-white">
                  <ShieldCheck className="h-3.5 w-3.5" /> Mandatory Login Verification
                </span>
                <h1 className="mt-3 text-2xl font-extrabold" style={{ color: "var(--color-text)" }}>
                  Enter Login OTP
                </h1>
                <p className="mt-1 text-xs" style={{ color: "var(--color-text-muted)" }}>
                  A 6-digit OTP has been sent to{" "}
                  <strong>{channel === "sms" ? challenge.masked_mobile : challenge.masked_email}</strong>.
                  Valid for 5 minutes.
                </p>
              </div>

              {/* Channel Switcher */}
              {(challenge.mobile_verified || challenge.email_verified) && (
                <div className="grid grid-cols-2 gap-2">
                  {challenge.mobile_verified && challenge.masked_mobile && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleChannelSwitch("sms")}
                      className={`flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-bold transition ${
                        channel === "sms" ? "ring-2 ring-[var(--color-primary)]" : "opacity-75 hover:opacity-100"
                      }`}
                      style={{
                        borderColor: channel === "sms" ? "var(--color-primary)" : "var(--color-border)",
                        backgroundColor: "var(--color-surface)",
                      }}
                    >
                      <Smartphone className="h-3.5 w-3.5" />
                      SMS ({challenge.masked_mobile})
                    </button>
                  )}
                  {challenge.email_verified && challenge.masked_email && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleChannelSwitch("email")}
                      className={`flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-bold transition ${
                        channel === "email" ? "ring-2 ring-[var(--color-primary)]" : "opacity-75 hover:opacity-100"
                      }`}
                      style={{
                        borderColor: channel === "email" ? "var(--color-primary)" : "var(--color-border)",
                        backgroundColor: "var(--color-surface)",
                      }}
                    >
                      <Mail className="h-3.5 w-3.5" />
                      Email ({challenge.masked_email})
                    </button>
                  )}
                </div>
              )}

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

              <form onSubmit={handleVerifyOtp} className="space-y-4">
                <OtpInput
                  value={otpCode}
                  onChange={setOtpCode}
                  disabled={busy}
                  label="Login OTP"
                  idPrefix="login-otp"
                />

                <div className="flex items-center justify-between text-xs">
                  <button
                    type="button"
                    disabled={cooldown > 0 || busy}
                    onClick={handleResend}
                    className="inline-flex items-center gap-1 font-bold disabled:opacity-50"
                    style={{ color: "var(--color-primary)" }}
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    {cooldown > 0 ? `Resend in ${cooldown}s` : "Resend OTP"}
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setChallenge(null);
                      setOtpCode("");
                      setError("");
                      setSuccessMsg("");
                    }}
                    className="inline-flex items-center gap-1 font-semibold hover:underline"
                    style={{ color: "var(--color-text-muted)" }}
                  >
                    <ArrowLeft className="h-3.5 w-3.5" /> Change Account
                  </button>
                </div>

                <button
                  type="submit"
                  disabled={busy || otpCode.length !== 6}
                  className="btn-gradient-primary w-full py-3 font-extrabold disabled:opacity-50"
                >
                  {busy ? "Verifying OTP..." : "Verify OTP & Login"}
                </button>
              </form>
            </div>
          )}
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
