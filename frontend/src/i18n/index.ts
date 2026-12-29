import enCommon from "./locales/en-IN/common.json";
import enHomepage from "./locales/en-IN/homepage.json";
import enAuth from "./locales/en-IN/authentication.json";
import enProperties from "./locales/en-IN/properties.json";
import enDashboard from "./locales/en-IN/dashboard.json";
import enAdmin from "./locales/en-IN/admin.json";
import enRental from "./locales/en-IN/rental.json";
import enValidation from "./locales/en-IN/validation.json";
import enPages from "./locales/en-IN/pages.json";

import knCommon from "./locales/kn-IN/common.json";
import knHomepage from "./locales/kn-IN/homepage.json";
import knAuth from "./locales/kn-IN/authentication.json";
import knProperties from "./locales/kn-IN/properties.json";
import knDashboard from "./locales/kn-IN/dashboard.json";
import knAdmin from "./locales/kn-IN/admin.json";
import knRental from "./locales/kn-IN/rental.json";
import knValidation from "./locales/kn-IN/validation.json";
import knPages from "./locales/kn-IN/pages.json";

import hiCommon from "./locales/hi-IN/common.json";
import hiHomepage from "./locales/hi-IN/homepage.json";
import hiAuth from "./locales/hi-IN/authentication.json";
import hiProperties from "./locales/hi-IN/properties.json";
import hiDashboard from "./locales/hi-IN/dashboard.json";
import hiAdmin from "./locales/hi-IN/admin.json";
import hiRental from "./locales/hi-IN/rental.json";
import hiValidation from "./locales/hi-IN/validation.json";
import hiPages from "./locales/hi-IN/pages.json";

import teCommon from "./locales/te-IN/common.json";
import teHomepage from "./locales/te-IN/homepage.json";
import teAuth from "./locales/te-IN/authentication.json";
import teProperties from "./locales/te-IN/properties.json";
import teDashboard from "./locales/te-IN/dashboard.json";
import teAdmin from "./locales/te-IN/admin.json";
import teRental from "./locales/te-IN/rental.json";
import teValidation from "./locales/te-IN/validation.json";
import tePages from "./locales/te-IN/pages.json";

import taCommon from "./locales/ta-IN/common.json";
import taHomepage from "./locales/ta-IN/homepage.json";
import taAuth from "./locales/ta-IN/authentication.json";
import taProperties from "./locales/ta-IN/properties.json";
import taDashboard from "./locales/ta-IN/dashboard.json";
import taAdmin from "./locales/ta-IN/admin.json";
import taRental from "./locales/ta-IN/rental.json";
import taValidation from "./locales/ta-IN/validation.json";
import taPages from "./locales/ta-IN/pages.json";

export type SupportedLocale = "en-IN" | "kn-IN" | "hi-IN" | "ta-IN" | "te-IN";
export type ShortLang = "en" | "kn" | "hi" | "ta" | "te";

export interface LanguageOption {
  locale: SupportedLocale;
  short: ShortLang;
  flag: string;
  nativeLabel: string;
  englishName: string;
}

export const LANGUAGE_OPTIONS: readonly LanguageOption[] = [
  { locale: "en-IN", short: "en", flag: "🇬🇧", nativeLabel: "English", englishName: "English" },
  { locale: "kn-IN", short: "kn", flag: "🇮🇳", nativeLabel: "ಕನ್ನಡ", englishName: "Kannada" },
  { locale: "hi-IN", short: "hi", flag: "🇮🇳", nativeLabel: "हिन्दी", englishName: "Hindi" },
  { locale: "ta-IN", short: "ta", flag: "🇮🇳", nativeLabel: "தமிழ்", englishName: "Tamil" },
  { locale: "te-IN", short: "te", flag: "🇮🇳", nativeLabel: "తెలుగు", englishName: "Telugu" },
] as const;

export const MESSAGES: Record<SupportedLocale, Record<string, any>> = {
  "en-IN": {
    common: enCommon,
    homepage: enHomepage,
    auth: enAuth,
    properties: enProperties,
    dashboard: enDashboard,
    admin: enAdmin,
    rental: enRental,
    validation: enValidation,
    pages: enPages,
  },
  "kn-IN": {
    common: knCommon,
    homepage: knHomepage,
    auth: knAuth,
    properties: knProperties,
    dashboard: knDashboard,
    admin: knAdmin,
    rental: knRental,
    validation: knValidation,
    pages: knPages,
  },
  "hi-IN": {
    common: hiCommon,
    homepage: hiHomepage,
    auth: hiAuth,
    properties: hiProperties,
    dashboard: hiDashboard,
    admin: hiAdmin,
    rental: hiRental,
    validation: hiValidation,
    pages: hiPages,
  },
  "ta-IN": {
    common: taCommon,
    homepage: taHomepage,
    auth: taAuth,
    properties: taProperties,
    dashboard: taDashboard,
    admin: taAdmin,
    rental: taRental,
    validation: taValidation,
    pages: taPages,
  },
  "te-IN": {
    common: teCommon,
    homepage: teHomepage,
    auth: teAuth,
    properties: teProperties,
    dashboard: teDashboard,
    admin: teAdmin,
    rental: teRental,
    validation: teValidation,
    pages: tePages,
  },
};

// Backwards-compatible legacy key aliases
const LEGACY_KEY_MAP: Record<string, string> = {
  "nav.home": "common.nav.home",
  "nav.short_term_stays": "common.nav.shortTermStay",
  "nav.maintained_by_us": "common.nav.managedByUs",
  "nav.buy": "common.nav.buy",
  "nav.rent": "common.nav.rent",
  "nav.resale": "common.nav.resale",
  "nav.commercial": "common.nav.commercial",
  "nav.projects": "common.nav.projects",
  "nav.about": "common.nav.aboutUs",
  "nav.contact": "common.nav.contactUs",
  "nav.post_property": "common.nav.postPropertyFree",
  "nav.login": "common.nav.login",
  "nav.register": "common.nav.register",
  "nav.dashboard": "common.nav.dashboard",
  "nav.insights": "common.nav.priceInsights",
  "ai.search_placeholder": "homepage.aiSearchPlaceholder",
  "ai.search_btn": "homepage.aiSearchButton",
  "sts.title": "homepage.shortTermHeading",
  "sts.subtitle": "homepage.shortTermSubtitle",
  "lang.label": "common.language",
};

export function normalizeLocale(raw?: string | null): SupportedLocale {
  const val = (raw || "").trim().toLowerCase();
  if (val === "kn" || val === "kn-in") return "kn-IN";
  if (val === "hi" || val === "hi-in") return "hi-IN";
  if (val === "ta" || val === "ta-in") return "ta-IN";
  if (val === "te" || val === "te-in") return "te-IN";
  return "en-IN";
}

export function localeToShort(locale: SupportedLocale): ShortLang {
  if (locale === "kn-IN") return "kn";
  if (locale === "hi-IN") return "hi";
  if (locale === "ta-IN") return "ta";
  if (locale === "te-IN") return "te";
  return "en";
}

function resolvePath(obj: Record<string, any>, path: string): string | undefined {
  const parts = path.split(".");
  let cur: any = obj;
  for (const part of parts) {
    if (cur == null || typeof cur !== "object") return undefined;
    cur = cur[part];
  }
  return typeof cur === "string" ? cur : undefined;
}

function interpolate(template: string, params?: Record<string, string | number>): string {
  if (!params) return template;
  return template.replace(/\{\{(\w+)\}\}/g, (_, k) =>
    params[k] !== undefined && params[k] !== null ? String(params[k]) : `{{${k}}}`
  );
}

export function translate(
  locale: SupportedLocale,
  key: string,
  fallbackOrParams?: string | Record<string, string | number>,
  maybeParams?: Record<string, string | number>
): string {
  const fallback = typeof fallbackOrParams === "string" ? fallbackOrParams : undefined;
  const params = typeof fallbackOrParams === "object" ? fallbackOrParams : maybeParams;

  const baseKey = LEGACY_KEY_MAP[key] || key;
  const pluralSuffix =
    params && typeof params.count === "number"
      ? params.count === 1
        ? "_one"
        : "_other"
      : "";

  const candidates = pluralSuffix ? [`${baseKey}${pluralSuffix}`, baseKey] : [baseKey];

  for (const candidate of candidates) {
    const fromLocale = resolvePath(MESSAGES[locale], candidate);
    if (fromLocale) return interpolate(fromLocale, params);
  }
  for (const candidate of candidates) {
    const fromEn = resolvePath(MESSAGES["en-IN"], candidate);
    if (fromEn) return interpolate(fromEn, params);
  }
  return interpolate(fallback || key, params);
}
