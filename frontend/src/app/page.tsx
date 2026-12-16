"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import {
  Search, ArrowRight, CheckCircle2, Sparkles, Compass,
  ChevronLeft, ChevronRight, PlusCircle, Megaphone, Clock, X, Star, Building2, Award, Pause, Play,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useSiteConfig } from "@/context/SiteConfigContext";
import {
  BengaluruRegion,
  BengaluruLocality,
  fetchBengaluruRegions,
  fetchBengaluruLocalities,
  getRecentLocations,
  saveRecentLocation,
} from "@/lib/locations";
import PropertyCard, { PropertySummary } from "@/components/PropertyCard";
import AdSlot from "@/components/AdSlot";
import { CategoryKey, SlideAsset, SUPPLIED_HERO_SLIDES, CATEGORY_SLIDESHOWS } from "@/lib/media";

interface CategoryMediaItem {
  category_key: CategoryKey;
  category_name: string;
  headline: string;
  subheadline: string;
  search_placeholder: string;
  accent_gradient: string;
  background_image: string;
  background_video?: string | null;
  poster_image: string;
  mobile_image?: string | null;
  fallback_image: string;
}

const DEFAULT_CATEGORY_MEDIA: Record<CategoryKey, CategoryMediaItem> = {
  buy: {
    category_key: "buy",
    category_name: "BUY",
    headline: "Find Your Perfect Home",
    subheadline: "Discover premium apartments, villas, plots and commercial properties in Bengaluru.",
    search_placeholder: "Search properties, apartments, villas or localities...",
    accent_gradient: "from-slate-950/65 via-indigo-950/50 to-slate-950/70",
    background_image: "/hero/slide-1-bengaluru-metro.jpg",
    poster_image: "/hero/slide-1-bengaluru-metro.jpg",
    fallback_image: "/hero/slide-4-luxury-villa.jpg",
  },
  rent: {
    category_key: "rent",
    category_name: "RENT",
    headline: "Properties for Rent in Bengaluru",
    subheadline: "Discover furnished apartments, family flats & zero-brokerage owner rentals across Bengaluru.",
    search_placeholder: "Search rental apartments, houses or localities...",
    accent_gradient: "from-rose-950/75 via-pink-900/55 to-slate-950/75",
    background_image: "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?auto=format&fit=crop&w=1920&q=85",
    poster_image: "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?auto=format&fit=crop&w=1920&q=85",
    fallback_image: "/hero/slide-4-luxury-villa.jpg",
  },
  commercial: {
    category_key: "commercial",
    category_name: "COMMERCIAL",
    headline: "Commercial Real Estate in Bengaluru",
    subheadline: "Grade-A corporate offices, IT park suites, high-street retail shops & warehouses in Bengaluru.",
    search_placeholder: "Search offices, shops or commercial properties...",
    accent_gradient: "from-blue-950/75 via-sky-900/55 to-indigo-950/75",
    background_image: "/hero/slide-3-city-opportunities.jpg",
    poster_image: "/hero/slide-3-city-opportunities.jpg",
    fallback_image: "/hero/slide-1-bengaluru-metro.jpg",
  },
  pg: {
    category_key: "pg",
    category_name: "PG / CO-LIVING",
    headline: "PG / Co-Living Spaces in Bengaluru",
    subheadline: "Modern boys, girls & unisex co-living spaces with Wi-Fi, meals & zero brokerage near tech parks.",
    search_placeholder: "Search PG accommodation or co-living spaces...",
    accent_gradient: "from-orange-950/75 via-amber-900/60 to-stone-950/75",
    background_image: "https://images.unsplash.com/photo-1522708323590-d24dbb6b0267?auto=format&fit=crop&w=1920&q=85",
    poster_image: "https://images.unsplash.com/photo-1522708323590-d24dbb6b0267?auto=format&fit=crop&w=1920&q=85",
    fallback_image: "/hero/slide-2-family-home.jpg",
  },
  plots: {
    category_key: "plots",
    category_name: "PLOTS",
    headline: "Plots & Residential Land in Bengaluru",
    subheadline: "RERA & BIAAPA-ready residential layouts, villa plots & high-growth Bengaluru land investments.",
    search_placeholder: "Search residential plots or land...",
    accent_gradient: "from-emerald-950/75 via-green-900/55 to-teal-950/75",
    background_image: "/hero/slide-5-lalbagh-green.jpg",
    poster_image: "/hero/slide-5-lalbagh-green.jpg",
    fallback_image: "/hero/slide-5-lalbagh-green.jpg",
  },
  flatmate: {
    category_key: "flatmate",
    category_name: "FLATMATE",
    headline: "Flatmates & Shared Homes in Bengaluru",
    subheadline: "Find verified shared rooms, modern flatmate apartments & flexible living spaces across Bengaluru.",
    search_placeholder: "Search shared apartments or find a flatmate...",
    accent_gradient: "from-teal-950/75 via-cyan-900/60 to-slate-950/75",
    background_image: "https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?auto=format&fit=crop&w=1920&q=85",
    poster_image: "https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?auto=format&fit=crop&w=1920&q=85",
    fallback_image: "/hero/slide-4-luxury-villa.jpg",
  },
};

const CATEGORY_SECTION_META: Record<CategoryKey, { badge: string; title: string; query: string; viewAllUrl: string }> = {
  buy: { badge: "Buy in Bengaluru", title: "Top Properties for Sale in Bengaluru", query: "listing_type=buy&page_size=6", viewAllUrl: "/properties?listing_type=buy" },
  rent: { badge: "Rent in Bengaluru", title: "Furnished & Ready Rental Homes in Bengaluru", query: "listing_type=rent&page_size=6", viewAllUrl: "/properties?listing_type=rent" },
  commercial: { badge: "Commercial Spaces", title: "Office Spaces, Shops & Commercial Complexes", query: "property_group=commercial&page_size=6", viewAllUrl: "/properties?property_group=commercial" },
  pg: { badge: "PG & Co-Living", title: "Modern PG Accommodation & Co-Living in Bengaluru", query: "listing_type=pg&page_size=6", viewAllUrl: "/properties?listing_type=pg" },
  plots: { badge: "Residential Layouts", title: "RERA & Ready-to-Register Plots in Bengaluru", query: "category=plot&page_size=6", viewAllUrl: "/properties?category=plot" },
  flatmate: { badge: "Shared Living", title: "Available Flatmates & Shared Apartments", query: "listing_type=flatmate&page_size=6", viewAllUrl: "/properties?listing_type=flatmate" },
};

const REGION_ACCENTS: Record<string, string> = {
  north: "from-blue-600 to-cyan-500",
  south: "from-emerald-600 to-teal-500",
  east: "from-purple-600 to-indigo-600",
  west: "from-orange-500 to-amber-500",
  central: "from-rose-600 to-purple-600",
};

const CATEGORY_BUTTON_GRADIENTS: Record<CategoryKey, string> = {
  buy: "from-indigo-600 to-purple-600",
  rent: "from-rose-500 to-pink-600",
  commercial: "from-blue-600 to-sky-500",
  pg: "from-orange-500 to-amber-500",
  plots: "from-emerald-600 to-green-500",
  flatmate: "from-teal-600 to-cyan-500",
};

export default function HomePage() {
  const router = useRouter();
  const { user } = useAuth();
  const { config } = useSiteConfig();
  const carouselRef = useRef<HTMLDivElement>(null);

  const [categoryTab, setCategoryTab] = useState<CategoryKey>("buy");
  const [commercialMode, setCommercialMode] = useState<"buy" | "rent">("buy");
  const [selectedRegion, setSelectedRegion] = useState("");
  const [localityInput, setLocalityInput] = useState("");
  const [selectedLocalities, setSelectedLocalities] = useState<string[]>([]);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [bedrooms, setBedrooms] = useState("");
  const [possession, setPossession] = useState("");
  const [recentLocs, setRecentLocs] = useState<string[]>([]);

  // Animated Slideshow State
  const [cmsHeroSlides, setCmsHeroSlides] = useState<SlideAsset[]>(SUPPLIED_HERO_SLIDES);
  const [categoryMediaMap, setCategoryMediaMap] = useState<Record<CategoryKey, CategoryMediaItem>>(DEFAULT_CATEGORY_MEDIA);
  const [slideIndex, setSlideIndex] = useState(0);
  const [isPaused, setIsPaused] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(false);

  // Dynamic DB data
  const [categoryProps, setCategoryProps] = useState<PropertySummary[]>([]);
  const [catLoading, setCatLoading] = useState(true);
  const [regions, setRegions] = useState<BengaluruRegion[]>([]);
  const [allLocalities, setAllLocalities] = useState<BengaluruLocality[]>([]);
  const [recentlyLaunched, setRecentlyLaunched] = useState<PropertySummary[]>([]);
  const [zeroBrokerage, setZeroBrokerage] = useState<PropertySummary[]>([]);
  const [agents, setAgents] = useState<any[]>([]);
  const [builders, setBuilders] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setRecentLocs(getRecentLocations());
    if (typeof window !== "undefined") {
      setReducedMotion(window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    }

    async function loadInitial() {
      try {
        const [hmRes, cmRes, regRes, locRes, recRes, zbRes, agRes, bldRes] = await Promise.all([
          apiFetch("/homepage-media").catch(() => []),
          apiFetch("/category-media").catch(() => []),
          fetchBengaluruRegions(false),
          fetchBengaluruLocalities(),
          apiFetch("/properties/bengaluru?recently_launched=true&page_size=10"),
          apiFetch("/properties/bengaluru?zero_brokerage=true&page_size=6"),
          apiFetch("/agents"),
          apiFetch("/builders"),
        ]);

        if (Array.isArray(hmRes) && hmRes.length > 0) {
          const mapped = hmRes.map((m: any) => ({
            url: typeof m.media_url === "string" && m.media_url.startsWith("/hero/") && m.media_url.endsWith(".jpg")
              ? m.media_url.replace(".jpg", ".webp")
              : m.media_url,
            fallbackUrl: m.media_url,
            title: m.title,
          }));
          setCmsHeroSlides(mapped);
        }

        if (Array.isArray(cmRes) && cmRes.length > 0) {
          const nextMap = { ...DEFAULT_CATEGORY_MEDIA };
          cmRes.forEach((item: any) => {
            if (item.category_key in nextMap) {
              nextMap[item.category_key as CategoryKey] = item;
            }
          });
          setCategoryMediaMap(nextMap);
        }

        setRegions(regRes || []);
        setAllLocalities(locRes || []);
        setRecentlyLaunched(recRes.items || []);
        setZeroBrokerage(zbRes.items || []);
        setAgents(agRes || []);
        setBuilders(bldRes || []);
      } catch (e) {
        console.error(e);
      } finally {
        setLoading(false);
      }
    }
    loadInitial();
  }, []);

  // Build active slide sequence for the currently selected category
  const activeSlides = useMemo<SlideAsset[]>(() => {
    if (categoryTab === "buy") {
      return cmsHeroSlides.length > 0 ? cmsHeroSlides : SUPPLIED_HERO_SLIDES;
    }
    const base = CATEGORY_SLIDESHOWS[categoryTab] || SUPPLIED_HERO_SLIDES;
    const cm = categoryMediaMap[categoryTab];
    if (cm?.background_image && !base.some((s) => s.url === cm.background_image)) {
      return [{ url: cm.background_image, title: cm.headline }, ...base];
    }
    return base;
  }, [categoryTab, cmsHeroSlides, categoryMediaMap]);

  // Reset slide index when category changes
  useEffect(() => {
    setSlideIndex(0);
  }, [categoryTab]);

  // Preload next slide image for zero-flicker transition
  useEffect(() => {
    if (typeof window === "undefined" || activeSlides.length === 0) return;
    const nextIdx = (slideIndex + 1) % activeSlides.length;
    const preloadImg = new window.Image();
    preloadImg.src = activeSlides[nextIdx].url;
  }, [slideIndex, activeSlides]);

  // Auto-advance slideshow every 5 seconds (unless paused or reduced-motion)
  useEffect(() => {
    if (isPaused || reducedMotion || activeSlides.length <= 1) return;
    const timer = setInterval(() => {
      setSlideIndex((prev) => (prev + 1) % activeSlides.length);
    }, 5000);
    return () => clearInterval(timer);
  }, [isPaused, reducedMotion, activeSlides.length]);

  // Fetch matching Bengaluru properties whenever category changes
  useEffect(() => {
    let cancelled = false;
    setCatLoading(true);
    const meta = CATEGORY_SECTION_META[categoryTab];
    const queryStr =
      categoryTab === "commercial"
        ? `property_group=commercial&listing_type=${commercialMode}&page_size=6`
        : meta.query;

    apiFetch(`/properties/bengaluru?${queryStr}`)
      .then((res) => { if (!cancelled) setCategoryProps(res.items || []); })
      .catch(() => { if (!cancelled) setCategoryProps([]); })
      .finally(() => { if (!cancelled) setCatLoading(false); });
    return () => { cancelled = true; };
  }, [categoryTab, commercialMode]);

  const filteredLocalities = useMemo(() => {
    let list = allLocalities;
    if (selectedRegion) list = list.filter((l) => l.region_slug === selectedRegion);
    if (localityInput.trim()) {
      const term = localityInput.toLowerCase();
      list = list.filter((l) => l.locality.toLowerCase().includes(term) || l.pincode.includes(term));
    }
    return list.slice(0, 12);
  }, [allLocalities, selectedRegion, localityInput]);

  const popularLocalities = useMemo(() => allLocalities.filter((l) => l.is_popular).slice(0, 10), [allLocalities]);

  const addLocalityChip = (locName: string) => {
    if (!selectedLocalities.includes(locName) && selectedLocalities.length < 3) {
      setSelectedLocalities((prev) => [...prev, locName]);
    }
    saveRecentLocation(locName);
    setRecentLocs(getRecentLocations());
    setLocalityInput("");
    setShowSuggestions(false);
  };

  const buildCategoryQueryParams = (extra?: Record<string, string>) => {
    const params = new URLSearchParams();
    if (categoryTab === "commercial") {
      params.set("property_group", "commercial");
      params.set("listing_type", commercialMode);
    } else if (categoryTab === "plots") params.set("category", "plot");
    else if (categoryTab === "pg") params.set("listing_type", "pg");
    else if (categoryTab === "flatmate") params.set("listing_type", "flatmate");
    else params.set("listing_type", categoryTab);
    if (extra) Object.entries(extra).forEach(([k, v]) => params.set(k, v));
    return params;
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const params = buildCategoryQueryParams();
    if (selectedRegion) params.set("region_slug", selectedRegion);
    if (selectedLocalities.length > 0) params.set("localities", selectedLocalities.join(","));
    else if (localityInput.trim()) {
      params.set("q", localityInput.trim());
      saveRecentLocation(localityInput.trim());
    }
    if (bedrooms) params.set("bedrooms", bedrooms);
    if (possession) params.set("possession_status", possession);
    router.push(`/properties?${params.toString()}`);
  };

  const scrollCarousel = (dir: "left" | "right") => {
    carouselRef.current?.scrollBy({ left: dir === "left" ? -360 : 360, behavior: "smooth" });
  };

  const activeMedia = categoryMediaMap[categoryTab] || DEFAULT_CATEGORY_MEDIA.buy;
  const activeSectionMeta = CATEGORY_SECTION_META[categoryTab];
  const currentSlide = activeSlides[slideIndex % activeSlides.length] || SUPPLIED_HERO_SLIDES[0];
  const isZoomIn = slideIndex % 2 === 0;
  const isPurePhotoSlide =
    currentSlide.url.includes("slide-4-luxury-villa") ||
    currentSlide.url.includes("slide-5-lalbagh-green") ||
    currentSlide.url.startsWith("http");

  return (
    <div className="w-full bg-[var(--color-background)] text-[var(--color-text)] transition-colors duration-300">
      {/* FULL-WIDTH EDGE-TO-EDGE CINEMATIC HERO SLIDESHOW (Zero side gaps, zero text overlap!) */}
      <section
        data-active-category={categoryTab}
        data-active-slide={slideIndex}
        className="relative w-full overflow-hidden bg-slate-950"
      >
        <div className="relative w-full overflow-hidden aspect-[16/9] max-h-[560px] 3xl:max-h-[680px] tv:max-h-[820px] bg-slate-950">
          <AnimatePresence mode="sync">
            <motion.div
              key={`${categoryTab}-${currentSlide.url}`}
              initial={{ opacity: 0, scale: reducedMotion ? 1 : isZoomIn ? 1.0 : 1.035 }}
              animate={{ opacity: 1, scale: reducedMotion ? 1 : isZoomIn ? 1.035 : 1.0 }}
              exit={{ opacity: 0 }}
              transition={{
                opacity: { duration: 1.1, ease: "easeInOut" },
                scale: { duration: 5.5, ease: "linear" },
              }}
              className="absolute inset-0 flex items-center justify-center"
            >
              {/* Soft blurred ambient backdrop so even on ultra-wide screens there are zero harsh black bars */}
              <img
                src={currentSlide.url}
                alt=""
                aria-hidden="true"
                className="absolute inset-0 h-full w-full object-cover blur-2xl opacity-40 scale-110"
              />
              {/* Full-visibility main slide image — never crops out banner text or artwork */}
              <img
                src={currentSlide.url}
                alt={currentSlide.title}
                onError={(e) => {
                  (e.currentTarget as HTMLImageElement).src = "/hero/slide-4-luxury-villa.jpg";
                }}
                className={`relative z-10 h-full w-full ${isPurePhotoSlide ? "object-cover" : "object-contain"} object-center`}
              />
            </motion.div>
          </AnimatePresence>

          {/* Official Branding & Customer Headline Banner Overlay with High-Contrast Gradient */}
          <div className="pointer-events-none absolute inset-x-0 bottom-0 z-20 bg-gradient-to-t from-slate-950/95 via-slate-950/65 to-transparent px-5 pb-12 pt-20 sm:px-10 sm:pb-14">
            <div className="mx-auto max-w-[1440px] flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
              <div className="max-w-3xl text-white">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-white/25 bg-slate-950/60 px-3 py-1 text-[11px] font-extrabold uppercase tracking-wider backdrop-blur-md">
                  <Sparkles className="h-3.5 w-3.5 text-amber-300" /> {config.brand_name}
                </span>
                <h1 className="mt-2.5 text-2xl font-extrabold leading-tight tracking-tight text-white drop-shadow-md sm:text-4xl lg:text-5xl">
                  {config.hero_headline}
                </h1>
                <p className="mt-1.5 max-w-2xl text-xs text-slate-200 sm:text-sm">
                  {activeMedia.subheadline}
                </p>
              </div>
              <div className="pointer-events-auto flex flex-wrap items-center gap-3 shrink-0">
                <Link
                  href="/properties"
                  data-testid="hero-search-property-btn"
                  className="btn-gradient-primary !px-5 !py-3 text-xs sm:text-sm font-extrabold shadow-xl"
                >
                  <Search className="h-4 w-4" /> SEARCH PROPERTY
                </Link>
                <Link
                  href={user ? "/post-property" : "/register?next=/post-property"}
                  data-testid="hero-post-property-btn"
                  className="btn-gradient-emerald !px-5 !py-3 text-xs sm:text-sm font-extrabold shadow-xl"
                >
                  <PlusCircle className="h-4 w-4" /> POST PROPERTY FREE
                </Link>
              </div>
            </div>
          </div>

          {/* Minimal Left / Right Arrow Buttons */}
          <button
            type="button"
            aria-label="Previous slide"
            onClick={() => {
              setIsPaused(true);
              setSlideIndex((prev) => (prev - 1 + activeSlides.length) % activeSlides.length);
            }}
            className="absolute left-3 top-1/2 z-30 -translate-y-1/2 rounded-full border border-white/25 bg-slate-950/55 p-2.5 text-white shadow-lg backdrop-blur-md transition hover:bg-slate-950/80 sm:left-5"
          >
            <ChevronLeft className="h-5 w-5" />
          </button>

          <button
            type="button"
            aria-label="Next slide"
            onClick={() => {
              setIsPaused(true);
              setSlideIndex((prev) => (prev + 1) % activeSlides.length);
            }}
            className="absolute right-3 top-1/2 z-30 -translate-y-1/2 rounded-full border border-white/25 bg-slate-950/55 p-2.5 text-white shadow-lg backdrop-blur-md transition hover:bg-slate-950/80 sm:right-5"
          >
            <ChevronRight className="h-5 w-5" />
          </button>

          {/* Compact Bottom-Right Slideshow Controls (Pause/Resume + Indicators) */}
          <div className="absolute bottom-3 right-3 z-30 flex items-center gap-2 rounded-full border border-white/25 bg-slate-950/65 px-3 py-1.5 backdrop-blur-md sm:bottom-4 sm:right-6">
            <button
              type="button"
              aria-label={isPaused ? "Resume slideshow" : "Pause slideshow"}
              onClick={() => setIsPaused((p) => !p)}
              className="rounded-full p-1 text-white transition hover:bg-white/20"
            >
              {isPaused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
            </button>
            <div className="flex items-center gap-1.5 px-1">
              {activeSlides.map((s, idx) => (
                <button
                  key={s.url}
                  type="button"
                  aria-label={`Go to slide ${idx + 1}`}
                  onClick={() => {
                    setIsPaused(true);
                    setSlideIndex(idx);
                  }}
                  className={`h-2 rounded-full transition-all duration-300 ${
                    idx === slideIndex % activeSlides.length ? "w-6 bg-white" : "w-2 bg-white/45 hover:bg-white/80"
                  }`}
                />
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* CLEAN, HIGH-CONTRAST BENGALURU PROPERTY SEARCH BAR SECTION (Directly Below Hero — 100% Readable!) */}
      <section
        className="relative z-20 border-b py-8 sm:py-10 transition-colors duration-300"
        style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}
      >
        <div className="mx-auto w-full max-w-[1440px] px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-end justify-between gap-4 mb-5">
            <div>
              <span
                className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-[11px] font-extrabold"
                style={{
                  borderColor: "var(--color-border)",
                  backgroundColor: "var(--color-card)",
                  color: "var(--color-primary)",
                }}
              >
                <Sparkles className="h-3.5 w-3.5" style={{ color: "var(--color-accent)" }} />
                Bengaluru, Karnataka • 5 Regions • 74 Localities • 100% Free Listing
              </span>
              <h2 className="mt-2 text-2xl font-extrabold tracking-tight text-[var(--color-text)] sm:text-3xl">
                {activeMedia.headline}
              </h2>
              <p className="mt-1 text-sm text-[var(--color-text-muted)]">{activeMedia.subheadline}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2.5">
              <Link href={user ? "/post-property" : "/register?next=/post-property"} className="btn-gradient-emerald px-5 py-2.5 text-xs font-extrabold shadow-md">
                <PlusCircle className="h-4 w-4" /> POST PROPERTY FREE
              </Link>
              <Link href="/advertise" className="btn-outline-light !py-2.5 text-xs">
                <Megaphone className="h-3.5 w-3.5" style={{ color: "var(--color-accent)" }} /> Advertise With Us
              </Link>
            </div>
          </div>

          <div className="card-premium rounded-3xl p-5 shadow-xl sm:p-6">
            <div className="flex flex-wrap gap-1.5 border-b border-slate-100 pb-4" role="tablist" aria-label="Property Categories">
              {(["buy", "rent", "commercial", "pg", "plots", "flatmate"] as CategoryKey[]).map((key) => {
                const cm = categoryMediaMap[key] || DEFAULT_CATEGORY_MEDIA[key];
                const isActive = categoryTab === key;
                return (
                  <button
                    key={key}
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    onClick={() => setCategoryTab(key)}
                    className={`relative rounded-xl px-4 py-2.5 text-xs font-extrabold tracking-wide ${
                      isActive
                        ? `bg-gradient-to-r ${CATEGORY_BUTTON_GRADIENTS[key]} text-white shadow-md`
                        : "bg-slate-100 text-slate-800 hover:bg-blue-50 hover:text-blue-700"
                    }`}
                  >
                    {cm.category_name}
                    {isActive && <span className="absolute -bottom-1 left-1/2 h-1 w-8 -translate-x-1/2 rounded-full bg-white/90" />}
                  </button>
                );
              })}
            </div>

            <form onSubmit={handleSearch} className="mt-4 grid gap-3 md:grid-cols-12">
              <div className="md:col-span-3">
                <select
                  value={selectedRegion}
                  onChange={(e) => { setSelectedRegion(e.target.value); setSelectedLocalities([]); }}
                  className="input-premium font-semibold"
                >
                  <option value="">Bengaluru (All 5 Regions)</option>
                  {regions.map((r) => <option key={r.id} value={r.slug}>{r.name}</option>)}
                </select>
              </div>

              <div className="relative md:col-span-5">
                <input
                  type="text"
                  value={localityInput}
                  onFocus={() => setShowSuggestions(true)}
                  onBlur={() => setTimeout(() => setShowSuggestions(false), 180)}
                  onChange={(e) => { setLocalityInput(e.target.value); setShowSuggestions(true); }}
                  placeholder={activeMedia.search_placeholder}
                  className="input-premium"
                />
                {showSuggestions && filteredLocalities.length > 0 && (
                  <div className="absolute left-0 right-0 top-full z-30 mt-1 max-h-60 overflow-y-auto rounded-2xl border border-slate-200 bg-white p-1.5 shadow-xl">
                    {filteredLocalities.map((l) => (
                      <button
                        key={l.id}
                        type="button"
                        onMouseDown={() => addLocalityChip(l.locality)}
                        className="flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-xs hover:bg-blue-50"
                      >
                        <span className="font-semibold text-slate-900">{l.locality}</span>
                        <span className="text-[11px] text-slate-500">{l.region_name} • {l.pincode}</span>
                      </button>
                    ))}
                  </div>
                )}
              </div>

              <div className="md:col-span-2">
                {categoryTab === "commercial" ? (
                  <div className="flex h-full items-center justify-center gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3 text-xs font-bold text-slate-700">
                    <label className="flex items-center gap-1 cursor-pointer">
                      <input type="radio" name="commMode" checked={commercialMode === "buy"} onChange={() => setCommercialMode("buy")} /> Buy
                    </label>
                    <label className="flex items-center gap-1 cursor-pointer">
                      <input type="radio" name="commMode" checked={commercialMode === "rent"} onChange={() => setCommercialMode("rent")} /> Lease
                    </label>
                  </div>
                ) : categoryTab === "plots" ? (
                  <select value={possession} onChange={(e) => setPossession(e.target.value)} className="input-premium">
                    <option value="">All Plots</option>
                    <option value="ready_to_move">Ready to Register</option>
                    <option value="under_construction">New Layout</option>
                  </select>
                ) : (
                  <select value={bedrooms} onChange={(e) => setBedrooms(e.target.value)} className="input-premium">
                    <option value="">BHK Type</option>
                    <option value="1">1+ BHK / RK</option>
                    <option value="2">2+ BHK</option>
                    <option value="3">3+ BHK</option>
                    <option value="4">4+ BHK</option>
                  </select>
                )}
              </div>

              <div className="md:col-span-2">
                <button
                  type="submit"
                  className={`inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r ${CATEGORY_BUTTON_GRADIENTS[categoryTab]} px-5 py-2.5 text-sm font-bold text-white shadow-md transition hover:opacity-95`}
                >
                  <Search className="h-4 w-4" /> Search
                </button>
              </div>

              {(selectedLocalities.length > 0 || recentLocs.length > 0) && (
                <div className="md:col-span-12 flex flex-wrap items-center justify-between gap-2 pt-1">
                  <div className="flex flex-wrap gap-1.5">
                    {selectedLocalities.map((name) => (
                      <span key={name} className="inline-flex items-center gap-1 rounded-full bg-blue-50 border border-blue-200 px-2.5 py-0.5 text-xs font-bold text-blue-700">
                        {name}
                        <button type="button" onClick={() => setSelectedLocalities((p) => p.filter((x) => x !== name))}><X className="h-3 w-3" /></button>
                      </span>
                    ))}
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {recentLocs.slice(0, 3).map((r) => (
                      <button key={r} type="button" onClick={() => addLocalityChip(r)} className="inline-flex items-center gap-1 rounded-full bg-purple-50 px-2.5 py-0.5 text-[11px] font-semibold text-purple-700">
                        <Clock className="h-3 w-3" /> {r}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </form>

            {/* Popular Bengaluru Localities */}
            <div className="mt-4 flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-3.5">
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 mr-1">Popular Bengaluru:</span>
              {popularLocalities.slice(0, 9).map((l) => {
                const qs = buildCategoryQueryParams({ locality_slug: l.slug });
                return (
                  <Link
                    key={l.id}
                    href={`/properties?${qs.toString()}`}
                    className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-semibold text-slate-700 transition hover:border-blue-400 hover:bg-blue-50 hover:text-blue-700"
                  >
                    {l.locality} ›
                  </Link>
                );
              })}
              <Link href="/properties/bengaluru" className="text-[11px] font-bold text-blue-600 hover:underline ml-1">
                All 74 Localities →
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* DYNAMIC CATEGORY-SPECIFIC PROPERTY SECTION */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <span className={`inline-flex rounded-full bg-gradient-to-r ${CATEGORY_BUTTON_GRADIENTS[categoryTab]} px-3 py-1 text-[11px] font-extrabold uppercase tracking-wider text-white`}>
              {activeSectionMeta.badge}
            </span>
            <h2 className="mt-2 text-3xl font-extrabold text-slate-900">{activeSectionMeta.title}</h2>
          </div>
          <Link href={activeSectionMeta.viewAllUrl} className="text-sm font-bold text-blue-600 hover:underline">
            View All {activeMedia.category_name} Listings →
          </Link>
        </div>

        {catLoading ? (
          <div className="mt-7 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((i) => <div key={i} className="h-96 animate-pulse rounded-2xl bg-slate-100" />)}
          </div>
        ) : (
          <div className="mt-7 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {categoryProps.map((prop) => <PropertyCard key={prop.id} property={prop} />)}
          </div>
        )}
      </section>

      {/* INDIAN HOMES BENGALURU VISUAL SHOWCASE (All 5 Supplied High-Res Brand & Lifestyle Images) */}
      <section className="bg-slate-50/80 py-14">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-blue-600">Bengaluru Lifestyle &amp; Infrastructure</p>
              <h2 className="mt-1 text-3xl font-extrabold text-slate-900">Why Invest in Bengaluru with INDIAN HOMES</h2>
            </div>
            <Link href="/properties/bengaluru" className="text-sm font-bold text-blue-600 hover:underline">
              Explore Bengaluru Regions →
            </Link>
          </div>

          <div className="mt-7 grid gap-5 md:grid-cols-12">
            <Link href="/properties?listing_type=buy" className="group relative overflow-hidden rounded-3xl shadow-card md:col-span-6 h-56 sm:h-72">
              <img src="/hero/slide-1-bengaluru-metro.webp" alt="INDIAN HOMES Bengaluru Metro & Skyline" loading="lazy" className="h-full w-full object-cover transition-transform duration-700 group-hover:scale-105" />
            </Link>
            <Link href="/properties?listing_type=buy" className="group relative overflow-hidden rounded-3xl shadow-card md:col-span-6 h-56 sm:h-72">
              <img src="/hero/slide-2-family-home.webp" alt="INDIAN HOMES Family Dream Home" loading="lazy" className="h-full w-full object-cover transition-transform duration-700 group-hover:scale-105" />
            </Link>
            <Link href="/properties?property_group=commercial" className="group relative overflow-hidden rounded-3xl shadow-card md:col-span-4 h-52 sm:h-56">
              <img src="/hero/slide-3-city-opportunities.webp" alt="Bengaluru City of Opportunities" loading="lazy" className="h-full w-full object-cover transition-transform duration-700 group-hover:scale-105" />
            </Link>
            <Link href="/properties?category=villa" className="group relative overflow-hidden rounded-3xl shadow-card md:col-span-4 h-52 sm:h-56">
              <img src="/hero/slide-4-luxury-villa.webp" alt="Luxury Villas in Bengaluru" loading="lazy" className="h-full w-full object-cover transition-transform duration-700 group-hover:scale-105" />
              <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-slate-950/80 to-transparent p-4 text-white">
                <p className="text-sm font-extrabold">Luxury Pool Villas</p>
                <p className="text-[11px] text-slate-200">Sarjapur Road • Whitefield • Hebbal</p>
              </div>
            </Link>
            <Link href="/properties?category=plot" className="group relative overflow-hidden rounded-3xl shadow-card md:col-span-4 h-52 sm:h-56">
              <img src="/hero/slide-5-lalbagh-green.webp" alt="Green Garden City Plots" loading="lazy" className="h-full w-full object-cover transition-transform duration-700 group-hover:scale-105" />
              <div className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-slate-950/80 to-transparent p-4 text-white">
                <p className="text-sm font-extrabold">Garden City Plots &amp; Layouts</p>
                <p className="text-[11px] text-slate-200">Devanahalli • Kanakapura • Yelahanka</p>
              </div>
            </Link>
          </div>
        </div>
      </section>

      {/* SPONSORED AD PLACEMENT 1 */}
      <section className="py-10 bg-white">
        <AdSlot placement="homepage_below_search" />
      </section>

      {/* RECENTLY LAUNCHED HORIZONTAL CAROUSEL */}
      <section className="bg-slate-50/70 py-14">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-purple-600">New Residential Projects</p>
              <h2 className="mt-1 text-3xl font-extrabold text-slate-900">Recently Launched in Bengaluru</h2>
            </div>
            <div className="flex items-center gap-2">
              <button onClick={() => scrollCarousel("left")} aria-label="Scroll Left" className="rounded-xl border border-slate-200 bg-white p-2 text-slate-700 shadow-sm hover:border-blue-400">
                <ChevronLeft className="h-5 w-5" />
              </button>
              <button onClick={() => scrollCarousel("right")} aria-label="Scroll Right" className="rounded-xl border border-slate-200 bg-white p-2 text-slate-700 shadow-sm hover:border-blue-400">
                <ChevronRight className="h-5 w-5" />
              </button>
              <Link href="/properties?recently_launched=true" className="btn-outline-light !py-2 text-xs">View All →</Link>
            </div>
          </div>

          <div ref={carouselRef} className="mt-7 flex gap-5 overflow-x-auto pb-4 snap-x snap-mandatory scroll-smooth" style={{ scrollbarWidth: "none" }}>
            {loading
              ? [1, 2, 3].map((i) => <div key={i} className="h-96 w-80 shrink-0 animate-pulse rounded-2xl bg-slate-200" />)
              : recentlyLaunched.map((prop) => (
                  <div key={prop.id} className="w-[310px] sm:w-[340px] shrink-0 snap-start">
                    <PropertyCard property={prop} />
                  </div>
                ))}
          </div>
        </div>
      </section>

      {/* ZERO BROKERAGE SECTION */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 border border-emerald-200 px-3 py-1 text-xs font-extrabold text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" /> 0% Brokerage • Direct Owner Listings
            </span>
            <h2 className="mt-2 text-3xl font-extrabold text-slate-900">Zero Brokerage Properties</h2>
          </div>
          <Link href="/properties?zero_brokerage=true" className="text-sm font-bold text-emerald-700 hover:underline">
            Explore All Zero Brokerage →
          </Link>
        </div>
        <div className="mt-7 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {zeroBrokerage.map((prop) => <PropertyCard key={prop.id} property={prop} />)}
        </div>
      </section>

      {/* FIVE BENGALURU REGION CARDS */}
      <section className="bg-slate-50/70 py-14">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-blue-600">Explore Bengaluru By Zone</p>
              <h2 className="mt-1 text-3xl font-extrabold text-slate-900">5 Major Bengaluru Regions</h2>
            </div>
            <Link href="/properties/bengaluru" className="text-sm font-bold text-blue-600 hover:underline">
              Browse All 74 Localities →
            </Link>
          </div>
          <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-5">
            {regions.map((reg) => (
              <div key={reg.id} className="card-premium group flex flex-col overflow-hidden hover:-translate-y-1 hover:shadow-card-hover">
                <div className="relative h-36 w-full overflow-hidden bg-slate-100">
                  <img src={reg.image_url || "/placeholder-property.svg"} alt={reg.name} loading="lazy" className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-110" />
                  <div className={`absolute inset-x-0 bottom-0 h-1.5 bg-gradient-to-r ${REGION_ACCENTS[reg.slug] || "from-blue-600 to-purple-600"}`} />
                  <span className="absolute right-2.5 top-2.5 rounded-full bg-white/95 px-2.5 py-0.5 text-[11px] font-extrabold text-blue-700 shadow">
                    {reg.property_count} Listings
                  </span>
                </div>
                <div className="flex flex-1 flex-col justify-between p-4">
                  <div>
                    <h3 className="text-base font-extrabold text-slate-900">{reg.name}</h3>
                    <p className="mt-1 text-xs font-semibold text-purple-600">
                      <Compass className="mr-1 inline h-3.5 w-3.5" /> {reg.locality_count} Localities
                    </p>
                  </div>
                  <Link
                    href={`/properties/bengaluru/${reg.slug}`}
                    className={`mt-4 inline-flex w-full items-center justify-center gap-1 rounded-xl bg-gradient-to-r ${REGION_ACCENTS[reg.slug] || "from-blue-600 to-purple-600"} px-3 py-2 text-xs font-bold text-white shadow-sm`}
                  >
                    Explore Properties <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* SPONSORED AD PLACEMENT 2 */}
      <section className="py-10">
        <AdSlot placement="between_sections" />
      </section>

      {/* AGENTS, BUILDERS & DUAL CTA */}
      <section className="bg-slate-50/80 py-14">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="grid gap-10 lg:grid-cols-2">
            <div>
              <h2 className="text-2xl font-extrabold text-slate-900">Top Bengaluru Agents</h2>
              <div className="mt-5 grid gap-4 sm:grid-cols-2">
                {agents.slice(0, 4).map((ag) => (
                  <div key={ag.id} className="card-premium p-4 flex items-center gap-3.5">
                    <img src={ag.photo_url || "/placeholder-property.svg"} alt={ag.full_name} loading="lazy" className="h-14 w-14 rounded-full object-cover ring-2 ring-blue-100" />
                    <div>
                      <p className="text-sm font-bold text-slate-900">{ag.full_name}</p>
                      <p className="text-xs text-blue-600 font-semibold">{ag.agency_name}</p>
                      <p className="mt-0.5 inline-flex items-center gap-1 text-xs font-bold text-amber-500">
                        <Star className="h-3.5 w-3.5 fill-current" /> {ag.rating} • {ag.deals_closed} Deals
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <h2 className="text-2xl font-extrabold text-slate-900">Leading Bengaluru Builders</h2>
              <div className="mt-5 grid gap-4 sm:grid-cols-2">
                {builders.slice(0, 4).map((b) => (
                  <div key={b.id} className="card-premium p-4">
                    <div className="flex items-center justify-between">
                      <Building2 className="h-6 w-6 text-purple-600" />
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-xs font-bold text-amber-700">
                        <Award className="h-3.5 w-3.5" /> {b.rating}
                      </span>
                    </div>
                    <p className="mt-2 text-sm font-bold text-slate-900">{b.company_name}</p>
                    <p className="text-xs text-slate-500">{b.completed_projects} Delivered Projects</p>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="mt-14 grid gap-6 md:grid-cols-2">
            <div className="rounded-3xl bg-gradient-to-br from-emerald-600 to-teal-700 p-8 text-white shadow-xl">
              <span className="rounded-full bg-white/20 px-3 py-1 text-xs font-bold uppercase">Zero Listing Fee</span>
              <h3 className="mt-3 text-2xl font-extrabold">Post Your Bengaluru Property FREE</h3>
              <p className="mt-2 text-sm text-emerald-50">
                Publish apartments, villas, houses, plots, PG, or commercial spaces directly and go live immediately.
              </p>
              <Link href="/post-property" className="mt-5 inline-flex items-center gap-2 rounded-xl bg-white px-5 py-2.5 text-sm font-extrabold text-emerald-700 shadow hover:bg-emerald-50">
                <PlusCircle className="h-4 w-4" /> Post Property Free →
              </Link>
            </div>
            <div className="rounded-3xl bg-gradient-to-br from-blue-600 via-indigo-600 to-purple-700 p-8 text-white shadow-xl">
              <span className="rounded-full bg-white/20 px-3 py-1 text-xs font-bold uppercase">Promote Your Brand</span>
              <h3 className="mt-3 text-2xl font-extrabold">Advertise With INDIAN HOMES</h3>
              <p className="mt-2 text-sm text-blue-100">
                Reach targeted Bengaluru homebuyers, tenants &amp; investors by region and locality with real impression &amp; click analytics.
              </p>
              <Link href="/advertise" className="mt-5 inline-flex items-center gap-2 rounded-xl bg-white px-5 py-2.5 text-sm font-extrabold text-blue-700 shadow hover:bg-blue-50">
                <Megaphone className="h-4 w-4" /> Publish Advertisement →
              </Link>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}
