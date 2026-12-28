"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  SupportedLocale,
  ShortLang,
  normalizeLocale,
  localeToShort,
  translate,
} from "@/i18n";
import { apiFetch, getCsrfToken } from "@/lib/api";

export type AppLang = ShortLang;
export type { SupportedLocale };

const STORAGE_KEY = "indian_homes_lang";

interface LanguageContextValue {
  locale: SupportedLocale;
  lang: AppLang;
  setLocale: (next: SupportedLocale | AppLang, options?: { syncBackend?: boolean }) => void;
  setLang: (next: AppLang | SupportedLocale) => void;
  syncFromUserProfile: (preferred?: string | null) => void;
  t: (
    key: string,
    fallbackOrParams?: string | Record<string, string | number>,
    maybeParams?: Record<string, string | number>
  ) => string;
}

const LanguageContext = createContext<LanguageContextValue>({
  locale: "en-IN",
  lang: "en",
  setLocale: () => {},
  setLang: () => {},
  syncFromUserProfile: () => {},
  t: (k, f, p) => translate("en-IN", k, f, p),
});

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [locale, setLocaleState] = useState<SupportedLocale>("en-IN");

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (saved) {
        const norm = normalizeLocale(saved);
        setLocaleState(norm);
        document.documentElement.lang = norm;
      } else {
        document.documentElement.lang = "en-IN";
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  useEffect(() => {
    if (typeof document !== "undefined") {
      document.documentElement.lang = locale;
    }
  }, [locale]);

  const setLocale = useCallback(
    (next: SupportedLocale | AppLang, options?: { syncBackend?: boolean }) => {
      const norm = normalizeLocale(next);
      setLocaleState(norm);
      try {
        window.localStorage.setItem(STORAGE_KEY, norm);
      } catch {
        // ignore
      }
      if (typeof document !== "undefined") {
        document.documentElement.lang = norm;
      }
      if (options?.syncBackend !== false && typeof document !== "undefined" && Boolean(getCsrfToken())) {
        // Sync to authenticated user profile only when a session cookie exists (avoids guest 401s)
        apiFetch("/user/language-preference", {
          method: "PUT",
          auth: true,
          body: JSON.stringify({ preferred_language: norm }),
        }).catch(() => {});
      }
    },
    []
  );

  const setLang = useCallback(
    (next: AppLang | SupportedLocale) => {
      setLocale(next, { syncBackend: true });
    },
    [setLocale]
  );

  const syncFromUserProfile = useCallback((preferred?: string | null) => {
    if (!preferred) return;
    const norm = normalizeLocale(preferred);
    setLocaleState(norm);
    try {
      window.localStorage.setItem(STORAGE_KEY, norm);
    } catch {
      // ignore
    }
    if (typeof document !== "undefined") {
      document.documentElement.lang = norm;
    }
  }, []);

  const t = useCallback(
    (
      key: string,
      fallbackOrParams?: string | Record<string, string | number>,
      maybeParams?: Record<string, string | number>
    ) => translate(locale, key, fallbackOrParams, maybeParams),
    [locale]
  );

  return (
    <LanguageContext.Provider
      value={{
        locale,
        lang: localeToShort(locale),
        setLocale,
        setLang,
        syncFromUserProfile,
        t,
      }}
    >
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  return useContext(LanguageContext);
}
