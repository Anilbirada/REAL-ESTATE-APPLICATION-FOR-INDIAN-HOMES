"use client";

import React, { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import {
  MapPin, BedDouble, Bath, Maximize2, Car, Compass, Building, Layers, Calendar,
  Phone, MessageCircle, Heart, GitCompareArrows, Share2, ShieldCheck, CheckCircle2,
  School, Hospital, ShoppingBag, Train, Star, CreditCard, AlertTriangle,
} from "lucide-react";
import { apiFetch, resolveImageUrl, formatINR } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import PropertyCard from "@/components/PropertyCard";
import PropertyMap from "@/components/PropertyMap";
import AdSlot from "@/components/AdSlot";

export default function PropertyDetailPage() {
  const { slug } = useParams<{ slug: string }>();
  const router = useRouter();
  const { user, wishlistIds, compareIds, toggleWishlist, toggleCompare } = useAuth();

  const [prop, setProp] = useState<any>(null);
  const [activeImage, setActiveImage] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Forms
  const [enquiry, setEnquiry] = useState({ name: "", email: "", phone: "", message: "" });
  const [enquiryMsg, setEnquiryMsg] = useState("");
  const [visit, setVisit] = useState({
    visitor_name: "", visitor_email: "", visitor_phone: "",
    visit_date: new Date(Date.now() + 86400000 * 2).toISOString().slice(0, 10),
    time_slot: "10:00-11:00", notes: "",
  });
  const [visitMsg, setVisitMsg] = useState("");
  const [bookingOpen, setBookingOpen] = useState(false);
  const [bookingAmount, setBookingAmount] = useState("100000");
  const [bookingMsg, setBookingMsg] = useState("");
  const [activeTab, setActiveTab] = useState<"enquiry" | "visit">("enquiry");
  const [reportOpen, setReportOpen] = useState(false);
  const [reportReason, setReportReason] = useState("spam");
  const [reportMsg, setReportMsg] = useState("");

  useEffect(() => {
    if (user) {
      setEnquiry((e) => ({ ...e, name: user.full_name, email: user.email, phone: user.phone || "" }));
      setVisit((v) => ({ ...v, visitor_name: user.full_name, visitor_email: user.email, visitor_phone: user.phone || "" }));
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
  const isCompared = compareIds.includes(prop.id);

  const handleEnquirySubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setEnquiryMsg("");
    try {
      const res = await apiFetch("/enquiries", {
        method: "POST",
        body: JSON.stringify({
          property_id: prop.id,
          name: enquiry.name,
          email: enquiry.email,
          phone: enquiry.phone,
          enquiry_type: "contact_owner",
          message: enquiry.message || `I am interested in ${prop.title}. Please contact me.`,
        }),
      });
      setEnquiryMsg(`✓ ${res.message} (Lead #${res.lead_id})`);
    } catch (err: any) {
      setEnquiryMsg(`Error: ${err.message}`);
    }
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

  const handleBookingReserve = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) {
      router.push("/login");
      return;
    }
    setBookingMsg("");
    try {
      const bk = await apiFetch("/bookings", {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          property_id: prop.id,
          customer_name: user.full_name,
          customer_email: user.email,
          customer_phone: user.phone || "+91-9800000000",
          booking_amount_inr: Number(bookingAmount),
          notes: "Online booking application from property page",
        }),
      });
      // Initiate test-mode payment order
      const order = await apiFetch("/payments/create-order", {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          booking_id: bk.id,
          payment_category: "booking",
          amount_inr: Number(bookingAmount),
          payment_method: "upi",
        }),
      });
      // Verify test-mode payment using HMAC signature
      const verified = await apiFetch("/payments/verify", {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          payment_id: order.payment_id,
          provider_order_id: order.provider_order_id,
          provider_payment_id: order.test_checkout_hint.provider_payment_id,
          signature: order.test_checkout_hint.signature,
        }),
      });
      setBookingMsg(
        `✓ Booking ${bk.booking_number} reserved! Test-mode receipt ${verified.receipt_number} generated (${formatINR(verified.amount_inr)}). View in your Dashboard.`
      );
    } catch (err: any) {
      setBookingMsg(`Error: ${err.message}`);
    }
  };

  const handleShare = () => {
    if (typeof window !== "undefined") {
      navigator.clipboard?.writeText(window.location.href);
      alert("Property link copied to clipboard!");
    }
  };

  const rawContactPhone = prop.agent?.phone || prop.owner_contact_phone || "";
  const contactPhone = rawContactPhone ? rawContactPhone.replace(/[^0-9+]/g, "") : "";
  const whatsappUrl = contactPhone
    ? `https://wa.me/${contactPhone.replace("+", "")}?text=${encodeURIComponent(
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
              <button
                onClick={() => (user ? toggleCompare(prop.id) : router.push("/login"))}
                className={`btn-outline-light !py-2 text-xs ${isCompared ? "!border-purple-300 !bg-purple-50 !text-purple-700" : ""}`}
              >
                <GitCompareArrows className="h-4 w-4" />
                {isCompared ? "In Compare" : "Compare"}
              </button>
              <button onClick={handleShare} className="btn-outline-light !py-2 text-xs">
                <Share2 className="h-4 w-4" /> Share
              </button>
              <button onClick={() => setReportOpen((o) => !o)} className="btn-outline-light !py-2 text-xs text-rose-600">
                Report Listing
              </button>
            </div>
            {reportOpen && (
              <div className="mt-2 flex flex-wrap items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 p-2.5 text-xs">
                <select value={reportReason} onChange={(e) => setReportReason(e.target.value)} className="rounded-lg border border-rose-200 bg-white px-2 py-1">
                  <option value="spam">Spam / Fake Listing</option>
                  <option value="broker_as_owner">Broker Posing as Owner</option>
                  <option value="wrong_location">Wrong Location / Price</option>
                  <option value="fraud">Suspected Fraud</option>
                </select>
                <button
                  onClick={async () => {
                    try {
                      const r = await apiFetch(`/properties/${prop.id}/report`, {
                        method: "POST",
                        body: JSON.stringify({ reason: reportReason }),
                      });
                      setReportMsg(r.message);
                    } catch (e: any) {
                      setReportMsg(e.message);
                    }
                  }}
                  className="rounded-lg bg-rose-600 px-3 py-1 font-bold text-white"
                >
                  Submit Report
                </button>
                {reportMsg && <span className="font-semibold text-rose-800">{reportMsg}</span>}
              </div>
            )}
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
              <div className="relative h-[380px] sm:h-[460px] w-full overflow-hidden rounded-2xl bg-slate-100">
                <img
                  src={resolveImageUrl(images[activeImage]?.image_url)}
                  alt={images[activeImage]?.caption || prop.title}
                  className="h-full w-full object-cover"
                />
                {images[activeImage]?.caption && (
                  <div className="absolute bottom-3 left-3 rounded-xl bg-white/90 px-3 py-1.5 text-xs font-semibold text-slate-800 backdrop-blur">
                    {images[activeImage].caption}
                  </div>
                )}
              </div>
              <div className="mt-3 grid grid-cols-3 gap-3 sm:grid-cols-4">
                {images.map((img: any, idx: number) => (
                  <button
                    key={idx}
                    onClick={() => setActiveImage(idx)}
                    className={`overflow-hidden rounded-xl border-2 transition ${
                      activeImage === idx ? "border-blue-600 ring-2 ring-blue-200" : "border-transparent opacity-80 hover:opacity-100"
                    }`}
                  >
                    <img
                      src={resolveImageUrl(img.image_url)}
                      alt={img.caption || `Image ${idx + 1}`}
                      className="h-20 w-full object-cover"
                    />
                  </button>
                ))}
              </div>
            </div>

            {/* Key Specifications */}
            <div className="card-premium p-6">
              <h2 className="text-xl font-bold text-slate-900">Property Specifications</h2>
              <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-4">
                {[
                  { icon: BedDouble, label: "Bedrooms", value: prop.bedrooms ? `${prop.bedrooms} BHK` : "N/A" },
                  { icon: Bath, label: "Bathrooms", value: prop.bathrooms || "N/A" },
                  { icon: Maximize2, label: "Built-up Area", value: `${prop.built_up_area_sqft} sq.ft` },
                  { icon: Maximize2, label: "Carpet Area", value: prop.carpet_area_sqft ? `${prop.carpet_area_sqft} sq.ft` : "—" },
                  { icon: Car, label: "Parking", value: `${prop.parking_count} (${prop.parking_type || "Covered"})` },
                  { icon: Compass, label: "Facing", value: prop.facing || "East" },
                  { icon: Layers, label: "Floor", value: prop.floor_number ? `${prop.floor_number} of ${prop.total_floors}` : "Ground" },
                  { icon: Building, label: "Possession", value: prop.possession_status.replace(/_/g, " ") },
                ].map((spec) => (
                  <div key={spec.label} className="rounded-xl border border-slate-100 bg-slate-50/80 p-3.5">
                    <spec.icon className="h-4 w-4 text-blue-600" />
                    <p className="mt-2 text-[11px] font-semibold uppercase text-slate-500">{spec.label}</p>
                    <p className="mt-0.5 text-sm font-bold capitalize text-slate-900">{spec.value}</p>
                  </div>
                ))}
              </div>

              <h3 className="mt-6 text-lg font-bold text-slate-900">About This Property</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{prop.description}</p>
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
            {/* Agent / Owner Card */}
            {prop.agent && (
              <div className="card-premium p-5">
                <div className="flex items-center gap-3.5">
                  <img
                    src={prop.agent.photo_url || "/placeholder-property.svg"}
                    alt={prop.agent.full_name}
                    className="h-14 w-14 rounded-full object-cover ring-2 ring-blue-100"
                  />
                  <div>
                    <p className="text-base font-bold text-slate-900">{prop.agent.full_name}</p>
                    <p className="text-xs font-semibold text-blue-600">{prop.agent.agency_name}</p>
                    <p className="mt-0.5 inline-flex items-center gap-1 text-xs font-bold text-amber-500">
                      <Star className="h-3.5 w-3.5 fill-current" /> {prop.agent.rating} Rating
                    </p>
                  </div>
                </div>
                {(contactPhone || whatsappUrl) && (
                  <div className="mt-4 grid grid-cols-2 gap-2">
                    {contactPhone && (
                      <a href={`tel:${contactPhone}`} className="btn-gradient-accent !py-2 text-xs">
                        <Phone className="h-3.5 w-3.5" /> Call Owner
                      </a>
                    )}
                    {whatsappUrl && (
                      <a href={whatsappUrl} target="_blank" rel="noopener noreferrer" className="btn-gradient-emerald !py-2 text-xs">
                        <MessageCircle className="h-3.5 w-3.5" /> WhatsApp
                      </a>
                    )}
                  </div>
                )}
              </div>
            )}

            {/* Enquiry & Site Visit Tabs */}
            <div id="contact-owner" className="card-premium p-5 scroll-mt-24">
              <div className="grid grid-cols-2 gap-2 rounded-xl bg-slate-100 p-1">
                <button
                  onClick={() => setActiveTab("enquiry")}
                  className={`rounded-lg py-2 text-xs font-bold transition ${
                    activeTab === "enquiry" ? "bg-white text-blue-700 shadow-sm" : "text-slate-600"
                  }`}
                >
                  Send Enquiry
                </button>
                <button
                  onClick={() => setActiveTab("visit")}
                  className={`rounded-lg py-2 text-xs font-bold transition ${
                    activeTab === "visit" ? "bg-white text-blue-700 shadow-sm" : "text-slate-600"
                  }`}
                >
                  Schedule Site Visit
                </button>
              </div>

              {activeTab === "enquiry" ? (
                <form onSubmit={handleEnquirySubmit} className="mt-4 space-y-3">
                  <input required placeholder="Your Full Name" value={enquiry.name} onChange={(e) => setEnquiry({ ...enquiry, name: e.target.value })} className="input-premium" />
                  <input required type="email" placeholder="Email Address" value={enquiry.email} onChange={(e) => setEnquiry({ ...enquiry, email: e.target.value })} className="input-premium" />
                  <input required placeholder="Phone (+91...)" value={enquiry.phone} onChange={(e) => setEnquiry({ ...enquiry, phone: e.target.value })} className="input-premium" />
                  <textarea rows={3} placeholder="I'd like more details about this property..." value={enquiry.message} onChange={(e) => setEnquiry({ ...enquiry, message: e.target.value })} className="input-premium" />
                  <button type="submit" className="btn-gradient-primary w-full">Send Enquiry</button>
                  {enquiryMsg && <p className="text-xs font-semibold text-emerald-700">{enquiryMsg}</p>}
                </form>
              ) : (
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
              )}
            </div>

            {/* Online Booking Reservation (Test Mode Payment) */}
            <div className="card-premium border-blue-100 bg-gradient-to-br from-blue-50/70 to-purple-50/60 p-5">
              <h3 className="text-base font-bold text-slate-900">Reserve This Property</h3>
              <p className="mt-1 text-xs text-slate-600">
                Submit a configurable booking application with a refundable token deposit (Test Mode gateway — no real money charged).
              </p>
              {!bookingOpen ? (
                <button onClick={() => setBookingOpen(true)} className="btn-gradient-primary mt-4 w-full">
                  <CreditCard className="h-4 w-4" /> Start Booking Application
                </button>
              ) : (
                <form onSubmit={handleBookingReserve} className="mt-4 space-y-3">
                  <div>
                    <label className="text-xs font-semibold text-slate-700">Booking Token Amount (₹ INR)</label>
                    <input
                      type="number"
                      min={10000}
                      required
                      value={bookingAmount}
                      onChange={(e) => setBookingAmount(e.target.value)}
                      className="input-premium mt-1"
                    />
                  </div>
                  <button type="submit" className="btn-gradient-emerald w-full">
                    Pay Token (Test Mode) & Reserve
                  </button>
                  {bookingMsg && <p className="text-xs font-semibold text-emerald-700">{bookingMsg}</p>}
                </form>
              )}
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
          {contactPhone ? (
            <a href={`tel:${contactPhone}`} className="btn-gradient-accent flex-1 !py-2 text-xs">
              <Phone className="h-3.5 w-3.5" /> Call
            </a>
          ) : null}
          {whatsappUrl ? (
            <a href={whatsappUrl} target="_blank" rel="noopener noreferrer" className="btn-gradient-emerald flex-1 !py-2 text-xs">
              <MessageCircle className="h-3.5 w-3.5" /> WhatsApp
            </a>
          ) : null}
          <a
            href="#contact-owner"
            onClick={() => setActiveTab("enquiry")}
            className="btn-gradient-primary flex-1 !py-2 text-xs"
          >
            Send Enquiry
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
