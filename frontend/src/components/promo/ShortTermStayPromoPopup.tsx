"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { X, CheckCircle2, Sparkles, ArrowRight, MapPin, Clock } from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";

interface PromoCampaign {
  id: number;
  campaign_code: string;
  name: string;
  label: string;
  headline: string;
  description: string;
  highlights: string[];
  cta_text: string;
  cta_url: string;
  primary_image_url?: string | null;
  gallery_images?: string[];
  is_representative_imagery?: boolean;
}

interface LiveStayPreview {
  id: number;
  title: string;
  locality: string;
  hourly_rate_inr?: number;
  daily_rate_inr?: number;
  primary_image?: string | null;
}

const DISMISS_KEY = "ih_sts_homepage_popup_seen_at";
const SUPPRESS_24H_MS = 24 * 60 * 60 * 1000;

function getOrCreateVisitorId(): string {
  try {
    let vid = window.localStorage.getItem("ih_visitor_id");
    if (!vid) {
      vid = `v_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`;
      window.localStorage.setItem("ih_visitor_id", vid);
    }
    return vid;
  } catch {
    return `v_anon_${Math.random().toString(36).slice(2, 10)}`;
  }
}

function isUserTypingInForm(): boolean {
  const el = document.activeElement;
  if (!el) return false;
  const tag = el.tagName.toLowerCase();
  return tag === "input" || tag === "textarea" || tag === "select" || (el as HTMLElement).isContentEditable;
}

function optimizePopupImg(url: string): string {
  const resolved = resolveImageUrl(url);
  if (resolved.includes("images.unsplash.com")) {
    return (
      resolved.replace(/([?&])w=\d+/, "$1w=700").replace(/([?&])q=\d+/, "$1q=78") +
      (resolved.includes("fm=") ? "" : "&fm=webp")
    );
  }
  return resolved;
}

export default function ShortTermStayPromoPopup() {
  const pathname = usePathname() || "/";
  const router = useRouter();
  const { t } = useLanguage();

  const [campaign, setCampaign] = useState<PromoCampaign | null>(null);
  const [liveStays, setLiveStays] = useState<LiveStayPreview[]>([]);
  const [ready, setReady] = useState(false);
  const [open, setOpen] = useState(false);
  const [activeImgIdx, setActiveImgIdx] = useState(0);

  const triggeredRef = useRef(false);
  const impressionSentRef = useRef<number | null>(null);
  const prevOverflowRef = useRef<string>("");

  const isHomepage = pathname === "/";

  const trackEvent = useCallback(
    (campaignId: number, eventType: "impression" | "click" | "close") => {
      try {
        const visitorId = getOrCreateVisitorId();
        const dayKey = new Date().toISOString().slice(0, 10);
        apiFetch(`/promo-popups/${campaignId}/events`, {
          method: "POST",
          body: JSON.stringify({
            event_type: eventType,
            visitor_id: visitorId,
            page_path: pathname,
            dedup_key: `${campaignId}:${visitorId}:${eventType}:${dayKey}`,
          }),
        }).catch(() => {});
      } catch {
        // Never allow analytics failure to affect UX
      }
    },
    [pathname]
  );

  // Load real Short-Term Stay data + optional admin promo campaign on homepage only
  useEffect(() => {
    if (!isHomepage) {
      setOpen(false);
      setReady(false);
      return;
    }

    // Respect 24-hour dismissal / click cooldown so returning visitors aren't repeatedly interrupted
    try {
      const seenAt = Number(window.localStorage.getItem(DISMISS_KEY) || "0");
      if (seenAt && Date.now() - seenAt < SUPPRESS_24H_MS) {
        setReady(false);
        return;
      }
    } catch {
      // ignore storage errors
    }

    let cancelled = false;
    triggeredRef.current = false;
    setActiveImgIdx(0);

    Promise.all([
      apiFetch("/short-term-stays?page=1&page_size=4").catch(() => null),
      apiFetch(`/promo-popups/active?path=${encodeURIComponent(pathname)}`).catch(() => null),
    ]).then(([staysRes, promoRes]) => {
      if (cancelled) return;
      const items: LiveStayPreview[] = Array.isArray(staysRes?.items)
        ? staysRes.items
        : Array.isArray(staysRes)
        ? staysRes.slice(0, 4)
        : [];
      setLiveStays(items);
      const c: PromoCampaign | null = promoRes?.campaign || null;
      setCampaign(c);
      if (items.length > 0 || c) {
        setReady(true);
      }
    });

    return () => {
      cancelled = true;
    };
  }, [isHomepage, pathname]);

  // Smooth trigger: 1.8 seconds after homepage load (unless user is typing)
  useEffect(() => {
    if (!ready || open || !isHomepage) return;

    const showPopup = () => {
      if (triggeredRef.current || isUserTypingInForm()) return;
      triggeredRef.current = true;
      setOpen(true);
      try {
        window.localStorage.setItem(DISMISS_KEY, String(Date.now()));
      } catch {
        // ignore
      }
      if (campaign && impressionSentRef.current !== campaign.id) {
        impressionSentRef.current = campaign.id;
        trackEvent(campaign.id, "impression");
      }
    };

    const timer = window.setTimeout(showPopup, 1800);
    return () => window.clearTimeout(timer);
  }, [ready, open, isHomepage, campaign, trackEvent]);

  const handleClose = useCallback(() => {
    setOpen(false);
    try {
      window.localStorage.setItem(DISMISS_KEY, String(Date.now()));
    } catch {
      // ignore
    }
    if (campaign) {
      trackEvent(campaign.id, "close");
    }
  }, [campaign, trackEvent]);

  // Body scroll lock + Escape key close
  useEffect(() => {
    if (!open) return;
    prevOverflowRef.current = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") handleClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = prevOverflowRef.current;
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [open, handleClose]);

  const handleExploreClick = () => {
    try {
      window.localStorage.setItem(DISMISS_KEY, String(Date.now()));
      if (campaign) {
        window.localStorage.setItem(`ih_promo_clicked_${campaign.id}`, "1");
        window.localStorage.setItem("ih_active_promo_campaign_id", String(campaign.id));
      }
    } catch {
      // ignore
    }
    if (campaign) {
      trackEvent(campaign.id, "click");
    }
    setOpen(false);
    router.push("/short-term-stays");
  };

  if (!open) return null;

  // Prefer real database Short-Term Stay photos; fall back to campaign gallery
  const stayImages = liveStays
    .map((s) => s.primary_image)
    .filter((u): u is string => Boolean(u))
    .map(optimizePopupImg);

  const campaignImages = (
    campaign?.gallery_images && campaign.gallery_images.length > 0
      ? campaign.gallery_images
      : campaign?.primary_image_url
      ? [campaign.primary_image_url]
      : []
  ).map(optimizePopupImg);

  const images = stayImages.length > 0 ? stayImages : campaignImages;
  const mainImage = images[activeImgIdx] || images[0] || "/placeholder-property.svg";

  const minHourly = liveStays.reduce((min, s) => {
    const r = Number(s.hourly_rate_inr || 0);
    return r > 0 && (min === 0 || r < min) ? r : min;
  }, 0);
  const minDaily = liveStays.reduce((min, s) => {
    const r = Number(s.daily_rate_inr || 0);
    return r > 0 && (min === 0 || r < min) ? r : min;
  }, 0);

  const highlights = [
    t("pages.stsPopup.highlight1"),
    t("pages.stsPopup.highlight2"),
    t("pages.stsPopup.highlight3"),
    t("pages.stsPopup.highlight4"),
  ];

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="sts-promo-headline"
      data-testid="short-term-stay-promo-popup"
      className="fixed inset-0 z-[100] flex items-end sm:items-center justify-center bg-slate-950/65 p-0 sm:p-4 backdrop-blur-sm animate-fadeIn"
      onClick={(e) => {
        if (e.target === e.currentTarget) handleClose();
      }}
    >
      {/* Professional White Card with Blue & Gold Indian Homes Branding */}
      <div className="relative w-full max-w-2xl overflow-hidden rounded-t-3xl sm:rounded-3xl border border-amber-300/60 bg-white text-slate-900 shadow-2xl max-h-[92vh] overflow-y-auto">
        {/* Top Blue & Gold Accent Bar */}
        <div className="h-1.5 w-full bg-gradient-to-r from-[#0B2245] via-[#1D4ED8] to-[#D97706]" />

        {/* Accessible Close Button */}
        <button
          type="button"
          onClick={handleClose}
          aria-label="Close Short-Term Stay popup"
          data-testid="promo-popup-close"
          className="absolute right-3.5 top-4 z-20 flex h-9 w-9 items-center justify-center rounded-full bg-slate-900/80 text-white shadow-md backdrop-blur-md transition hover:bg-slate-900 focus:outline-none focus:ring-2 focus:ring-amber-400"
        >
          <X className="h-4 w-4" />
        </button>

        <div className="grid sm:grid-cols-12">
          {/* Live Property Imagery Showcase */}
          <div className="relative sm:col-span-5 bg-slate-100">
            <img
              src={mainImage}
              alt="Verified Short-Term Stay rooms in Bengaluru"
              loading="eager"
              className="h-48 sm:h-full w-full object-cover"
            />
            <div className="pointer-events-none absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-slate-950/80 to-transparent" />
            {(minHourly > 0 || minDaily > 0) && (
              <div className="absolute bottom-2.5 left-2.5 rounded-xl bg-white/95 px-2.5 py-1.5 text-[11px] font-extrabold text-[#0B2245] shadow-md">
                <span className="inline-flex items-center gap-1">
                  <Clock className="h-3 w-3 text-amber-600" />
                  {minHourly > 0 ? `₹${Math.round(minHourly).toLocaleString("en-IN")}/hr` : ""}
                  {minHourly > 0 && minDaily > 0 ? " • " : ""}
                  {minDaily > 0 ? `₹${Math.round(minDaily).toLocaleString("en-IN")}/day` : ""}
                </span>
              </div>
            )}
            {images.length > 1 && (
              <div className="absolute bottom-2.5 right-2.5 flex gap-1">
                {images.slice(0, 3).map((imgUrl, idx) => (
                  <button
                    key={idx}
                    type="button"
                    onClick={() => setActiveImgIdx(idx)}
                    aria-label={`View stay preview ${idx + 1}`}
                    className={`h-7 w-7 overflow-hidden rounded-lg border-2 transition ${
                      idx === activeImgIdx ? "border-amber-400 scale-105 shadow" : "border-white/60 opacity-80"
                    }`}
                  >
                    <img src={imgUrl} alt={`Stay preview ${idx + 1}`} loading="lazy" className="h-full w-full object-cover" />
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Content & Dual CTAs */}
          <div className="sm:col-span-7 p-5 sm:p-6 flex flex-col justify-between bg-white">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#0B2245]/10 px-3 py-1 text-[11px] font-extrabold uppercase tracking-wider text-[#0B2245]">
                <Sparkles className="h-3.5 w-3.5 text-amber-600" />
                {t("pages.stsPopup.badge")}
              </span>

              <h2
                id="sts-promo-headline"
                className="mt-3 text-xl sm:text-2xl font-extrabold leading-tight text-[#0B2245]"
              >
                {t("pages.stsPopup.heading")}
              </h2>

              <p className="mt-2 text-xs sm:text-sm leading-relaxed text-slate-600">
                {t("pages.stsPopup.description")}
              </p>

              <ul className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-2">
                {highlights.map((item, i) => (
                  <li
                    key={i}
                    className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-2 text-[11px] font-bold text-slate-800"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-amber-600" />
                    <span className="leading-snug">{item}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="mt-5 space-y-2.5">
              <button
                type="button"
                onClick={handleExploreClick}
                data-testid="promo-popup-cta"
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#0B2245] via-[#1D4ED8] to-[#D97706] px-5 py-3 text-xs sm:text-sm font-extrabold text-white shadow-lg transition hover:brightness-110"
              >
                {t("pages.stsPopup.primaryCta")}
                <ArrowRight className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={handleClose}
                data-testid="promo-popup-continue"
                className="flex w-full items-center justify-center rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-xs font-bold text-slate-700 transition hover:bg-slate-50"
              >
                {t("pages.stsPopup.secondaryCta")}
              </button>
              <p className="flex items-center justify-center gap-1 text-[11px] font-medium text-slate-500">
                <MapPin className="h-3 w-3 text-amber-600" />
                {liveStays.length > 0
                  ? `${liveStays.length}+ verified stays available across Bengaluru`
                  : "Bengaluru • Hourly & Daily Verified Stays"}
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
