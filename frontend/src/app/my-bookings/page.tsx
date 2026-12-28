"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Calendar, Clock, MapPin, CheckCircle2, XCircle, ExternalLink } from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";

export default function MyBookingsPage() {
  const { user, loading: authLoading } = useAuth();
  const { t } = useLanguage();
  const [bookings, setBookings] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");

  const loadBookings = async () => {
    setLoading(true);
    try {
      const res = await apiFetch("/short-term-stays/my-bookings", { auth: true });
      setBookings(Array.isArray(res) ? res : []);
    } catch {
      setBookings([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user) loadBookings();
    else if (!authLoading) setLoading(false);
  }, [user, authLoading]);

  const handleCancel = async (id: number) => {
    const reason = window.prompt("Reason for cancellation (optional):") ?? "";
    setMsg("");
    try {
      await apiFetch(`/short-term-stays/bookings/${id}/cancel`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({ reason: reason || "Cancelled by guest" }),
      });
      setMsg("Booking cancelled successfully.");
      await loadBookings();
    } catch (err: any) {
      setMsg(`Error: ${err?.message || "Cancellation failed"}`);
    }
  };

  if (authLoading) return <div className="p-16 text-center text-sm text-slate-500">{t("common.actions.loading")}</div>;

  if (!user) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-4">
        <h1 className="text-2xl font-extrabold">{t("pages.bookings.title")}</h1>
        <p className="text-sm text-[var(--color-text-muted)]">{t("validation.loginRequired")}</p>
        <Link href="/login?next=/my-bookings" className="btn-gradient-primary">{t("common.nav.login")}</Link>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-10">
      <div className="mx-auto max-w-5xl px-4 sm:px-6 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold text-[var(--color-text)]">{t("pages.bookings.title")}</h1>
            <p className="text-xs text-[var(--color-text-muted)]">{t("pages.bookings.subtitle")}</p>
          </div>
          <Link href="/short-term-stays" className="btn-gradient-primary !py-2 text-xs">{t("pages.bookings.exploreStays")}</Link>
        </div>

        {msg && (
          <div className={`rounded-xl px-4 py-3 text-xs font-bold ${msg.startsWith("Error") ? "bg-rose-50 text-rose-700" : "bg-emerald-50 text-emerald-700"}`}>
            {msg}
          </div>
        )}

        {loading ? (
          <div className="card-premium p-10 text-center text-sm text-slate-500">{t("common.actions.loading")}</div>
        ) : bookings.length === 0 ? (
          <div className="card-premium p-12 text-center space-y-3">
            <p className="text-base font-bold">{t("pages.bookings.noBookings")}</p>
            <Link href="/short-term-stays" className="btn-gradient-primary text-xs">{t("pages.bookings.exploreStays")}</Link>
          </div>
        ) : (
          <div className="space-y-4">
            {bookings.map((b) => (
              <div key={b.id} className="card-premium p-5 flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-start gap-4">
                  <img
                    src={resolveImageUrl(b.stay_image)}
                    alt={b.stay_title}
                    className="h-20 w-28 rounded-xl object-cover border shrink-0"
                  />
                  <div className="space-y-1 text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono font-extrabold text-blue-700">{b.booking_code}</span>
                      <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-extrabold uppercase ${
                        b.status === "confirmed" ? "bg-emerald-100 text-emerald-800" :
                        b.status === "cancelled" ? "bg-rose-100 text-rose-800" : "bg-amber-100 text-amber-800"
                      }`}>
                        {b.status?.replace(/_/g, " ")}
                      </span>
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold uppercase text-slate-700">
                        Payment: {b.payment_status}
                      </span>
                    </div>
                    <Link href={`/short-term-stays/${b.stay_slug}`} className="inline-flex items-center gap-1 text-base font-extrabold text-[var(--color-text)] hover:text-[var(--color-primary)]">
                      {b.stay_title} <ExternalLink className="h-3.5 w-3.5" />
                    </Link>
                    <p className="text-[var(--color-text-muted)]">
                      <MapPin className="inline h-3.5 w-3.5 mr-1" />{b.stay_locality}, Bengaluru • Room: <strong>{b.room_name}</strong>
                    </p>
                    <p className="text-[var(--color-text-muted)]">
                      {b.booking_mode === "hourly" ? <Clock className="inline h-3.5 w-3.5 mr-1" /> : <Calendar className="inline h-3.5 w-3.5 mr-1" />}
                      {new Date(b.check_in_at).toLocaleString("en-IN")} → {new Date(b.check_out_at).toLocaleString("en-IN")}
                    </p>
                  </div>
                </div>
                <div className="flex flex-row items-center justify-between gap-3 sm:flex-col sm:items-end">
                  <p className="text-lg font-extrabold text-[var(--color-primary)]">
                    ₹{Math.round(b.total_amount_inr).toLocaleString("en-IN")}
                  </p>
                  {b.status !== "cancelled" && b.status !== "completed" && (
                    <button
                      type="button"
                      onClick={() => handleCancel(b.id)}
                      className="inline-flex items-center gap-1 rounded-lg bg-rose-50 px-3 py-1.5 text-xs font-bold text-rose-700 hover:bg-rose-100"
                    >
                      <XCircle className="h-3.5 w-3.5" /> Cancel
                    </button>
                  )}
                  {b.status === "confirmed" && (
                    <span className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Confirmed
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
