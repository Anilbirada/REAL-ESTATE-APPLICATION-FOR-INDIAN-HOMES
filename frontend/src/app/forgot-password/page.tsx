"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, CheckCircle2, Eye, EyeOff, KeyRound, Lock, Mail, RefreshCw, ShieldCheck } from "lucide-react";
import AuthShell from "@/components/auth/AuthShell";
import { apiFetch, ApiError } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";

export default function ForgotPasswordPage() {
  const { t } = useLanguage();

  const [step, setStep] = useState<"request" | "verify" | "done">("request");
  const [identifier, setIdentifier] = useState("");
  const [requestId, setRequestId] = useState("");
  const [channel, setChannel] = useState<"email" | "mobile">("email");
  const [otp, setOtp] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [cooldown, setCooldown] = useState(0);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [infoMsg, setInfoMsg] = useState("");

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = setInterval(() => setCooldown((c) => Math.max(0, c - 1)), 1000);
    return () => clearInterval(timer);
  }, [cooldown > 0]);

  const handleSendResetOtp = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setError("");
    setInfoMsg("");
    const cleaned = identifier.trim();
    if (!cleaned) {
      setError("Please enter your registered email address or 10-digit mobile number.");
      return;
    }

    setBusy(true);
    try {
      const res = await apiFetch("/auth/password-reset/send-otp", {
        method: "POST",
        body: JSON.stringify({ identifier: cleaned }),
      });
      setRequestId(res.request_id || "");
      setChannel(res.channel === "mobile" ? "mobile" : "email");
      setCooldown(res.resend_available_in_seconds || 60);
      setInfoMsg(res.message || "If an account exists, a 6-digit verification OTP has been sent.");
      setStep("verify");
    } catch (err: any) {
      if (err instanceof ApiError) {
        if (err.data?.retry_after_seconds) setCooldown(Number(err.data.retry_after_seconds));
        setError(err.message);
      } else {
        setError(err?.message || "Unable to send password reset OTP right now.");
      }
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setInfoMsg("");

    if (otp.trim().length !== 6) {
      setError("Please enter the 6-digit OTP code.");
      return;
    }
    if (newPassword.length < 8) {
      setError("Password must be at least 8 characters with uppercase, lowercase, number, and symbol.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("New Password and Confirm New Password do not match.");
      return;
    }

    setBusy(true);
    try {
      const res = await apiFetch("/auth/password-reset/confirm-otp", {
        method: "POST",
        body: JSON.stringify({
          request_id: requestId,
          otp: otp.trim(),
          new_password: newPassword,
          confirm_password: confirmPassword,
        }),
      });
      setInfoMsg(res.message || "Your password has been reset successfully. Please log in using your new password.");
      setStep("done");
    } catch (err: any) {
      setError(err?.message || "Invalid or expired OTP. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell badge={t("auth.resetPassword")}>
      <div className="space-y-6">
        {step === "request" && (
          <div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
              {t("auth.resetPassword")}
            </h1>
            <p className="mt-2 text-sm text-slate-600">
              Enter your registered email address or 10-digit Indian mobile number to receive a 6-digit verification OTP.
            </p>

            <form onSubmit={handleSendResetOtp} className="mt-6 space-y-4">
              <div>
                <label htmlFor="reset-identifier" className="block text-sm font-bold text-slate-800">
                  Registered Email or Mobile Number <span className="text-amber-600">*</span>
                </label>
                <div className="relative mt-1.5">
                  <Mail className="pointer-events-none absolute left-3.5 top-3.5 h-5 w-5 text-blue-700/70" />
                  <input
                    id="reset-identifier"
                    required
                    disabled={busy}
                    value={identifier}
                    onChange={(e) => setIdentifier(e.target.value)}
                    placeholder="you@gmail.com or 9876543210"
                    className="h-12 w-full rounded-xl border border-slate-300 bg-white pl-11 pr-4 text-sm font-medium text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                  />
                </div>
              </div>

              {error && (
                <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-semibold text-rose-700">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={busy}
                data-testid="reset-send-otp-btn"
                className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#1e3a8a] via-[#1d4ed8] to-[#b45309] px-5 text-sm font-extrabold text-white shadow-lg transition hover:brightness-110 disabled:opacity-60"
              >
                <KeyRound className="h-4 w-4" />
                {busy ? "Sending OTP..." : "Send Verification OTP"}
              </button>
            </form>

            <div className="mt-6 border-t border-slate-100 pt-4 text-center">
              <Link href="/login" className="inline-flex items-center gap-1.5 text-sm font-bold text-blue-700 hover:underline">
                <ArrowLeft className="h-4 w-4" /> Back to Login
              </Link>
            </div>
          </div>
        )}

        {step === "verify" && (
          <div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-slate-900">
              Verify OTP &amp; Set New Password
            </h1>
            <p className="mt-2 text-sm text-slate-600">
              {infoMsg || `Enter the 6-digit OTP sent to your ${channel} and choose a strong new password.`}
            </p>

            <form onSubmit={handleConfirmReset} className="mt-5 space-y-4">
              <div>
                <div className="flex items-center justify-between">
                  <label htmlFor="reset-otp" className="block text-sm font-bold text-slate-800">
                    6-Digit Verification OTP <span className="text-amber-600">*</span>
                  </label>
                  <button
                    type="button"
                    disabled={cooldown > 0 || busy}
                    onClick={() => handleSendResetOtp()}
                    className="inline-flex items-center gap-1 text-xs font-bold text-blue-700 hover:underline disabled:opacity-50"
                  >
                    <RefreshCw className="h-3 w-3" />
                    {cooldown > 0 ? `Resend in ${cooldown}s` : "Resend OTP"}
                  </button>
                </div>
                <input
                  id="reset-otp"
                  required
                  inputMode="numeric"
                  maxLength={6}
                  disabled={busy}
                  value={otp}
                  onChange={(e) => setOtp(e.target.value.replace(/\D/g, "").slice(0, 6))}
                  placeholder="Enter 6-digit OTP"
                  className="mt-1.5 h-12 w-full rounded-xl border border-slate-300 bg-white px-4 text-center text-lg font-extrabold tracking-[0.35em] text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                />
              </div>

              <div>
                <label htmlFor="reset-new-pw" className="block text-sm font-bold text-slate-800">
                  New Password <span className="text-amber-600">*</span>
                </label>
                <div className="relative mt-1.5">
                  <Lock className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-blue-700/70" />
                  <input
                    id="reset-new-pw"
                    required
                    minLength={8}
                    type={showPw ? "text" : "password"}
                    disabled={busy}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Min 8 chars, uppercase, lowercase, number & symbol"
                    className="h-12 w-full rounded-xl border border-slate-300 bg-white pl-10 pr-10 text-sm font-medium text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPw((v) => !v)}
                    aria-label={showPw ? "Hide password" : "Show password"}
                    className="absolute right-3 top-3.5 text-slate-500 hover:text-slate-700"
                  >
                    {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              <div>
                <label htmlFor="reset-confirm-pw" className="block text-sm font-bold text-slate-800">
                  Confirm New Password <span className="text-amber-600">*</span>
                </label>
                <div className="relative mt-1.5">
                  <Lock className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-blue-700/70" />
                  <input
                    id="reset-confirm-pw"
                    required
                    minLength={8}
                    type={showPw ? "text" : "password"}
                    disabled={busy}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Re-enter your new password"
                    className="h-12 w-full rounded-xl border border-slate-300 bg-white pl-10 pr-4 text-sm font-medium text-slate-900 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
                  />
                </div>
              </div>

              {error && (
                <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-semibold text-rose-700">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={busy}
                data-testid="reset-confirm-btn"
                className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#1e3a8a] via-[#1d4ed8] to-[#b45309] px-5 text-sm font-extrabold text-white shadow-lg transition hover:brightness-110 disabled:opacity-60"
              >
                <ShieldCheck className="h-4 w-4" />
                {busy ? "Resetting Password..." : "Reset Password"}
              </button>
            </form>
          </div>
        )}

        {step === "done" && (
          <div className="space-y-5 text-center py-4">
            <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
              <CheckCircle2 className="h-8 w-8" />
            </div>
            <h1 className="text-2xl font-extrabold text-slate-900">Password Reset Successful</h1>
            <p className="text-sm font-medium text-slate-600">
              {infoMsg || "Your password has been reset successfully. Please log in using your new password."}
            </p>
            <Link
              href="/login"
              data-testid="reset-back-to-login"
              className="inline-flex h-12 w-full items-center justify-center rounded-xl bg-gradient-to-r from-[#1e3a8a] via-[#1d4ed8] to-[#b45309] px-5 text-sm font-extrabold text-white shadow-lg transition hover:brightness-110"
            >
              Sign In with New Password
            </Link>
          </div>
        )}
      </div>
    </AuthShell>
  );
}
