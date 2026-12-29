"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { ArrowRight, Eye, EyeOff, Lock, Mail, User, UserPlus } from "lucide-react";
import { useAuth, OtpSendResponse } from "@/context/AuthContext";
import { useSiteConfig } from "@/context/SiteConfigContext";
import { useLanguage } from "@/context/LanguageContext";
import { ApiError } from "@/lib/api";
import AuthShell from "@/components/auth/AuthShell";
import MobileNumberInput, { isValidIndianMobile } from "@/components/auth/MobileNumberInput";
import OtpVerificationStep from "@/components/auth/OtpVerificationStep";

function sanitizeNextUrl(raw: string | null): string {
  if (!raw || !raw.startsWith("/") || raw.startsWith("//")) return "/dashboard";
  return raw;
}

function RegisterInner() {
  const { authMode, sendOtp, resendOtp, verifyOtp, registerWithPassword } = useAuth();
  const { config } = useSiteConfig();
  const { t } = useLanguage();
  const router = useRouter();
  const searchParams = useSearchParams();
  const nextUrl = sanitizeNextUrl(searchParams.get("next"));

  const [fullName, setFullName] = useState("");
  const [countryCode, setCountryCode] = useState("+91");
  const [mobile, setMobile] = useState((searchParams.get("mobile") || "").replace(/\D/g, "").slice(0, 10));
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [role, setRole] = useState(searchParams.get("role") || "buyer");
  const [termsAccepted, setTermsAccepted] = useState(false);

  // Preserve ONLY non-sensitive registration fields across accidental Back/Forward or refresh (never password/OTP)
  useEffect(() => {
    try {
      const raw = window.sessionStorage.getItem("ih_register_draft");
      if (!raw) return;
      const parsed = JSON.parse(raw);
      if (parsed?.expiresAt && Date.now() < parsed.expiresAt) {
        if (parsed.fullName && !fullName) setFullName(String(parsed.fullName));
        if (parsed.mobile && !mobile) setMobile(String(parsed.mobile).replace(/\D/g, "").slice(0, 10));
        if (parsed.email && !email) setEmail(String(parsed.email));
        if (parsed.role) setRole(String(parsed.role));
      } else {
        window.sessionStorage.removeItem("ih_register_draft");
      }
    } catch {
      // ignore storage errors
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    try {
      if (fullName || mobile || email) {
        window.sessionStorage.setItem(
          "ih_register_draft",
          JSON.stringify({
            fullName,
            mobile,
            email,
            role,
            expiresAt: Date.now() + 30 * 60 * 1000,
          })
        );
      }
    } catch {
      // ignore
    }
  }, [fullName, mobile, email, role]);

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

    if (fullName.trim().length < 2) {
      setError("Please enter your full name (at least 2 characters).");
      return;
    }
    if (!isValidIndianMobile(mobile)) {
      setError("Please enter a valid 10-digit Indian mobile number starting with 6–9.");
      return;
    }
    if (!termsAccepted) {
      setError("Please accept the Terms and Conditions and Privacy Policy to continue.");
      return;
    }

    setBusy(true);
    try {
      if (authMode === "password") {
        if (password.length < 8) {
          setError("Password must be at least 8 characters with uppercase, lowercase, number, and symbol.");
          setBusy(false);
          return;
        }
        if (password !== confirmPassword) {
          setError("Password and Confirm Password do not match.");
          setBusy(false);
          return;
        }
        await registerWithPassword({
          full_name: fullName.trim(),
          mobile,
          country_code: countryCode,
          email: email.trim() || undefined,
          password,
          confirm_password: confirmPassword,
          role,
          terms_accepted: true,
          terms_version: config.terms_version || "2026.1",
        });
        try {
          window.sessionStorage.removeItem("ih_register_draft");
        } catch {}
        router.push(nextUrl || "/dashboard");
        return;
      }
      const res = await sendOtp({
        purpose: "register",
        mobile,
        country_code: countryCode,
        full_name: fullName.trim(),
        email: email.trim() || undefined,
        role,
        terms_accepted: true,
        terms_version: config.terms_version || "2026.1",
      });
      setChallenge(res);
      setOtp("");
      setCooldownSec(res.resend_available_in_seconds || 60);
      setExpirySec(res.expires_in_seconds || 300);
      setSuccessMsg(res.message || "OTP sent successfully. Verify to create your account.");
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
        setError(err?.message || "Could not resend OTP.");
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
      setSuccessMsg(res.message || "Account verified and created! Redirecting...");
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
    <AuthShell badge={t("common.nav.register")}>
      {!challenge ? (
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">
            {t("auth.registerTitle")}
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            {t("auth.registerSubtitle")}
          </p>

          <form onSubmit={handleSendOtp} className="mt-6 space-y-4">
            <div>
              <label htmlFor="reg-fullname" className="block text-sm font-bold text-slate-800">
                {t("auth.fullName")} <span className="text-amber-600">*</span>
              </label>
              <div className="relative mt-1.5">
                <User className="pointer-events-none absolute left-3.5 top-3.5 h-5 w-5 text-blue-700/70" />
                <input
                  id="reg-fullname"
                  required
                  disabled={busy}
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder={t("auth.fullNamePlaceholder")}
                  className="h-12 w-full rounded-xl border border-slate-300 bg-white pl-11 pr-4 text-base font-medium text-slate-900 placeholder:text-slate-400 transition focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                />
              </div>
            </div>

            <MobileNumberInput
              id="reg-mobile"
              value={mobile}
              onChange={setMobile}
              countryCode={countryCode}
              onCountryCodeChange={setCountryCode}
              disabled={busy}
            />

            <div>
              <label htmlFor="reg-email" className="block text-sm font-bold text-slate-800">
                {t("auth.emailOptional")}
              </label>
              <div className="relative mt-1.5">
                <Mail className="pointer-events-none absolute left-3.5 top-3.5 h-5 w-5 text-blue-700/70" />
                <input
                  id="reg-email"
                  type="email"
                  disabled={busy}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="h-12 w-full rounded-xl border border-slate-300 bg-white pl-11 pr-4 text-base font-medium text-slate-900 placeholder:text-slate-400 transition focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                />
              </div>
            </div>

            <div>
              <label htmlFor="reg-role" className="block text-sm font-bold text-slate-800">
                {t("auth.accountRole")}
              </label>
              <select
                id="reg-role"
                disabled={busy}
                value={role}
                onChange={(e) => setRole(e.target.value)}
                className="mt-1.5 h-12 w-full rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-800 transition focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
              >
                <option value="buyer">{t("auth.roleBuyer")}</option>
                <option value="owner">{t("auth.roleOwner")}</option>
                <option value="agent">{t("auth.roleAgent")}</option>
                <option value="builder">{t("auth.roleBuilder")}</option>
                <option value="tenant">{t("pages.tenantPortal.badge")}</option>
              </select>
            </div>

            {authMode === "password" && (
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="reg-password" className="block text-sm font-bold text-slate-800">
                    {t("auth.password")} <span className="text-amber-600">*</span>
                  </label>
                  <div className="relative mt-1.5">
                    <Lock className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-blue-700/70" />
                    <input
                      id="reg-password"
                      required
                      minLength={8}
                      type={showPassword ? "text" : "password"}
                      disabled={busy}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Min 8 chars, Aa1@"
                      className="h-12 w-full rounded-xl border border-slate-300 bg-white pl-10 pr-10 text-sm font-medium text-slate-900 placeholder:text-slate-400 transition focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword((v) => !v)}
                      aria-label={showPassword ? "Hide password" : "Show password"}
                      className="absolute right-3 top-3.5 text-slate-500"
                    >
                      {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
                <div>
                  <label htmlFor="reg-confirm-password" className="block text-sm font-bold text-slate-800">
                    {t("auth.confirmPassword")} <span className="text-amber-600">*</span>
                  </label>
                  <div className="relative mt-1.5">
                    <Lock className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-blue-700/70" />
                    <input
                      id="reg-confirm-password"
                      required
                      minLength={8}
                      type={showPassword ? "text" : "password"}
                      disabled={busy}
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Re-enter password"
                      className="h-12 w-full rounded-xl border border-slate-300 bg-white pl-10 pr-3 text-sm font-medium text-slate-900 placeholder:text-slate-400 transition focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                    />
                  </div>
                </div>
              </div>
            )}

            <label className="flex cursor-pointer items-start gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs text-slate-600">
              <input
                type="checkbox"
                checked={termsAccepted}
                onChange={(e) => setTermsAccepted(e.target.checked)}
                data-testid="terms-checkbox"
                className="mt-0.5 h-4 w-4 rounded border-slate-300 text-blue-700 focus:ring-blue-600"
              />
              <span className="leading-relaxed">
                {t("auth.acceptTermsPrefix")}{" "}
                <Link
                  href="/terms-and-conditions"
                  target="_blank"
                  className="font-bold text-blue-700 underline"
                >
                  {t("auth.termsLink")}
                </Link>{" "}
                {t("auth.andWord")} {t("auth.privacyLink")}
              </span>
            </label>

            {error && (
              <div
                role="alert"
                className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-semibold text-rose-700"
              >
                <p>{error}</p>
                {errorCode === "ACCOUNT_EXISTS" && (
                  <Link
                    href={`/login?mobile=${encodeURIComponent(mobile)}${
                      nextUrl !== "/dashboard" ? `&next=${encodeURIComponent(nextUrl)}` : ""
                    }`}
                    className="mt-2 inline-flex items-center gap-1 font-bold text-blue-800 underline"
                  >
                    Login instead with +91 {mobile} <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                )}
              </div>
            )}

            <button
              type="submit"
              disabled={busy}
              data-testid="register-send-otp-btn"
              className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#1e3a8a] via-[#1d4ed8] to-[#b45309] px-5 text-base font-extrabold text-white shadow-lg shadow-blue-900/20 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-60"
            >
              <UserPlus className="h-5 w-5" />
              {busy
                ? authMode === "password"
                  ? "Creating Account..."
                  : "Sending OTP..."
                : authMode === "password"
                ? "Create Free Account"
                : "Send OTP & Continue"}
            </button>
          </form>

          <p className="mt-6 border-t border-slate-100 pt-4 text-center text-sm text-slate-600">
            Already have an account?{" "}
            <Link
              href={`/login${nextUrl !== "/dashboard" ? `?next=${encodeURIComponent(nextUrl)}` : ""}`}
              className="font-extrabold text-blue-700 underline decoration-amber-500 underline-offset-4 hover:text-blue-900"
            >
              Login with Mobile OTP
            </Link>
          </p>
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
          submitLabel="Verify & Create Account"
          busy={busy}
          error={error}
          successMsg={successMsg}
        />
      )}
    </AuthShell>
  );
}

export default function RegisterPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-white" />}>
      <RegisterInner />
    </Suspense>
  );
}
