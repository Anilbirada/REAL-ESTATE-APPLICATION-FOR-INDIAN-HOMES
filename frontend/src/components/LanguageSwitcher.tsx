"use client";

import React, { useEffect, useRef, useState } from "react";
import { Globe2, Check, ChevronDown } from "lucide-react";
import { LANGUAGE_OPTIONS, SupportedLocale } from "@/i18n";
import { useLanguage } from "@/context/LanguageContext";

export default function LanguageSwitcher({
  variant = "dropdown",
  surface = "dark",
}: {
  variant?: "dropdown" | "panel";
  surface?: "dark" | "light";
}) {
  const { locale, setLocale, t } = useLanguage();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onDocClick);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, []);

  const activeOpt = LANGUAGE_OPTIONS.find((o) => o.locale === locale) || LANGUAGE_OPTIONS[0];

  if (variant === "panel") {
    return (
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5" role="radiogroup" aria-label={t("common.selectLanguage")}>
        {LANGUAGE_OPTIONS.map((opt) => {
          const active = opt.locale === locale;
          return (
            <button
              key={opt.locale}
              type="button"
              role="radio"
              aria-checked={active}
              onClick={() => setLocale(opt.locale)}
              data-testid={`lang-panel-${opt.locale}`}
              className={`flex items-center justify-between rounded-2xl border p-4 text-left transition ${
                active ? "border-blue-600 bg-blue-50/70 ring-2 ring-blue-200" : "hover:bg-[var(--color-surface)]"
              }`}
              style={!active ? { borderColor: "var(--color-border)" } : undefined}
            >
              <div className="flex items-center gap-3">
                <span className="text-xl" aria-hidden="true">{opt.flag}</span>
                <div>
                  <p className="text-sm font-extrabold text-[var(--color-text)]">{opt.nativeLabel}</p>
                  <p className="text-[11px] text-[var(--color-text-muted)]">{opt.englishName} ({opt.locale})</p>
                </div>
              </div>
              {active && <Check className="h-4 w-4 text-blue-600" />}
            </button>
          );
        })}
      </div>
    );
  }

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={`${t("common.language")}: ${activeOpt.nativeLabel}`}
        data-testid="language-switcher-btn"
        className={
          surface === "light"
            ? "inline-flex items-center gap-1 rounded-xl border border-slate-300 bg-slate-100 px-2 py-1.5 text-[11px] font-bold text-slate-900 transition hover:bg-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500"
            : "inline-flex items-center gap-1.5 rounded-xl border border-white/25 bg-white/10 px-2.5 py-1 text-xs font-bold text-white transition hover:bg-white/20 focus:outline-none focus:ring-2 focus:ring-amber-300"
        }
      >
        <Globe2 className={`h-3.5 w-3.5 shrink-0 ${surface === "light" ? "text-blue-700" : "text-amber-300"}`} />
        <span className="hidden sm:inline">{t("common.language")}:</span>
        <span className="font-extrabold">{activeOpt.nativeLabel}</span>
        <ChevronDown className={`h-3 w-3 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>

      {open && (
        <div
          role="listbox"
          aria-label={t("common.selectLanguage")}
          className="absolute right-0 mt-1.5 w-48 overflow-hidden rounded-xl border bg-white py-1 text-slate-900 shadow-xl z-50"
          style={{ borderColor: "var(--color-border)" }}
        >
          {LANGUAGE_OPTIONS.map((opt) => {
            const active = opt.locale === locale;
            return (
              <button
                key={opt.locale}
                type="button"
                role="option"
                aria-selected={active}
                data-testid={`lang-option-${opt.locale}`}
                onClick={() => {
                  setLocale(opt.locale as SupportedLocale);
                  setOpen(false);
                }}
                className={`flex w-full items-center justify-between px-3.5 py-2.5 text-left text-xs font-bold transition ${
                  active ? "bg-blue-50 text-blue-700" : "text-slate-700 hover:bg-slate-50"
                }`}
              >
                <span className="flex items-center gap-2">
                  <span aria-hidden="true">{opt.flag}</span>
                  <span>{opt.nativeLabel}</span>
                </span>
                {active && <Check className="h-3.5 w-3.5 text-blue-600" />}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
