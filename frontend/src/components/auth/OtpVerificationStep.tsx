"use client";

import React, { useEffect, useState } from "react";
import { ArrowLeft, CheckCircle2, Clock, RefreshCw, ShieldCheck } from "lucide-react";
import OtpInput from "@/components/OtpInput";
import { useLanguage } from "@/context/LanguageContext";

interface OtpVerificationStepProps {
  maskedMobile: string;
  otp: string;
  onOtpChange: (next: string) => void;
  onVerify: (e: React.FormEvent) => void;
  onResend: () => Promise<void>;
  onChangeMobile: () => void;
  initialCooldownSeconds: number;
  initialExpirySeconds: number;
  submitLabel?: string;
  busy?: boolean;
  error?: string;
  successMsg?: string;
}

function formatTimer(totalSec: number): string {
  const m = Math.floor(totalSec / 60);
  const s = totalSec % 60;
  return `${m}:${s.toString().padStart(2, "0")}`;
}

export default function OtpVerificationStep({
  maskedMobile,
  otp,
  onOtpChange,
  onVerify,
  onResend,
  onChangeMobile,
  initialCooldownSeconds,
  initialExpirySeconds,
  submitLabel = "Verify & Login",
  busy = false,
  error = "",
  successMsg = "",
}: OtpVerificationStepProps) {
  const { t } = useLanguage();
  const [cooldown, setCooldown] = useState(initialCooldownSeconds);
  const [expiry, setExpiry] = useState(initialExpirySeconds);

  useEffect(() => {
    setCooldown(initialCooldownSeconds);
  }, [initialCooldownSeconds]);

  useEffect(() => {
    setExpiry(initialExpirySeconds);
  }, [initialExpirySeconds]);

  useEffect(() => {
    if (cooldown <= 0 && expiry <= 0) return;
    const timer = setInterval(() => {
      setCooldown((c) => Math.max(0, c - 1));
      setExpiry((ex) => Math.max(0, ex - 1));
    }, 1000);
    return () => clearInterval(timer);
  }, [cooldown > 0, expiry > 0]);

  useEffect(() => {
    const firstInput = document.getElementById("otp-digit-0");
    if (firstInput) firstInput.focus();
  }, []);

  const handleResendClick = async () => {
    if (cooldown > 0 || busy) return;
    await onResend();
  };

  return (
    <form onSubmit={onVerify} className="space-y-6">
      <div>
        <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">
          {t("auth.verifyOtp")}
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          {t("auth.otpSentTo")}{" "}
          <span className="font-bold text-blue-800">{maskedMobile}</span>.
        </p>
      </div>

      {successMsg && (
        <div
          role="status"
          className="flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-semibold text-emerald-800"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-semibold text-rose-700"
        >
          {error}
        </div>
      )}

      <div>
        <div className="mb-2.5 flex items-center justify-between">
          <label className="text-sm font-bold text-slate-800">Enter 6-Digit OTP</label>
          <span
            aria-live="polite"
            className={`inline-flex items-center gap-1 text-xs font-bold ${
              expiry > 0 ? "text-amber-700" : "text-rose-600"
            }`}
          >
            <Clock className="h-3.5 w-3.5" />
            {expiry > 0 ? `Expires in ${formatTimer(expiry)}` : "OTP expired"}
          </span>
        </div>
        <OtpInput value={otp} onChange={onOtpChange} disabled={busy} />
      </div>

      <button
        type="submit"
        disabled={busy || otp.trim().length !== 6}
        data-testid="verify-otp-btn"
        className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#1e3a8a] via-[#1d4ed8] to-[#b45309] px-5 text-base font-extrabold text-white shadow-lg shadow-blue-900/20 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-55"
      >
        <ShieldCheck className="h-5 w-5" />
        {busy ? "Verifying..." : submitLabel}
      </button>

      <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4 text-sm">
        <button
          type="button"
          onClick={onChangeMobile}
          disabled={busy}
          className="inline-flex items-center gap-1.5 font-semibold text-slate-600 transition hover:text-blue-800"
        >
          <ArrowLeft className="h-4 w-4" /> Change Mobile Number
        </button>

        <button
          type="button"
          disabled={cooldown > 0 || busy}
          onClick={handleResendClick}
          aria-live="polite"
          className="inline-flex items-center gap-1.5 font-bold text-blue-700 transition hover:text-blue-900 disabled:text-slate-400"
        >
          <RefreshCw className="h-4 w-4" />
          {cooldown > 0 ? `Resend OTP in ${cooldown}s` : "Resend OTP"}
        </button>
      </div>
    </form>
  );
}
