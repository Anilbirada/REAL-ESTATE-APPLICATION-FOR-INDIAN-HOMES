import { SupportedLocale } from "@/i18n";

export function formatLocaleCurrency(amount: number, locale: SupportedLocale = "en-IN"): string {
  if (!Number.isFinite(amount)) return "₹ 0";
  try {
    return new Intl.NumberFormat(locale, {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 0,
    }).format(amount);
  } catch {
    return `₹ ${Math.round(amount).toLocaleString("en-IN")}`;
  }
}

export function formatLocaleNumber(val: number, locale: SupportedLocale = "en-IN", maxFractionDigits = 2): string {
  if (!Number.isFinite(val)) return "0";
  try {
    return new Intl.NumberFormat(locale, { maximumFractionDigits: maxFractionDigits }).format(val);
  } catch {
    return val.toLocaleString("en-IN");
  }
}

export function formatLocaleDate(dateInput: string | Date, locale: SupportedLocale = "en-IN"): string {
  const d = typeof dateInput === "string" ? new Date(dateInput) : dateInput;
  if (Number.isNaN(d.getTime())) return "";
  try {
    return new Intl.DateTimeFormat(locale, { dateStyle: "medium" }).format(d);
  } catch {
    return d.toLocaleDateString("en-IN");
  }
}

export function formatLocaleDateTime(dateInput: string | Date, locale: SupportedLocale = "en-IN"): string {
  const d = typeof dateInput === "string" ? new Date(dateInput) : dateInput;
  if (Number.isNaN(d.getTime())) return "";
  try {
    return new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(d);
  } catch {
    return d.toLocaleString("en-IN");
  }
}
