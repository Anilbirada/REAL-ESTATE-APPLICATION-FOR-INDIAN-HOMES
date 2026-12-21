"use client";

import React, { useRef } from "react";

interface OtpInputProps {
  value: string;
  onChange: (next: string) => void;
  disabled?: boolean;
  label?: string;
  idPrefix?: string;
}

export default function OtpInput({
  value,
  onChange,
  disabled = false,
  label = "Enter 6-digit OTP",
  idPrefix = "otp",
}: OtpInputProps) {
  const inputsRef = useRef<Array<HTMLInputElement | null>>([]);
  const digits = Array.from({ length: 6 }, (_, i) => value[i] || "");

  const updateDigit = (idx: number, char: string) => {
    const clean = char.replace(/\D/g, "");
    if (!clean) {
      const next = digits.map((d, i) => (i === idx ? "" : d)).join("");
      onChange(next);
      return;
    }
    if (clean.length > 1) {
      const pasted = clean.slice(0, 6);
      onChange(pasted);
      const focusIdx = Math.min(5, pasted.length - 1);
      inputsRef.current[focusIdx]?.focus();
      return;
    }
    const next = digits.map((d, i) => (i === idx ? clean : d)).join("");
    onChange(next);
    if (idx < 5) {
      inputsRef.current[idx + 1]?.focus();
    }
  };

  const handleKeyDown = (idx: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Backspace") {
      if (digits[idx]) {
        const next = digits.map((d, i) => (i === idx ? "" : d)).join("");
        onChange(next);
      } else if (idx > 0) {
        inputsRef.current[idx - 1]?.focus();
      }
    } else if (e.key === "ArrowLeft" && idx > 0) {
      inputsRef.current[idx - 1]?.focus();
    } else if (e.key === "ArrowRight" && idx < 5) {
      inputsRef.current[idx + 1]?.focus();
    }
  };

  const handlePaste = (e: React.ClipboardEvent<HTMLInputElement>) => {
    e.preventDefault();
    const pasted = e.clipboardData.getData("text").replace(/\D/g, "").slice(0, 6);
    if (!pasted) return;
    onChange(pasted);
    const focusIdx = Math.min(5, pasted.length - 1);
    inputsRef.current[focusIdx]?.focus();
  };

  return (
    <div>
      <span className="sr-only">{label}</span>
      <div className="grid grid-cols-6 gap-2 sm:gap-2.5">
        {digits.map((digit, idx) => (
          <input
            key={idx}
            ref={(el) => {
              inputsRef.current[idx] = el;
            }}
            id={`${idPrefix}-digit-${idx}`}
            type="text"
            inputMode="numeric"
            autoComplete={idx === 0 ? "one-time-code" : "off"}
            maxLength={6}
            disabled={disabled}
            aria-label={`${label} digit ${idx + 1}`}
            value={digit}
            onChange={(e) => updateDigit(idx, e.target.value)}
            onKeyDown={(e) => handleKeyDown(idx, e)}
            onPaste={handlePaste}
            className="h-12 w-full rounded-xl border text-center text-lg font-extrabold tracking-widest transition focus:outline-none focus:ring-2 sm:h-13"
            style={{
              backgroundColor: "var(--color-card)",
              borderColor: digit ? "var(--color-primary)" : "var(--color-border)",
              color: "var(--color-text)",
            }}
          />
        ))}
      </div>
    </div>
  );
}
