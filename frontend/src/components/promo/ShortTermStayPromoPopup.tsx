"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { X, CheckCircle2, Sparkles, ArrowRight, MapPin } from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";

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
  excluded_pages?: string[];
}

const HARD_EXCLUDED_PREFIXES = [
  "/login",
  "/register",
  "/forgot-password",
  "/post-property",
  "/short-term-stays",
  "/my-bookings",
  "/dashboard",
  "/admin",
  "/owner",
];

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

export default function ShortTermStayPromoPopup() {
  const pathname = usePathname() || "/";
  const router = useRouter();

  const [campaign, setCampaign] = useState<PromoCampaign | null>(null);
  const [open, setOpen] = useState(false);
  const [activeImgIdx, setActiveImgIdx] = useState(0);

  const triggeredRef = useRef(false);
  const impressionSentRef = useRef<number | null>(null);
  const prevOverflowRef = useRef<string>("");

  const isExcludedRoute = HARD_EXCLUDED_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(prefix + "/")
  );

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

  // Fetch active campaign silently; fail-safe on any error
  useEffect(() => {
    if (isExcludedRoute) {
      setCampaign(null);
      setOpen(false);
      return;
    }
    let cancelled = false;
    triggeredRef.current = false;
    setActiveImgIdx(0);

    apiFetch(`/promo-popups/active?path=${encodeURIComponent(pathname)}`)
      .then((res) => {
        if (cancelled) return;
        const c: PromoCampaign | null = res?.campaign || null;
        if (!c) {
          setCampaign(null);
          return;
        }
        // Check CTA click permanent suppression & 24h suppression
        try {
          if (window.localStorage.getItem(`ih_promo_clicked_${c.id}`) === "1") {
            setCampaign(null);
            return;
          }
          const seenAt = Number(window.localStorage.getItem(`ih_promo_seen_${c.id}`) || "0");
          if (seenAt && Date.now() - seenAt < SUPPRESS_24H_MS) {
            setCampaign(null);
            return;
          }
        } catch {
          // ignore storage errors
        }
        setCampaign(c);
      })
      .catch(() => {
        if (!cancelled) setCampaign(null);
      });

    return () => {
      cancelled = true;
    };
  }, [pathname, isExcludedRoute]);

  // Trigger rule: 5 seconds OR 50% scroll depth, whichever occurs first
  useEffect(() => {
    if (!campaign || open || isExcludedRoute) return;

    const showPopup = () => {
      if (triggeredRef.current || isUserTypingInForm()) return;
      triggeredRef.current = true;
      setOpen(true);
      try {
        window.localStorage.setItem(`ih_promo_seen_${campaign.id}`, String(Date.now()));
      } catch {
        // ignore
      }
      if (impressionSentRef.current !== campaign.id) {
        impressionSentRef.current = campaign.id;
        trackEvent(campaign.id, "impression");
      }
    };

    const timer = window.setTimeout(showPopup, 5000);
    const onScroll = () => {
      const docHeight = document.documentElement.scrollHeight - window.innerHeight;
      if (docHeight > 0 && window.scrollY / docHeight >= 0.5) {
        showPopup();
      }
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("scroll", onScroll);
    };
  }, [campaign, open, isExcludedRoute, trackEvent]);

  const handleClose = useCallback(() => {
    setOpen(false);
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

  const handleCtaClick = () => {
    if (!campaign) return;
    try {
      window.localStorage.setItem(`ih_promo_clicked_${campaign.id}`, "1");
      window.localStorage.setItem("ih_active_promo_campaign_id", String(campaign.id));
    } catch {
      // ignore
    }
    trackEvent(campaign.id, "click");
    setOpen(false);
    const baseUrl = campaign.cta_url || "/short-term-stays";
    const sep = baseUrl.includes("?") ? "&" : "?";
    const target = `${baseUrl}${sep}promo_campaign=${campaign.id}`;
    if (target.startsWith("/")) {
      router.push(target);
    } else {
      window.location.href = target;
    }
  };

  if (!open || !campaign) return null;

  const images = (
    campaign.gallery_images && campaign.gallery_images.length > 0
      ? campaign.gallery_images
      : campaign.primary_image_url
      ? [campaign.primary_image_url]
      : []
  ).map((u) => resolveImageUrl(u));

  const mainImage = images[activeImgIdx] || images[0] || "";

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
      {/* Desktop: Centered Card | Mobile: Compact Bottom Sheet */}
      <div
        className="relative w-full max-w-2xl overflow-hidden rounded-t-3xl sm:rounded-3xl border shadow-2xl max-h-[90vh] overflow-y-auto"
        style={{
          backgroundColor: "var(--color-card)",
          borderColor: "var(--color-border)",
          color: "var(--color-text)",
        }}
      >
        {/* Close X Button */}
        <button
          type="button"
          onClick={handleClose}
          aria-label="Close promotional popup"
          data-testid="promo-popup-close"
          className="absolute right-3 top-3 z-20 flex h-9 w-9 items-center justify-center rounded-full bg-slate-900/75 text-white backdrop-blur-md transition hover:bg-slate-900"
        >
          <X className="h-4 w-4" />
        </button>

        <div className="grid sm:grid-cols-12">
          {/* Room Image Showcase */}
          {mainImage && (
            <div className="relative sm:col-span-5 bg-slate-100">
              <img
                src={mainImage}
                alt={`${campaign.headline} — Short-term stay room in Bengaluru`}
                loading="lazy"
                className="h-44 sm:h-full w-full object-cover"
              />
              {campaign.is_representative_imagery && (
                <span className="absolute bottom-2 left-2 rounded-md bg-slate-900/75 px-2 py-0.5 text-[10px] font-semibold text-white backdrop-blur-sm">
                  Representative Room Image
                </span>
              )}
              {images.length > 1 && (
                <div className="absolute bottom-2 right-2 flex gap-1.5">
                  {images.slice(0, 4).map((imgUrl, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => setActiveImgIdx(idx)}
                      aria-label={`View room preview ${idx + 1}`}
                      className={`h-8 w-8 overflow-hidden rounded-lg border-2 transition ${
                        idx === activeImgIdx ? "border-white scale-105 shadow" : "border-white/50 opacity-80"
                      }`}
                    >
                      <img src={imgUrl} alt={`Room preview ${idx + 1}`} loading="lazy" className="h-full w-full object-cover" />
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Promotional Copy & CTA */}
          <div className={`p-5 sm:p-6 flex flex-col justify-between ${mainImage ? "sm:col-span-7" : "sm:col-span-12"}`}>
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-600/10 px-3 py-1 text-[11px] font-extrabold uppercase tracking-wider text-indigo-700">
                <Sparkles className="h-3.5 w-3.5" />
                {campaign.label || "SHORT-TERM STAY"}
              </span>

              <h2
                id="sts-promo-headline"
                className="mt-2.5 text-lg sm:text-xl font-extrabold leading-tight"
                style={{ color: "var(--color-text)" }}
              >
                {campaign.headline}
              </h2>

              <p
                className="mt-2 text-xs sm:text-sm leading-relaxed"
                style={{ color: "var(--color-text-muted)" }}
              >
                {campaign.description}
              </p>

              {campaign.highlights && campaign.highlights.length > 0 && (
                <ul className="mt-3.5 grid grid-cols-2 gap-2">
                  {campaign.highlights.slice(0, 4).map((item, i) => (
                    <li
                      key={i}
                      className="flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-[11px] font-bold"
                      style={{
                        borderColor: "var(--color-border)",
                        backgroundColor: "var(--color-surface)",
                      }}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
                      <span className="truncate">{item}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="mt-5 space-y-2">
              <button
                type="button"
                onClick={handleCtaClick}
                data-testid="promo-popup-cta"
                className="btn-gradient-primary w-full !py-3 text-xs sm:text-sm font-extrabold tracking-wide shadow-lg"
              >
                {campaign.cta_text || "CHECK ROOMS & AVAILABILITY"}
                <ArrowRight className="h-4 w-4" />
              </button>
              <p className="flex items-center justify-center gap-1 text-[11px]" style={{ color: "var(--color-text-muted)" }}>
                <MapPin className="h-3 w-3" /> Bengaluru • Hourly, Day-use &amp; Overnight Stays
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
