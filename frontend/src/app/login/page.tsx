"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowRight, Eye, EyeOff, Lock, LogIn, Smartphone } from "lucide-react";
import { useAuth, OtpSendResponse } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { ApiError } from "@/lib/api";
import AuthShell from "@/components/auth/AuthShell";
import MobileNumberInput, { isValidIndianMobile } from "@/components/auth/MobileNumberInput";
import OtpVerificationStep from "@/components/auth/OtpVerificationStep";

function sanitizeNextUrl(raw: string | null): string {
  if (!raw || !raw.startsWith("/") || raw.startsWith("//")) return "/dashboard";
  return raw;
}

function LoginInner() {
  const { authMode, sendOtp, resendOtp, verifyOtp, loginWithPassword } = useAuth();
  const { t } = useLanguage();
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextUrl = sanitizeNextUrl(searchParams.get("next"));

  const [countryCode, setCountryCode] = useState("+91");
  const [mobile, setMobile] = useState((searchParams.get("mobile") || "").replace(/\D/g, "").slice(0, 10));
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [challenge, setChallenge] = useState<OtpSendResponse | null>(null);
  const [otp, setOtp] = useState("");
  const [cooldownSec, setCooldownSec] = useState(60);
  const [expirySec, setExpirySec] = useState(300);

  const [error, setError] = useState("");
  const [errorCode, setErrorCode] = useState("");
  const [successMsg, setSuccessMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSendOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setErrorCode("");
    setSuccessMsg("");

    if (!isValidIndianMobile(mobile)) {
      setError("Please enter a valid 10-digit Indian mobile number starting with 6–9.");
      return;
    }

    setBusy(true);
    try {
      if (authMode === "password") {
        if (!password) {
          setError("Please enter your password.");
          setBusy(false);
          return;
        }
        await loginWithPassword(mobile, password, countryCode);
        setSuccessMsg("Login successful! Redirecting...");
        router.push(nextUrl || "/dashboard");
        return;
      }
      const res = await sendOtp({
        purpose: "login",
        mobile,
        country_code: countryCode,
      });
      setChallenge(res);
      setOtp("");
      setCooldownSec(res.resend_available_in_seconds || 60);
      setExpirySec(res.expires_in_seconds || 300);
      setSuccessMsg(res.message || "OTP sent successfully.");
    } catch (err: any) {
      if (err instanceof ApiError) {
        setErrorCode(err.code);
        setError(err.message);
      } else {
        setError(err?.message || "Unable to send OTP right now. Please try again.");
      }
    } finally {
      setBusy(false);
    }
  };

  const handleResend = async () => {
    if (!challenge || busy) return;
    setError("");
    setErrorCode("");
    setSuccessMsg("");
    setBusy(true);
    try {
      const res = await resendOtp(challenge.request_id);
      setChallenge(res);
      setOtp("");
      setCooldownSec(res.resend_available_in_seconds || 60);
      setExpirySec(res.expires_in_seconds || 300);
      setSuccessMsg("A fresh 6-digit OTP has been sent to your mobile number.");
    } catch (err: any) {
      if (err instanceof ApiError) {
        setErrorCode(err.code);
        if (err.data?.retry_after_seconds) {
          setCooldownSec(Number(err.data.retry_after_seconds));
        }
        setError(err.message);
      } else {
        setError(err?.message || "Unable to resend OTP.");
      }
    } finally {
      setBusy(false);
    }
  };

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!challenge) return;
    setError("");
    setErrorCode("");
    setSuccessMsg("");

    if (otp.trim().length !== 6) {
      setError("Please enter the 6-digit OTP sent to your phone.");
      return;
    }

    setBusy(true);
    try {
      const res = await verifyOtp(challenge.request_id, otp);
      setSuccessMsg(res.message || "Login successful! Redirecting...");
      router.push(nextUrl || res.redirect_to || "/dashboard");
    } catch (err: any) {
      if (err instanceof ApiError) {
        setErrorCode(err.code);
        setError(err.message);
      } else {
        setError(err?.message || "Invalid or expired OTP. Please try again.");
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell badge={authMode === "password" ? t("auth.passwordLogin") : t("auth.loginTitle")}>
      {!challenge ? (
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
            {t("dashboard.welcomeBack")}
          </h1>
          <p className="mt-2 text-base text-slate-600">
            {authMode === "password" ? t("auth.passwordLogin") : t("auth.loginSubtitle")}
          </p>

          <form onSubmit={handleSendOtp} className="mt-7 space-y-5">
            <MobileNumberInput
              id="login-mobile"
              value={mobile}
              onChange={setMobile}
              countryCode={countryCode}
              onCountryCodeChange={setCountryCode}
              disabled={busy}
              autoFocus
            />

            {authMode === "password" && (
              <div>
                <label htmlFor="login-password" className="block text-sm font-bold text-slate-800">
                  {t("auth.password")} <span className="text-amber-600">*</span>
                </label>
                <div className="relative mt-2">
                  <Lock className="pointer-events-none absolute left-3.5 top-3.5 h-5 w-5 text-blue-700/70" />
                  <input
                    id="login-password"
                    required
                    type={showPassword ? "text" : "password"}
                    disabled={busy}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    className="h-12 w-full rounded-xl border border-slate-300 bg-white pl-11 pr-11 text-base font-medium text-slate-900 placeholder:text-slate-400 transition focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((v) => !v)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                    className="absolute right-3 top-3 text-slate-500 hover:text-slate-700"
                  >
                    {showPassword ? <EyeOff className="h-5 w-5" /> : <Eye className="h-5 w-5" />}
                  </button>
                </div>
                <div className="mt-2 flex justify-end">
                  <Link
                    href="/forgot-password"
                    data-testid="forgot-password-link"
                    className="text-xs font-bold text-blue-700 hover:text-blue-900 hover:underline"
                  >
                    {t("auth.forgotPassword")}
                  </Link>
                </div>
              </div>
            )}

            {error && (
              <div
                role="alert"
                className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-semibold text-rose-700"
              >
                <p>
                  {error.toLowerCase().includes("invalid") || error.toLowerCase().includes("incorrect")
                    ? "Incorrect email/mobile number or password."
                    : error}{" "}
                  {authMode === "password" && (
                    <Link
                      href="/forgot-password"
                      className="font-extrabold text-blue-800 underline hover:text-blue-950"
                    >
                      Forgot your password?
                    </Link>
                  )}
                </p>
                {errorCode === "ACCOUNT_NOT_FOUND" && (
                  <Link
                    href={`/register?mobile=${encodeURIComponent(mobile)}${
                      nextUrl !== "/dashboard" ? `&next=${encodeURIComponent(nextUrl)}` : ""
                    }`}
                    className="mt-2 inline-flex items-center gap-1 font-bold text-blue-800 underline"
                  >
                    Create a free account with +91 {mobile} <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                )}
                {errorCode === "ACCOUNT_RECOVERY_REQUIRED" && (
                  <Link
                    href="/contact"
                    className="mt-2 inline-flex items-center gap-1 font-bold text-blue-800 underline"
                  >
                    Contact Support for Account Recovery <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                )}
              </div>
            )}

            <button
              type="submit"
              disabled={busy}
              data-testid="send-otp-btn"
              className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#1e3a8a] via-[#1d4ed8] to-[#b45309] px-5 text-base font-extrabold text-white shadow-lg shadow-blue-900/20 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {authMode === "password" ? <LogIn className="h-5 w-5" /> : <Smartphone className="h-5 w-5" />}
              {busy
                ? t("common.actions.loading")
                : authMode === "password"
                ? t("common.nav.login")
                : t("auth.sendOtp")}
            </button>
          </form>

          <div className="mt-7 space-y-2.5 border-t border-slate-100 pt-5 text-center text-sm text-slate-600">
            <p>
              {t("auth.dontHaveAccount")}{" "}
              <Link
                href={`/register${nextUrl !== "/dashboard" ? `?next=${encodeURIComponent(nextUrl)}` : ""}`}
                className="font-extrabold text-blue-700 underline decoration-amber-500 underline-offset-4 hover:text-blue-900"
              >
                {t("common.nav.register")}
              </Link>
            </p>
            <p className="text-xs text-slate-500">
              Lost access to your registered mobile number?{" "}
              <Link href="/contact" className="font-semibold text-blue-700 hover:underline">
                Get Verified Recovery Help
              </Link>
            </p>
          </div>
        </div>
      ) : (
        <OtpVerificationStep
          maskedMobile={challenge.masked_mobile}
          otp={otp}
          onOtpChange={setOtp}
          onVerify={handleVerify}
          onResend={handleResend}
          onChangeMobile={() => {
            setChallenge(null);
            setOtp("");
            setError("");
            setErrorCode("");
            setSuccessMsg("");
          }}
          initialCooldownSeconds={cooldownSec}
          initialExpirySeconds={expirySec}
          submitLabel="Verify & Login"
          busy={busy}
          error={error}
          successMsg={successMsg}
        />
      )}
    </AuthShell>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-white" />}>
      <LoginInner />
    </Suspense>
  );
}
