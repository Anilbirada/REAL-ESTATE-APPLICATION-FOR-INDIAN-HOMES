"use client";

import React from "react";
import { Smartphone } from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";

interface MobileNumberInputProps {
  id?: string;
  label?: string;
  value: string;
  onChange: (digits: string) => void;
  countryCode?: string;
  onCountryCodeChange?: (code: string) => void;
  disabled?: boolean;
  required?: boolean;
  autoFocus?: boolean;
}

export function isValidIndianMobile(raw: string): boolean {
  const digits = raw.replace(/\D/g, "");
  return /^[6-9]\d{9}$/.test(digits);
}

export default function MobileNumberInput({
  id = "mobile-number",
  label,
  value,
  onChange,
  countryCode = "+91",
  onCountryCodeChange,
  disabled = false,
  required = true,
  autoFocus = false,
}: MobileNumberInputProps) {
  const { t } = useLanguage();
  const resolvedLabel = label || t("auth.mobileNumber");
  return (
    <div>
      <label htmlFor={id} className="block text-sm font-bold text-slate-800">
        {resolvedLabel} {required && <span className="text-amber-600">*</span>}
      </label>
      <div className="mt-2 flex gap-2.5">
        <select
          aria-label="Country Code"
          value={countryCode}
          disabled={disabled}
          onChange={(e) => onCountryCodeChange?.(e.target.value)}
          className="h-12 w-28 shrink-0 rounded-xl border border-slate-300 bg-slate-50 px-3 text-sm font-bold text-slate-800 transition focus:border-blue-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-600/20"
        >
          <option value="+91">🇮🇳 +91</option>
        </select>
        <div className="relative flex-1">
          <Smartphone className="pointer-events-none absolute left-3.5 top-3.5 h-5 w-5 text-blue-700/70" />
          <input
            id={id}
            type="tel"
            inputMode="numeric"
            autoComplete="tel-national"
            autoFocus={autoFocus}
            required={required}
            disabled={disabled}
            maxLength={10}
            value={value}
            onChange={(e) => onChange(e.target.value.replace(/\D/g, "").slice(0, 10))}
            placeholder="9876543210"
            className="h-12 w-full rounded-xl border border-slate-300 bg-white pl-11 pr-4 text-base font-semibold tracking-wide text-slate-900 placeholder:text-slate-400 transition focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20 disabled:opacity-60"
          />
        </div>
      </div>
      <p className="mt-1.5 text-xs text-slate-500">{t("auth.mobilePlaceholder")}</p>
    </div>
  );
}
