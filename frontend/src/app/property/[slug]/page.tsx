"use client";

import React, { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  MapPin, BedDouble, Bath, Maximize2, Car, Compass, Building, Layers, Calendar,
  Phone, MessageCircle, Heart, Share2, ShieldCheck, CheckCircle2,
  School, Hospital, ShoppingBag, Train, Star, AlertTriangle, ChevronLeft, ChevronRight,
} from "lucide-react";
import { apiFetch, resolveImageUrl, formatINR } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import PropertyCard from "@/components/PropertyCard";
import PropertyMap from "@/components/PropertyMap";
import AdSlot from "@/components/AdSlot";

export default function PropertyDetailPage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const { user, wishlistIds, toggleWishlist } = useAuth();
  const { locale, t } = useLanguage();
  const [translatedDesc, setTranslatedDesc] = useState<string | null>(null);
  const [translating, setTranslating] = useState(false);
  const [translateNotice, setTranslateNotice] = useState("");

  const [prop, setProp] = useState<any>(null);
  const [activeImage, setActiveImage] = useState(0);
  const [touchStartX, setTouchStartX] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Site Visit Form
  const [visit, setVisit] = useState({
    visitor_name: "", visitor_email: "", visitor_phone: "",
    visit_date: new Date(Date.now() + 86400000 * 2).toISOString().slice(0, 10),
    time_slot: "10:00-11:00", notes: "",
  });
  const [visitMsg, setVisitMsg] = useState("");

  useEffect(() => {
    if (user) {
      setVisit((v) => ({ ...v, visitor_name: user.full_name, visitor_email: user.email || "", visitor_phone: user.phone || "" }));
    }
  }, [user]);

  useEffect(() => {
    async function load() {
      setLoading(true);
      try {
        const res = await apiFetch(`/properties/${slug}`);
        setProp(res);
      } catch (e: any) {
        setError(e.message || "Property not found");
      } finally {
        setLoading(false);
      }
    }
    if (slug) load();
  }, [slug]);

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-12">
        <div className="h-96 animate-pulse rounded-3xl bg-slate-100" />
      </div>
    );
  }

  if (error || !prop) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-20 text-center">
        <h1 className="text-2xl font-bold text-slate-900">Property Not Found</h1>
        <p className="mt-2 text-slate-600">{error}</p>
        <Link href="/properties" className="btn-gradient-primary mt-6">Back to Properties</Link>
      </div>
    );
  }

  const images = prop.images?.length ? prop.images : [{ image_url: "/placeholder-property.svg", caption: prop.title }];
  const isWishlisted = wishlistIds.includes(prop.id);

  const prevImage = () => setActiveImage((i) => (i - 1 + images.length) % images.length);
  const nextImage = () => setActiveImage((i) => (i + 1) % images.length);

  const handleTouchStart = (e: React.TouchEvent) => {
    setTouchStartX(e.touches[0]?.clientX ?? null);
  };
  const handleTouchEnd = (e: React.TouchEvent) => {
    if (touchStartX === null) return;
    const endX = e.changedTouches[0]?.clientX ?? touchStartX;
    const diff = touchStartX - endX;
    if (Math.abs(diff) > 40) {
      if (diff > 0) nextImage();
      else prevImage();
    }
    setTouchStartX(null);
  };

  const handleVisitSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setVisitMsg("");
    try {
      const res = await apiFetch("/site-visits", {
        method: "POST",
        body: JSON.stringify({ property_id: prop.id, ...visit }),
      });
      setVisitMsg(`✓ Site visit #${res.id} scheduled for ${res.visit_date} (${res.time_slot}).`);
    } catch (err: any) {
      setVisitMsg(`Error: ${err.message}`);
    }
  };

  const handleShare = () => {
    if (typeof window !== "undefined") {
      navigator.clipboard?.writeText(window.location.href);
      alert("Property link copied to clipboard!");
    }
  };

  const handleTranslateDescription = async () => {
    if (!prop?.description || translating) return;
    if (translatedDesc) {
      setTranslatedDesc(null);
      setTranslateNotice("");
      return;
    }
    setTranslating(true);
    setTranslateNotice("");
    try {
      const res = await apiFetch("/translate", {
        method: "POST",
        body: JSON.stringify({ text: prop.description, target_language: locale }),
      });
      if (res?.translated && res?.text) {
        setTranslatedDesc(res.text);
        setTranslateNotice(t("common.actions.machineTranslated"));
      } else {
        setTranslateNotice(res?.message || t("validation.translationUnavailable"));
      }
    } catch {
      setTranslateNotice(t("validation.translationUnavailable"));
    } finally {
      setTranslating(false);
    }
  };

  // CRITICAL CONTACT-ROUTING RULE: Always use server-computed public_contact.
  // For agent-posted properties, NEVER fall back to owner's private number.
  const publicContact = prop.public_contact || null;
  const isAgentListing = publicContact?.type === "agent" || prop.posted_by_type === "agent";
  const contactTelHref = publicContact?.tel_href || "";
  const contactPhoneDisplay = publicContact?.phone || "";
  const contactCtaLabel = publicContact?.cta_label || (isAgentListing ? "Call Agent" : "Call Owner");
  const whatsappUrl = publicContact?.whatsapp_number
    ? `https://wa.me/${publicContact.whatsapp_number}?text=${encodeURIComponent(
        `Hello, I am interested in ${prop.title} (${prop.property_code}) listed on INDIAN HOMES.`
      )}`
    : "";

  return (
    <div className="bg-slate-50/50 pb-28 lg:pb-16">
      {/* Structured Data (JSON-LD) for SEO */}
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{
          __html: JSON.stringify({
            "@context": "https://schema.org",
            "@type": "RealEstateListing",
            name: prop.title,
            description: prop.description,
            offers: { "@type": "Offer", price: prop.price_inr, priceCurrency: "INR" },
            address: {
              "@type": "PostalAddress",
              addressLocality: prop.city_name,
              addressRegion: prop.state_name,
              postalCode: prop.pincode,
              addressCountry: "IN",
            },
          }),
        }}
      />

      <div className="mx-auto max-w-7xl px-4 pt-8 sm:px-6 lg:px-8">
        {/* Breadcrumb & DEMO Notice */}
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-semibold text-slate-500">
          <div className="flex items-center gap-2">
            <Link href="/" className="hover:text-blue-600">Home</Link>
            <span>/</span>
            <Link href="/properties" className="hover:text-blue-600">Properties</Link>
            <span>/</span>
            <span className="text-slate-900">{prop.city_name}</span>
          </div>
          <span className="font-mono text-slate-500">ID: {prop.property_code}</span>
        </div>

        {prop.is_demo && (
          <div className="mt-4 flex items-center gap-2.5 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs font-semibold text-amber-900">
            <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />
            DEMO LISTING — This is an illustrative demonstration property seeded for INDIAN HOMES evaluation, not a verified live market listing.
          </div>
        )}

        {/* Title & Actions Bar */}
        <div className="mt-5 flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-gradient-to-r from-blue-600 to-purple-600 px-3 py-1 text-xs font-bold uppercase text-white">
                {prop.listing_type === "rent" ? "For Rent" : "For Sale"}
              </span>
              <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-bold capitalize text-blue-700">
                {prop.category.replace("_", " ")}
              </span>
              {prop.rera_registered && (
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-700 border border-emerald-200">
                  <ShieldCheck className="h-3.5 w-3.5" /> RERA: {prop.rera_number || "Registered"}
                </span>
              )}
              <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-bold capitalize text-slate-700">
                Status: {prop.status}
              </span>
              {(prop.is_zero_brokerage || prop.posted_by_type === "owner") && (
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-600 px-3 py-1 text-xs font-extrabold text-white shadow-sm">
                  0% Brokerage • Direct Owner
                </span>
              )}
            </div>
            <h1 className="mt-3 text-3xl font-extrabold text-slate-900 sm:text-4xl">{prop.title}</h1>
            <p className="mt-1.5 flex items-center gap-1.5 text-sm font-medium text-slate-600">
              <MapPin className="h-4 w-4 text-cyan-600" />
              {prop.address || `${prop.locality}, ${prop.city_name}, ${prop.state_name} - ${prop.pincode}`}
            </p>
          </div>

          <div className="flex flex-col items-start gap-3 lg:items-end">
            <div className="text-left lg:text-right">
              <p className="text-3xl font-extrabold text-blue-700">{prop.price_display}</p>
              {prop.price_per_sqft && (
                <p className="text-xs font-semibold text-slate-500">
                  ₹{Math.round(prop.price_per_sqft).toLocaleString("en-IN")} / sq.ft
                </p>
              )}
            </div>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => {
                  if (!user) {
                    if (typeof window !== "undefined") {
                      sessionStorage.setItem("ih_pending_wishlist_id", String(prop.id));
                    }
                    router.push("/login");
                    return;
                  }
                  toggleWishlist(prop.id);
                }}
                aria-pressed={isWishlisted}
                className={`btn-outline-light !py-2 text-xs ${isWishlisted ? "!border-rose-400 !bg-rose-500 !text-white" : ""}`}
              >
                <Heart className={`h-4 w-4 ${isWishlisted ? "fill-current" : ""}`} />
                {isWishlisted ? "Saved in Wishlist" : "Save to Wishlist"}
              </button>
              <button onClick={handleShare} className="btn-outline-light !py-2 text-xs">
                <Share2 className="h-4 w-4" /> Share
              </button>
            </div>
            {/* Non-intrusive Sponsored Ad Sidebar Placement */}
            <AdSlot placement="property_detail" regionId={prop.region_id} variant="sidebar" />
          </div>
        </div>

        {/* Main Content Grid */}
        <div className="mt-8 grid gap-8 lg:grid-cols-12">
          {/* Left 8 Columns */}
          <div className="space-y-8 lg:col-span-8">
            {/* Image Gallery */}
            <div className="card-premium overflow-hidden p-3">
              <div
                className="relative h-[320px] sm:h-[460px] w-full overflow-hidden rounded-2xl bg-slate-100 select-none"
                onTouchStart={handleTouchStart}
                onTouchEnd={handleTouchEnd}
              >
                <img
                  src={resolveImageUrl(images[activeImage]?.image_url)}
                  alt={`${prop.title} - Photo ${activeImage + 1}`}
                  onError={(e) => {
                    (e.currentTarget as HTMLImageElement).src = "/placeholder-property.svg";
                  }}
                  className="h-full w-full object-cover transition-opacity duration-200"
                />
                <span
                  data-testid="gallery-image-count"
                  className="absolute right-3 top-3 rounded-full bg-slate-950/75 px-3 py-1 text-xs font-bold text-white backdrop-blur"
                >
                  {activeImage + 1} / {images.length}
                </span>
                {images.length > 1 && (
                  <>
                    <button
                      type="button"
                      onClick={prevImage}
                      aria-label="Previous photo"
                      data-testid="gallery-prev-btn"
                      className="absolute left-3 top-1/2 -translate-y-1/2 rounded-full bg-slate-950/65 p-2 text-white shadow-lg backdrop-blur transition hover:bg-slate-950/90"
                    >
                      <ChevronLeft className="h-5 w-5" />
                    </button>
                    <button
                      type="button"
                      onClick={nextImage}
                      aria-label="Next photo"
                      data-testid="gallery-next-btn"
                      className="absolute right-3 top-1/2 -translate-y-1/2 rounded-full bg-slate-950/65 p-2 text-white shadow-lg backdrop-blur transition hover:bg-slate-950/90"
                    >
                      <ChevronRight className="h-5 w-5" />
                    </button>
                  </>
                )}
              </div>
              {images.length > 1 && (
                <div className="mt-3 grid grid-cols-4 gap-2.5 sm:grid-cols-6">
                  {images.map((img: any, idx: number) => (
                    <button
                      key={img.id || idx}
                      type="button"
                      onClick={() => setActiveImage(idx)}
                      aria-label={`View photo ${idx + 1}`}
                      className={`overflow-hidden rounded-xl border-2 transition ${
                        activeImage === idx ? "border-blue-600 ring-2 ring-blue-200" : "border-transparent opacity-80 hover:opacity-100"
                      }`}
                    >
                      <img
                        src={resolveImageUrl(img.image_url)}
                        alt={`${prop.title} - Photo ${idx + 1}`}
                        onError={(e) => {
                          (e.currentTarget as HTMLImageElement).src = "/placeholder-property.svg";
                        }}
                        className="h-16 sm:h-20 w-full object-cover"
                      />
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Key Specifications */}
            <div className="card-premium p-6">
              <h2 className="text-xl font-bold text-slate-900">Property Specifications</h2>
              <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-4">
                {[
                  ...(prop.bedrooms > 0 ? [{ icon: BedDouble, label: "Bedrooms", value: `${prop.bedrooms} BHK` }] : []),
                  ...(prop.bathrooms > 0 ? [{ icon: Bath, label: "Bathrooms", value: String(prop.bathrooms) }] : []),
                  ...(prop.plot_area_sqft
                    ? [{ icon: Maximize2, label: "Plot Area", value: `${prop.plot_area_sqft} sq.ft` }]
                    : [{ icon: Maximize2, label: "Super Built-up", value: `${prop.built_up_area_sqft} sq.ft` }]),
                  ...(prop.carpet_area_sqft ? [{ icon: Maximize2, label: "Carpet Area", value: `${prop.carpet_area_sqft} sq.ft` }] : []),
                  ...(prop.plot_length_ft && prop.plot_breadth_ft
                    ? [{ icon: Maximize2, label: "Dimensions", value: `${prop.plot_length_ft} × ${prop.plot_breadth_ft} ft` }]
                    : []),
                  ...(prop.washrooms != null ? [{ icon: Bath, label: "Washrooms", value: String(prop.washrooms) }] : []),
                  { icon: Car, label: "Parking", value: `${prop.parking_count} (${prop.parking_type || "Covered"})` },
                  { icon: Compass, label: "Facing", value: prop.facing || "East" },
                  ...(prop.floor_number != null
                    ? [{ icon: Layers, label: "Floor", value: prop.total_floors ? `${prop.floor_number} of ${prop.total_floors}` : `Floor ${prop.floor_number}` }]
                    : []),
                  { icon: Calendar, label: "Building Age", value: prop.building_age || "New Building" },
                  { icon: Building, label: "Possession", value: (prop.possession_status || "ready_to_move").replace(/_/g, " ") },
                  ...(prop.project_name ? [{ icon: Building, label: "Project", value: prop.project_name }] : []),
                  ...(prop.bachelors_allowed != null ? [{ icon: CheckCircle2, label: "Bachelors", value: prop.bachelors_allowed ? "Allowed" : "Not Allowed" }] : []),
                  ...(prop.meals_included != null ? [{ icon: CheckCircle2, label: "Meals Included", value: prop.meals_included ? "Yes" : "No" }] : []),
                ].map((spec) => (
                  <div key={spec.label} className="rounded-xl border border-slate-100 bg-slate-50/80 p-3.5">
                    <spec.icon className="h-4 w-4 text-blue-600" />
                    <p className="mt-2 text-[11px] font-semibold uppercase text-slate-500">{spec.label}</p>
                    <p className="mt-0.5 text-sm font-bold capitalize text-slate-900">{spec.value}</p>
                  </div>
                ))}
              </div>

              <div className="mt-6 flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-lg font-bold text-slate-900">{t("properties.aboutProperty")}</h3>
                {locale !== "en-IN" && (
                  <button
                    type="button"
                    onClick={handleTranslateDescription}
                    disabled={translating}
                    data-testid="translate-description-btn"
                    className="rounded-lg border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-bold text-blue-700 hover:bg-blue-100 disabled:opacity-50"
                  >
                    {translating
                      ? t("common.actions.loading")
                      : translatedDesc
                      ? t("common.actions.showOriginal")
                      : t("common.actions.translate")}
                  </button>
                )}
              </div>
              {translateNotice && (
                <p className="mt-1.5 text-[11px] font-semibold text-indigo-700">{translateNotice}</p>
              )}
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{translatedDesc || prop.description}</p>
            </div>

            {/* Amenities */}
            {prop.amenities?.length > 0 && (
              <div className="card-premium p-6">
                <h2 className="text-xl font-bold text-slate-900">Amenities & Features</h2>
                <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
                  {prop.amenities.map((am: string) => (
                    <div key={am} className="flex items-center gap-2 rounded-xl border border-slate-100 bg-slate-50/70 px-3 py-2.5 text-sm font-semibold text-slate-700">
                      <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                      {am}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Nearby Landmarks */}
            <div className="card-premium p-6">
              <h2 className="text-xl font-bold text-slate-900">Nearby Landmarks & Connectivity</h2>
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                {[
                  { icon: School, title: "Schools & Education", val: prop.nearby_schools },
                  { icon: Hospital, title: "Hospitals & Healthcare", val: prop.nearby_hospitals },
                  { icon: ShoppingBag, title: "Shopping & Dining", val: prop.nearby_shopping },
                  { icon: Train, title: "Transit & Metro", val: prop.nearby_transport },
                ].map((item) => (
                  <div key={item.title} className="rounded-xl border border-slate-100 bg-slate-50/70 p-4">
                    <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                      <item.icon className="h-4 w-4 text-purple-600" /> {item.title}
                    </div>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{item.val || "Prime neighborhood connectivity"}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* Map Integration */}
            <PropertyMap
              latitude={prop.latitude}
              longitude={prop.longitude}
              title={prop.title}
              address={`${prop.locality}, ${prop.city_name}, ${prop.state_name}`}
            />
          </div>

          {/* Right 4 Columns — Sticky Action Panel */}
          <div className="space-y-6 lg:col-span-4">
            {/* Public Contact Card — Strictly Agent for Agent-Posted, Owner for Direct-Owner */}
            {publicContact && (
              <div className="card-premium p-5" data-testid="public-contact-card">
                <div className="flex items-center gap-3.5">
                  {publicContact.photo_url ? (
                    <img
                      src={publicContact.photo_url}
                      alt={publicContact.name}
                      className="h-14 w-14 rounded-full object-cover ring-2 ring-blue-100"
                    />
                  ) : (
                    <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-blue-600 to-indigo-600 text-lg font-extrabold text-white ring-2 ring-blue-100">
                      {(publicContact.name || "IH").slice(0, 2).toUpperCase()}
                    </div>
                  )}
                  <div className="min-w-0">
                    <p className="text-base font-extrabold text-slate-900 truncate" data-testid="posted-by-label">
                      {publicContact.display_label}
                    </p>
                    <p className="text-xs font-bold text-blue-600" data-testid="posted-by-role">
                      {publicContact.role_subtitle}
                    </p>
                    {publicContact.agent_code && (
                      <p className="mt-0.5 font-mono text-[11px] font-semibold text-slate-500">
                        Agent ID: {publicContact.agent_code}
                      </p>
                    )}
                    {publicContact.rating && (
                      <p className="mt-0.5 inline-flex items-center gap-1 text-xs font-bold text-amber-500">
                        <Star className="h-3.5 w-3.5 fill-current" /> {publicContact.rating} Rating
                      </p>
                    )}
                  </div>
                </div>
                {contactPhoneDisplay && (
                  <p className="mt-3 rounded-xl bg-slate-50 px-3 py-2 font-mono text-xs font-bold text-slate-700">
                    Authorized Contact: {contactPhoneDisplay}
                  </p>
                )}
                {contactTelHref || whatsappUrl ? (
                  <div className="mt-4 grid grid-cols-2 gap-2">
                    {contactTelHref && (
                      <a
                        href={contactTelHref}
                        data-testid="public-call-btn"
                        className="btn-gradient-accent !py-2.5 text-xs justify-center"
                      >
                        <Phone className="h-3.5 w-3.5" /> {contactCtaLabel}
                      </a>
                    )}
                    {whatsappUrl && (
                      <a
                        href={whatsappUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        data-testid="public-whatsapp-btn"
                        className="btn-gradient-emerald !py-2.5 text-xs justify-center"
                      >
                        <MessageCircle className="h-3.5 w-3.5" /> WhatsApp
                      </a>
                    )}
                  </div>
                ) : (
                  <p className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800">
                    Authorized contact number is currently unavailable. Please schedule a site visit below.
                  </p>
                )}
              </div>
            )}

            {/* Schedule Site Visit */}
            <div id="contact-owner" className="card-premium p-5 scroll-mt-24">
              <h3 className="text-base font-extrabold text-slate-900">Schedule a Site Visit</h3>
              <p className="mt-1 text-xs text-slate-600">
                Book an in-person property tour or contact the owner directly above.
              </p>
              <form onSubmit={handleVisitSubmit} className="mt-4 space-y-3">
                <input required placeholder="Visitor Name" value={visit.visitor_name} onChange={(e) => setVisit({ ...visit, visitor_name: e.target.value })} className="input-premium" />
                <input required type="email" placeholder="Email Address" value={visit.visitor_email} onChange={(e) => setVisit({ ...visit, visitor_email: e.target.value })} className="input-premium" />
                <input required placeholder="Phone Number" value={visit.visitor_phone} onChange={(e) => setVisit({ ...visit, visitor_phone: e.target.value })} className="input-premium" />
                <div className="grid grid-cols-2 gap-2">
                  <input required type="date" value={visit.visit_date} onChange={(e) => setVisit({ ...visit, visit_date: e.target.value })} className="input-premium" />
                  <select value={visit.time_slot} onChange={(e) => setVisit({ ...visit, time_slot: e.target.value })} className="input-premium">
                    <option value="10:00-11:00">10:00 - 11:00 AM</option>
                    <option value="11:30-12:30">11:30 - 12:30 PM</option>
                    <option value="15:00-16:00">03:00 - 04:00 PM</option>
                    <option value="16:30-17:30">04:30 - 05:30 PM</option>
                  </select>
                </div>
                <button type="submit" className="btn-gradient-primary w-full">
                  <Calendar className="h-4 w-4" /> Request Site Visit
                </button>
                {visitMsg && <p className={`text-xs font-semibold ${visitMsg.startsWith("Error") ? "text-rose-600" : "text-emerald-700"}`}>{visitMsg}</p>}
              </form>
            </div>
            {/* Non-intrusive Sponsored Ad Sidebar Placement */}
            <AdSlot placement="property_detail" regionId={prop.region_id} variant="sidebar" />
          </div>
        </div>

        {/* Similar Properties */}
        {prop.similar_properties?.length > 0 && (
          <div className="mt-16">
            <h2 className="text-2xl font-extrabold text-slate-900">Similar Properties You May Like</h2>
            <div className="mt-6 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {prop.similar_properties.map((sp: any) => (
                <PropertyCard key={sp.id} property={sp} />
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Fixed Mobile Contact Action Bar */}
      <div
        className="fixed bottom-14 inset-x-0 z-30 border-t px-3 py-2 shadow-lg backdrop-blur-md lg:hidden"
        style={{
          backgroundColor: "var(--color-card)",
          borderColor: "var(--color-border)",
        }}
      >
        <div className="mx-auto flex max-w-md items-center justify-between gap-2">
          {contactTelHref ? (
            <a href={contactTelHref} className="btn-gradient-accent flex-1 !py-2 text-xs justify-center">
              <Phone className="h-3.5 w-3.5" /> {contactCtaLabel}
            </a>
          ) : null}
          {whatsappUrl ? (
            <a href={whatsappUrl} target="_blank" rel="noopener noreferrer" className="btn-gradient-emerald flex-1 !py-2 text-xs">
              <MessageCircle className="h-3.5 w-3.5" /> WhatsApp
            </a>
          ) : null}
          <a
            href="#contact-owner"
            className="btn-gradient-primary flex-1 !py-2 text-xs"
          >
            Site Visit
          </a>
          <button
            type="button"
            aria-label={isWishlisted ? "Remove from Wishlist" : "Add to Wishlist"}
            onClick={() => {
              if (!user) {
                if (typeof window !== "undefined") {
                  sessionStorage.setItem("ih_pending_wishlist_id", String(prop.id));
                }
                router.push("/login");
                return;
              }
              toggleWishlist(prop.id);
            }}
            className={`rounded-xl border p-2 transition ${
              isWishlisted ? "border-rose-500 bg-rose-500 text-white" : ""
            }`}
            style={
              !isWishlisted
                ? {
                    borderColor: "var(--color-border)",
                    backgroundColor: "var(--color-surface)",
                    color: "var(--color-text)",
                  }
                : undefined
            }
          >
            <Heart className={`h-4 w-4 ${isWishlisted ? "fill-current" : ""}`} />
          </button>
        </div>
      </div>
    </div>
  );
}
