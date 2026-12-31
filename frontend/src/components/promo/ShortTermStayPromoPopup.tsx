"use client";

import React, { useCallback, useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { X, Sparkles, ArrowRight, Clock, Building2 } from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";

interface LiveStayPreview {
  id: number;
  title: string;
  locality: string;
  hourly_rate_inr?: number;
  daily_rate_inr?: number;
  primary_image?: string | null;
}

const EXCLUDED_PREFIXES = [
  "/login",
  "/register",
  "/forgot-password",
  "/post-property",
  "/short-term-stays",
  "/my-bookings",
  "/dashboard",
  "/admin",
  "/owner",
  "/crm",
  "/executive-dashboard",
];

const DISMISS_SESSION_KEY = "ih_sts_promo_closed_session";

function optimizePromoImg(url: string): string {
  const resolved = resolveImageUrl(url);
  if (resolved.includes("images.unsplash.com")) {
    return (
      resolved.replace(/([?&])w=\d+/, "$1w=600").replace(/([?&])q=\d+/, "$1q=78") +
      (resolved.includes("fm=") ? "" : "&fm=webp")
    );
  }
  return resolved;
}

export default function ShortTermStayPromoPopup() {
  const pathname = usePathname() || "/";
  const router = useRouter();
  const { t } = useLanguage();

  const [open, setOpen] = useState(false);
  const [closedByUser, setClosedByUser] = useState(false);
  const [liveStays, setLiveStays] = useState<LiveStayPreview[]>([]);
  const [promoImg, setPromoImg] = useState<string>("/hero/slide-4-luxury-villa.webp");

  const isExcluded = EXCLUDED_PREFIXES.some(
    (p) => pathname === p || pathname.startsWith(p + "/")
  );

  // Load real Short-Term Stay preview image & pricing once on non-excluded routes
  useEffect(() => {
    if (isExcluded) {
      setOpen(false);
      return;
    }

    let wasClosed = false;
    try {
      wasClosed = window.sessionStorage.getItem(DISMISS_SESSION_KEY) === "1";
    } catch {
      // ignore
    }
    setClosedByUser(wasClosed);

    let cancelled = false;
    apiFetch("/short-term-stays?page=1&page_size=4")
      .then((res) => {
        if (cancelled) return;
        const items: LiveStayPreview[] = Array.isArray(res?.items) ? res.items : [];
        setLiveStays(items);
        const firstImg = items.find((s) => s.primary_image)?.primary_image;
        if (firstImg) setPromoImg(optimizePromoImg(firstImg));
      })
      .catch(() => {});

    if (!wasClosed) {
      const timer = window.setTimeout(() => {
        if (!cancelled) setOpen(true);
      }, 1200);
      return () => {
        cancelled = true;
        window.clearTimeout(timer);
      };
    }

    return () => {
      cancelled = true;
    };
  }, [isExcluded]);

  const handleClose = useCallback(() => {
    setOpen(false);
    setClosedByUser(true);
    try {
      window.sessionStorage.setItem(DISMISS_SESSION_KEY, "1");
    } catch {
      // ignore
    }
  }, []);

  const handleReopen = useCallback(() => {
    setOpen(true);
    setClosedByUser(false);
    try {
      window.sessionStorage.removeItem(DISMISS_SESSION_KEY);
    } catch {
      // ignore
    }
  }, []);

  const handleExplore = () => {
    setOpen(false);
    router.push("/short-term-stays");
  };

  if (isExcluded) return null;

  const minHourly = liveStays.reduce((min, s) => {
    const r = Number(s.hourly_rate_inr || 0);
    return r > 0 && (min === 0 || r < min) ? r : min;
  }, 0);

  // Small floating reopen tab on the right side when user closes the card
  if (!open) {
    if (!closedByUser) return null;
    return (
      <button
        type="button"
        onClick={handleReopen}
        data-testid="promo-reopen-tab"
        aria-label="Open Short-Term Stay promotion"
        className="fixed right-3 bottom-20 lg:bottom-6 z-40 inline-flex items-center gap-1.5 rounded-full border border-amber-400/70 bg-gradient-to-r from-[#0B2245] to-[#1D4ED8] px-3.5 py-2 text-[11px] font-extrabold text-white shadow-lg transition hover:scale-105"
      >
        <Sparkles className="h-3.5 w-3.5 text-amber-300" />
        <span>Short-Term Stay • 2+ hrs</span>
      </button>
    );
  }

  return (
    <aside
      role="complementary"
      aria-label="Short-Term Stay Promotion"
      data-testid="short-term-stay-promo-popup"
      className="fixed z-40 bottom-[4.25rem] left-3 right-3 sm:left-auto sm:right-4 sm:bottom-6 sm:w-[308px] animate-fadeIn"
    >
      <div className="overflow-hidden rounded-2xl border border-amber-300/70 bg-white text-slate-900 shadow-2xl">
        {/* Top Blue & Gold Branding Accent */}
        <div className="h-1 w-full bg-gradient-to-r from-[#0B2245] via-[#1D4ED8] to-[#D97706]" />

        {/* Compact Image Banner (Desktop & Tablet: 128px; Mobile: compact 84px) */}
        <div className="relative h-24 sm:h-32 w-full bg-slate-100 overflow-hidden">
          <img
            src={promoImg}
            alt="Short-Term Stay rooms in Bengaluru — Indian Homes Properties"
            loading="lazy"
            onError={() => setPromoImg("/placeholder-property.svg")}
            className="h-full w-full object-cover object-center"
          />
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-slate-950/70 via-slate-950/10 to-transparent" />

          {/* Brand Pill */}
          <span className="absolute left-2.5 top-2.5 inline-flex items-center gap-1 rounded-full bg-[#0B2245]/90 px-2.5 py-0.5 text-[10px] font-extrabold uppercase tracking-wider text-amber-300 shadow">
            <Building2 className="h-3 w-3" /> Indian Homes
          </span>

          {/* Close X Button */}
          <button
            type="button"
            onClick={handleClose}
            aria-label="Close Short-Term Stay promotion"
            data-testid="promo-popup-close"
            className="absolute right-2 top-2 flex h-7 w-7 items-center justify-center rounded-full bg-slate-950/75 text-white transition hover:bg-slate-950 focus:outline-none focus:ring-2 focus:ring-amber-400"
          >
            <X className="h-3.5 w-3.5" />
          </button>

          {/* Starting Rate / Min 2 Hrs Badge */}
          <span className="absolute bottom-2 left-2.5 inline-flex items-center gap-1 rounded-lg bg-white/95 px-2 py-0.5 text-[10px] font-extrabold text-[#0B2245] shadow">
            <Clock className="h-3 w-3 text-amber-600" />
            {minHourly > 0 ? `From ₹${Math.round(minHourly).toLocaleString("en-IN")}/hr • Min 2 hrs` : "Min 2+ Hours • Daily Stays"}
          </span>
        </div>

        {/* Compact Copy & CTA */}
        <div className="p-3.5 sm:p-4 space-y-2.5">
          <div>
            <h2
              id="sts-promo-headline"
              className="text-sm sm:text-[15px] font-extrabold leading-snug text-[#0B2245]"
            >
              Need a Room in Bengaluru?
            </h2>
            <p className="mt-1 text-xs leading-relaxed text-slate-600">
              Book comfortable rooms for 2+ hours or a few days.
            </p>
          </div>

          <button
            type="button"
            onClick={handleExplore}
            data-testid="promo-popup-cta"
            className="flex w-full items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-[#0B2245] via-[#1D4ED8] to-[#D97706] px-3.5 py-2.5 text-xs font-extrabold uppercase tracking-wide text-white shadow-md transition hover:brightness-110"
          >
            <span>{t("pages.stsPopup.primaryCta") || "EXPLORE SHORT-TERM STAYS"}</span>
            <ArrowRight className="h-3.5 w-3.5 shrink-0" />
          </button>
        </div>
      </div>
    </aside>
  );
}
