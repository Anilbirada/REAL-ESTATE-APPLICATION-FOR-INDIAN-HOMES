import enCommon from "./locales/en-IN/common.json";
import enHomepage from "./locales/en-IN/homepage.json";
import enAuth from "./locales/en-IN/authentication.json";
import enProperties from "./locales/en-IN/properties.json";
import enDashboard from "./locales/en-IN/dashboard.json";
import enAdmin from "./locales/en-IN/admin.json";
import enRental from "./locales/en-IN/rental.json";
import enValidation from "./locales/en-IN/validation.json";

import knCommon from "./locales/kn-IN/common.json";
import knHomepage from "./locales/kn-IN/homepage.json";
import knAuth from "./locales/kn-IN/authentication.json";
import knProperties from "./locales/kn-IN/properties.json";
import knDashboard from "./locales/kn-IN/dashboard.json";
import knAdmin from "./locales/kn-IN/admin.json";
import knRental from "./locales/kn-IN/rental.json";
import knValidation from "./locales/kn-IN/validation.json";

import hiCommon from "./locales/hi-IN/common.json";
import hiHomepage from "./locales/hi-IN/homepage.json";
import hiAuth from "./locales/hi-IN/authentication.json";
import hiProperties from "./locales/hi-IN/properties.json";
import hiDashboard from "./locales/hi-IN/dashboard.json";
import hiAdmin from "./locales/hi-IN/admin.json";
import hiRental from "./locales/hi-IN/rental.json";
import hiValidation from "./locales/hi-IN/validation.json";

export type SupportedLocale = "en-IN" | "kn-IN" | "hi-IN";
export type ShortLang = "en" | "kn" | "hi";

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
  return "en-IN";
}

export function localeToShort(locale: SupportedLocale): ShortLang {
  if (locale === "kn-IN") return "kn";
  if (locale === "hi-IN") return "hi";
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

export function translate(locale: SupportedLocale, key: string, fallback?: string): string {
  const mappedKey = LEGACY_KEY_MAP[key] || key;
  const fromLocale = resolvePath(MESSAGES[locale], mappedKey);
  if (fromLocale) return fromLocale;
  const fromEn = resolvePath(MESSAGES["en-IN"], mappedKey);
  if (fromEn) return fromEn;
  return fallback || key;
}
