"use client";

import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import {
  MapPin,
  Star,
  Users,
  BedDouble,
  Bath,
  Clock,
  Calendar,
  CheckCircle2,
  ShieldCheck,
  AlertCircle,
  Loader2,
  CreditCard,
} from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import RoomGuestAllocator from "@/components/short-term/RoomGuestAllocator";

function defaultDateTimeLocal(hoursFromNow: number): string {
  const d = new Date(Date.now() + hoursFromNow * 3600 * 1000);
  d.setMinutes(0, 0, 0);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00`;
}

export default function ShortTermStayDetailPage() {
  const { slug } = useParams<{ slug: string }>();
  const { user } = useAuth();

  const [stay, setStay] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [activeImg, setActiveImg] = useState(0);

  // Booking widget state
  const [bookingMode, setBookingMode] = useState<"hourly" | "daily">("hourly");
  const [roomId, setRoomId] = useState<number | null>(null);
  const [checkIn, setCheckIn] = useState(() => defaultDateTimeLocal(2));
  const [checkOut, setCheckOut] = useState(() => defaultDateTimeLocal(4));
  const [guests, setGuests] = useState(2);
  const [roomsAllocation, setRoomsAllocation] = useState<number[]>([2]);
  const [paymentMethod, setPaymentMethod] = useState<"pay_at_property" | "online">("pay_at_property");
  const [guestName, setGuestName] = useState("");
  const [guestPhone, setGuestPhone] = useState("");
  const [guestEmail, setGuestEmail] = useState("");
  const [specialRequests, setSpecialRequests] = useState("");

  const [pricing, setPricing] = useState<any>(null);
  const [priceErr, setPriceErr] = useState("");
  const [bookingBusy, setBookingBusy] = useState(false);
  const [bookingErr, setBookingErr] = useState("");
  const [pendingOrder, setPendingOrder] = useState<any>(null);
  const [confirmedBooking, setConfirmedBooking] = useState<any>(null);

  useEffect(() => {
    if (user) {
      setGuestName((v) => v || user.full_name || "");
      setGuestPhone((v) => v || user.phone || "");
      setGuestEmail((v) => v || user.email || "");
    }
  }, [user]);

  useEffect(() => {
    if (!slug) return;
    setLoading(true);
    apiFetch(`/short-term-stays/${slug}`)
      .then((res) => {
        setStay(res);
        if (res?.rooms?.length) setRoomId(res.rooms[0].id);
      })
      .catch((e: any) => setError(e?.message || "Stay not found"))
      .finally(() => setLoading(false));
  }, [slug]);

  // Adjust default window when toggling hourly vs daily (minimum 2 hours for hourly)
  const handleModeChange = (mode: "hourly" | "daily") => {
    setBookingMode(mode);
    setCheckIn(defaultDateTimeLocal(2));
    setCheckOut(defaultDateTimeLocal(mode === "hourly" ? 4 : 26));
  };

  // Live server-side pricing & availability check with frontend 2-hour minimum guard
  useEffect(() => {
    if (!stay || !checkIn || !checkOut) return;
    setPriceErr("");
    if (bookingMode === "hourly") {
      const diffHours = (new Date(checkOut).getTime() - new Date(checkIn).getTime()) / 3600000;
      const minHrs = Math.max(2, Number(stay.min_hours || 2));
      if (!Number.isFinite(diffHours) || diffHours < minHrs) {
        setPricing(null);
        setPriceErr(`Minimum hourly booking duration is ${minHrs} hours. Please select at least ${minHrs} hours.`);
        return;
      }
    }
    const timer = setTimeout(() => {
      apiFetch(`/short-term-stays/${stay.id}/calculate-price`, {
        method: "POST",
        body: JSON.stringify({
          room_id: roomId,
          booking_mode: bookingMode,
          check_in_at: new Date(checkIn).toISOString(),
          check_out_at: new Date(checkOut).toISOString(),
          guests_count: roomsAllocation.reduce((s, g) => s + g, 0),
          rooms_allocation: roomsAllocation,
        }),
      })
        .then((res) => setPricing(res))
        .catch((err: any) => {
          setPricing(null);
          setPriceErr(err?.message || "Invalid time window");
        });
    }, 250);
    return () => clearTimeout(timer);
  }, [stay, roomId, bookingMode, checkIn, checkOut, guests, roomsAllocation]);

  const handleCreateBooking = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!stay || bookingBusy) return;
    setBookingErr("");
    setBookingBusy(true);
    try {
      let promoCampaignId: number | null = null;
      let visitorId: string | null = null;
      try {
        const cid = window.localStorage.getItem("ih_active_promo_campaign_id");
        if (cid && /^\d+$/.test(cid)) promoCampaignId = Number(cid);
        visitorId = window.localStorage.getItem("ih_visitor_id");
      } catch {
        // ignore
      }
      const res = await apiFetch("/short-term-stays/booking-requests", {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          stay_id: stay.id,
          room_id: roomId,
          booking_mode: bookingMode,
          check_in_at: new Date(checkIn).toISOString(),
          check_out_at: new Date(checkOut).toISOString(),
          guests_count: roomsAllocation.reduce((s, g) => s + g, 0),
          rooms_allocation: roomsAllocation,
          payment_method: paymentMethod,
          guest_name: guestName,
          guest_phone: guestPhone,
          guest_email: guestEmail || null,
          special_requests: specialRequests || null,
          promo_campaign_id: promoCampaignId,
          visitor_id: visitorId,
        }),
      });
      setConfirmedBooking(res.booking);
      setPendingOrder(null);
    } catch (err: any) {
      setBookingErr(err?.message || "Could not submit booking request");
    } finally {
      setBookingBusy(false);
    }
  };

  const handleSandboxVerifyPayment = async () => {
    if (!pendingOrder || bookingBusy) return;
    setBookingErr("");
    setBookingBusy(true);
    try {
      const res = await apiFetch(`/short-term-stays/bookings/${pendingOrder.booking.id}/verify-payment`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          razorpay_order_id: pendingOrder.payment_order.razorpay_order_id,
          razorpay_payment_id: `pay_sandbox_${Date.now()}`,
        }),
      });
      setConfirmedBooking(res.booking);
      setPendingOrder(null);
    } catch (err: any) {
      setBookingErr(err?.message || "Payment verification failed");
    } finally {
      setBookingBusy(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-12">
        <div className="h-96 animate-pulse rounded-3xl bg-slate-200/70" />
      </div>
    );
  }

  if (error || !stay) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center">
        <h1 className="text-2xl font-extrabold">Short-Term Stay Not Found</h1>
        <p className="mt-2 text-sm text-slate-500">{error}</p>
        <Link href="/short-term-stays" className="btn-gradient-primary mt-6">
          Back to Short-Term Stays
        </Link>
      </div>
    );
  }

  const images: string[] = stay.images?.length ? stay.images : [stay.primary_image || "/placeholder-property.svg"];

  return (
    <div className="min-h-screen bg-[var(--color-surface)] pb-16 pt-8">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        {/* Breadcrumb */}
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-semibold text-[var(--color-text-muted)]">
          <div className="flex items-center gap-2">
            <Link href="/" className="hover:text-[var(--color-primary)]">Home</Link>
            <span>/</span>
            <Link href="/short-term-stays" className="hover:text-[var(--color-primary)]">Short-Term Stays</Link>
            <span>/</span>
            <span className="text-[var(--color-text)]">{stay.locality}, Bengaluru</span>
          </div>
          <span className="font-mono">ID: {stay.stay_code}</span>
        </div>

        {/* Title Header */}
        <div className="mt-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-full bg-indigo-600 px-3 py-1 text-xs font-extrabold uppercase text-white">
              Hourly &amp; Daily Stay
            </span>
            <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-bold capitalize text-emerald-700 border border-emerald-200">
              {stay.stay_type?.replace(/_/g, " ")}
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-3 py-1 text-xs font-bold text-amber-700 border border-amber-200">
              <Star className="h-3.5 w-3.5 fill-current" /> {stay.rating?.toFixed(1)} ({stay.review_count} reviews)
            </span>
          </div>
          <h1 className="mt-3 text-2xl font-extrabold text-[var(--color-text)] sm:text-4xl">{stay.title}</h1>
          <p className="mt-1.5 flex items-center gap-1.5 text-sm text-[var(--color-text-muted)]">
            <MapPin className="h-4 w-4 text-indigo-600" />
            {stay.address || `${stay.locality}, ${stay.region_name}, Bengaluru - ${stay.pincode}`}
          </p>
        </div>

        <div className="mt-8 grid gap-8 lg:grid-cols-12">
          {/* Left 7 cols */}
          <div className="space-y-6 lg:col-span-7">
            {/* Gallery */}
            <div className="card-premium overflow-hidden p-3">
              <img
                src={resolveImageUrl(images[activeImg])}
                alt={stay.title}
                className="h-72 w-full rounded-2xl object-cover sm:h-[400px]"
              />
              {images.length > 1 && (
                <div className="mt-3 grid grid-cols-4 gap-2">
                  {images.map((url, idx) => (
                    <button
                      key={idx}
                      type="button"
                      onClick={() => setActiveImg(idx)}
                      className={`overflow-hidden rounded-xl border-2 ${
                        activeImg === idx ? "border-indigo-600" : "border-transparent opacity-75"
                      }`}
                    >
                      <img src={resolveImageUrl(url)} alt={`Photo ${idx + 1}`} className="h-16 w-full object-cover" />
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* Highlights & Description */}
            <div className="card-premium p-6 space-y-4">
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                <div className="rounded-xl bg-[var(--color-surface)] p-3 text-xs">
                  <Users className="h-4 w-4 text-indigo-600" />
                  <p className="mt-1 text-[var(--color-text-muted)]">Max Guests</p>
                  <p className="font-extrabold">{stay.max_guests} Guests</p>
                </div>
                <div className="rounded-xl bg-[var(--color-surface)] p-3 text-xs">
                  <BedDouble className="h-4 w-4 text-indigo-600" />
                  <p className="mt-1 text-[var(--color-text-muted)]">Bedrooms</p>
                  <p className="font-extrabold">{stay.bedrooms} BR</p>
                </div>
                <div className="rounded-xl bg-[var(--color-surface)] p-3 text-xs">
                  <Bath className="h-4 w-4 text-indigo-600" />
                  <p className="mt-1 text-[var(--color-text-muted)]">Bathrooms</p>
                  <p className="font-extrabold">{stay.bathrooms} Bath</p>
                </div>
                <div className="rounded-xl bg-[var(--color-surface)] p-3 text-xs">
                  <Clock className="h-4 w-4 text-indigo-600" />
                  <p className="mt-1 text-[var(--color-text-muted)]">Min Hourly</p>
                  <p className="font-extrabold">{stay.min_hours} Hours</p>
                </div>
              </div>

              <div>
                <h2 className="text-lg font-extrabold">About This Stay</h2>
                <p className="mt-2 text-sm leading-relaxed text-[var(--color-text-muted)]">{stay.description}</p>
              </div>

              {stay.amenities?.length > 0 && (
                <div>
                  <h3 className="text-base font-extrabold">Amenities</h3>
                  <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
                    {stay.amenities.map((am: string) => (
                      <div key={am} className="flex items-center gap-1.5 rounded-xl bg-[var(--color-surface)] px-3 py-2 text-xs font-semibold">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" /> {am}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Right 5 cols — Live Booking & Payment Verification Widget */}
          <div className="lg:col-span-5">
            <div className="card-premium sticky top-24 p-6 space-y-5">
              {confirmedBooking ? (
                <div className="space-y-4 text-center py-4">
                  <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-100 text-emerald-600">
                    <CheckCircle2 className="h-8 w-8" />
                  </div>
                  <h2 className="text-xl font-extrabold text-emerald-800">Booking Confirmed!</h2>
                  <p className="text-xs text-[var(--color-text-muted)]">
                    Confirmation Code: <strong className="font-mono text-slate-900">{confirmedBooking.booking_code}</strong>
                  </p>
                  <div className="rounded-xl bg-[var(--color-surface)] p-4 text-left text-xs space-y-1.5">
                    <p><strong>Room:</strong> {confirmedBooking.room_name}</p>
                    <p><strong>Mode:</strong> <span className="capitalize">{confirmedBooking.booking_mode}</span></p>
                    <p><strong>Total Paid:</strong> ₹{Math.round(confirmedBooking.total_amount_inr).toLocaleString("en-IN")}</p>
                    <p><strong>Payment ID:</strong> <span className="font-mono">{confirmedBooking.razorpay_payment_id}</span></p>
                  </div>
                  <Link href="/my-bookings" className="btn-gradient-primary w-full justify-center">
                    View in My Bookings
                  </Link>
                </div>
              ) : pendingOrder ? (
                <div className="space-y-4">
                  <div className="flex items-center gap-2 text-indigo-700">
                    <CreditCard className="h-5 w-5" />
                    <h2 className="text-lg font-extrabold">Complete Payment Verification</h2>
                  </div>
                  <div className="rounded-xl bg-[var(--color-surface)] p-4 text-xs space-y-1.5">
                    <p><strong>Booking Code:</strong> <span className="font-mono">{pendingOrder.booking.booking_code}</span></p>
                    <p><strong>Order ID:</strong> <span className="font-mono">{pendingOrder.payment_order.razorpay_order_id}</span></p>
                    <p><strong>Amount Due:</strong> <span className="text-base font-extrabold text-blue-700">₹{Math.round(pendingOrder.booking.total_amount_inr).toLocaleString("en-IN")}</span></p>
                    <p className="text-[11px] text-amber-700 font-semibold">
                      {pendingOrder.payment_order.sandbox_mode
                        ? "Sandbox Payment Mode active (razorpay_test) — click below to verify test payment."
                        : "Live Razorpay gateway enabled."}
                    </p>
                  </div>
                  {bookingErr && (
                    <p className="rounded-xl bg-rose-50 p-3 text-xs font-bold text-rose-700">{bookingErr}</p>
                  )}
                  <button
                    type="button"
                    disabled={bookingBusy}
                    onClick={handleSandboxVerifyPayment}
                    className="btn-gradient-emerald w-full justify-center"
                  >
                    {bookingBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
                    Verify Payment &amp; Confirm Booking
                  </button>
                </div>
              ) : (
                <form onSubmit={handleCreateBooking} className="space-y-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-xs font-bold uppercase text-[var(--color-text-muted)]">
                        {bookingMode === "hourly" ? "Hourly Rate" : "Daily Rate"}
                      </p>
                      <p className="text-2xl font-extrabold text-[var(--color-primary)]">
                        ₹{Math.round(bookingMode === "hourly" ? stay.hourly_rate_inr : stay.daily_rate_inr).toLocaleString("en-IN")}
                        <span className="text-xs font-semibold text-[var(--color-text-muted)]">
                          /{bookingMode === "hourly" ? "hr" : "day"}
                        </span>
                      </p>
                    </div>
                    <div className="flex rounded-xl border p-1" style={{ borderColor: "var(--color-border)" }}>
                      <button
                        type="button"
                        onClick={() => handleModeChange("hourly")}
                        className={`rounded-lg px-3 py-1.5 text-xs font-extrabold ${
                          bookingMode === "hourly" ? "bg-indigo-600 text-white" : "text-[var(--color-text-muted)]"
                        }`}
                      >
                        <Clock className="inline h-3.5 w-3.5 mr-1" /> Hourly
                      </button>
                      <button
                        type="button"
                        onClick={() => handleModeChange("daily")}
                        className={`rounded-lg px-3 py-1.5 text-xs font-extrabold ${
                          bookingMode === "daily" ? "bg-emerald-600 text-white" : "text-[var(--color-text-muted)]"
                        }`}
                      >
                        <Calendar className="inline h-3.5 w-3.5 mr-1" /> Daily
                      </button>
                    </div>
                  </div>

                  {stay.rooms?.length > 0 && (
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Select Room</label>
                      <select
                        value={roomId || ""}
                        onChange={(e) => setRoomId(Number(e.target.value))}
                        className="input-premium mt-1 text-xs"
                      >
                        {stay.rooms.map((r: any) => (
                          <option key={r.id} value={r.id}>
                            {r.room_name} (₹{Math.round(r.hourly_rate_inr)}/hr • ₹{Math.round(r.daily_rate_inr)}/day • Max {r.max_guests} guests)
                          </option>
                        ))}
                      </select>
                    </div>
                  )}

                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Check-In</label>
                      <input type="datetime-local" required value={checkIn} onChange={(e) => setCheckIn(e.target.value)} className="input-premium mt-1 text-xs" />
                    </div>
                    <div>
                      <label className="text-xs font-bold text-[var(--color-text-muted)]">Check-Out</label>
                      <input type="datetime-local" required value={checkOut} onChange={(e) => setCheckOut(e.target.value)} className="input-premium mt-1 text-xs" />
                    </div>
                  </div>

                  <div>
                    <label className="text-xs font-bold text-[var(--color-text-muted)] mb-1 block">Rooms &amp; Guests (1=₹299, 2=₹499, 3=₹699)</label>
                    <RoomGuestAllocator
                      rooms={roomsAllocation}
                      onChange={(next) => {
                        setRoomsAllocation(next);
                        setGuests(next.reduce((s, g) => s + g, 0));
                      }}
                    />
                  </div>

                  <div>
                    <label className="text-xs font-bold text-[var(--color-text-muted)] mb-1 block">Payment Preference</label>
                    <div className="grid grid-cols-2 gap-2">
                      <button
                        type="button"
                        onClick={() => setPaymentMethod("pay_at_property")}
                        className={`rounded-xl border py-2 text-xs font-bold transition ${
                          paymentMethod === "pay_at_property" ? "border-indigo-600 bg-indigo-50 text-indigo-800" : "border-[var(--color-border)]"
                        }`}
                      >
                        Pay at Property
                      </button>
                      <button
                        type="button"
                        onClick={() => setPaymentMethod("online")}
                        className={`rounded-xl border py-2 text-xs font-bold transition ${
                          paymentMethod === "online" ? "border-emerald-600 bg-emerald-50 text-emerald-800" : "border-[var(--color-border)]"
                        }`}
                      >
                        Online Payment
                      </button>
                    </div>
                  </div>

                  {/* Live Price Breakdown & Availability */}
                  {priceErr && (
                    <div className="flex items-start gap-2 rounded-xl bg-rose-50 p-3 text-xs font-semibold text-rose-700">
                      <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" /> {priceErr}
                    </div>
                  )}
                  {pricing && (
                    <div className="rounded-xl border p-3.5 text-xs space-y-1.5" style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}>
                      <div className="flex items-center justify-between">
                        <span className="font-bold">Availability</span>
                        <span className={`font-extrabold ${pricing.available ? "text-emerald-700" : "text-rose-600"}`}>
                          {pricing.available ? `Available (${pricing.available_units} unit left)` : "Sold Out for Slot"}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span>
                          Base ({pricing.booking_mode === "hourly" ? `${pricing.duration_hours} hrs` : `${pricing.duration_days} day(s)`} × ₹{pricing.unit_rate_inr})
                        </span>
                        <span className="font-semibold">₹{Math.round(pricing.base_amount_inr).toLocaleString("en-IN")}</span>
                      </div>
                      <div className="flex justify-between">
                        <span>Cleaning Fee</span>
                        <span className="font-semibold">₹{Math.round(pricing.cleaning_fee_inr).toLocaleString("en-IN")}</span>
                      </div>
                      <div className="flex justify-between">
                        <span>GST ({pricing.tax_rate_pct}%)</span>
                        <span className="font-semibold">₹{Math.round(pricing.tax_amount_inr).toLocaleString("en-IN")}</span>
                      </div>
                      <div className="flex justify-between border-t pt-2 text-sm font-extrabold" style={{ borderColor: "var(--color-border)" }}>
                        <span>Estimated Total</span>
                        <span className="text-[var(--color-primary)]">₹{Math.round(pricing.total_amount_inr).toLocaleString("en-IN")}</span>
                      </div>
                      {stay.security_deposit_inr > 0 && (
                        <p className="text-[11px] text-[var(--color-text-muted)]">
                          Refundable Security Deposit: ₹{Math.round(stay.security_deposit_inr).toLocaleString("en-IN")} (payable at check-in)
                        </p>
                      )}
                      {stay.cancellation_policy && (
                        <p className="text-[11px] text-[var(--color-text-muted)]">
                          Policy: {stay.cancellation_policy}
                        </p>
                      )}
                    </div>
                  )}

                  {!user ? (
                    <div className="rounded-xl border p-4 text-center space-y-2" style={{ borderColor: "var(--color-border)" }}>
                      <p className="text-xs font-bold">Verify your mobile number via Login / OTP to submit a booking request.</p>
                      <Link href={`/login?next=/short-term-stays/${stay.slug}`} className="btn-gradient-primary w-full justify-center text-xs">
                        Verify Mobile &amp; Request Booking
                      </Link>
                    </div>
                  ) : (
                    <>
                      <div className="grid gap-2.5 sm:grid-cols-2">
                        <input required placeholder="Guest Name *" value={guestName} onChange={(e) => setGuestName(e.target.value)} className="input-premium text-xs" />
                        <input required placeholder="Guest Mobile *" value={guestPhone} onChange={(e) => setGuestPhone(e.target.value)} className="input-premium text-xs" />
                      </div>
                      <input type="email" placeholder="Email (optional)" value={guestEmail} onChange={(e) => setGuestEmail(e.target.value)} className="input-premium text-xs" />
                      {bookingErr && (
                        <p className="rounded-xl bg-rose-50 p-3 text-xs font-bold text-rose-700">{bookingErr}</p>
                      )}
                      <button
                        type="submit"
                        disabled={bookingBusy || !pricing || !pricing.available}
                        className="btn-gradient-primary w-full justify-center disabled:opacity-50"
                      >
                        {bookingBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : "Submit Booking Request (No Upfront Payment)"}
                      </button>
                      <p className="text-center text-[11px] text-[var(--color-text-muted)]">
                        Status will be <strong>Awaiting Confirmation</strong> until verified by our hospitality team.
                      </p>
                    </>
                  )}
                </form>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
