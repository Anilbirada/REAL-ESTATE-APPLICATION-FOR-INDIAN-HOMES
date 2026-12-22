"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Building2, Calendar, CheckCircle2, XCircle, Plus, Upload, RefreshCw, ExternalLink, AlertTriangle,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { BengaluruRegion, fetchBengaluruRegions } from "@/lib/locations";

export default function ShortTermStayAdminTab() {
  const [data, setData] = useState<any>(null);
  const [regions, setRegions] = useState<BengaluruRegion[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [showAddStay, setShowAddStay] = useState(false);

  const [stayForm, setStayForm] = useState({
    title: "",
    description: "",
    stay_type: "boutique_room",
    region_id: "",
    locality: "",
    address: "",
    pincode: "560034",
    hourly_rate_inr: "400",
    daily_rate_inr: "2600",
    min_hours: "3",
    cleaning_fee_inr: "200",
    max_guests: "2",
    bedrooms: "1",
    bathrooms: "1",
    amenities: "High Speed Wi-Fi, Air Conditioning, Attached Bathroom, 24x7 Security",
  });

  const load = async () => {
    setLoading(true);
    setErr("");
    try {
      const [res, regs] = await Promise.all([
        apiFetch("/admin/short-term-stays", { auth: true }),
        fetchBengaluruRegions(false).catch(() => []),
      ]);
      setData(res);
      setRegions(regs || []);
    } catch (e: any) {
      setErr(e?.message || "Failed to load Short-Term Stay admin data.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const updateBookingStatus = async (bookingId: number, action: "confirm" | "reject" | "cancel" | "complete") => {
    setMsg("");
    setErr("");
    try {
      await apiFetch(`/admin/short-term-stays/bookings/${bookingId}/status`, {
        method: "PATCH",
        auth: true,
        body: JSON.stringify({ action }),
      });
      setMsg(`Booking #${bookingId} marked as ${action}.`);
      await load();
    } catch (e: any) {
      setErr(e?.message || `Failed to ${action} booking.`);
    }
  };

  const moderateStay = async (stayId: number, action: string) => {
    setMsg("");
    setErr("");
    try {
      await apiFetch(`/admin/short-term-stays/${stayId}/moderate`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({ action }),
      });
      setMsg(`Stay #${stayId} updated (${action}).`);
      await load();
    } catch (e: any) {
      setErr(e?.message || "Moderation failed.");
    }
  };

  const handleUploadStayImage = async (stayId: number, e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setMsg("");
    setErr("");
    try {
      const fd = new FormData();
      fd.append("file", file);
      await apiFetch(`/admin/short-term-stays/${stayId}/upload-image`, {
        method: "POST",
        auth: true,
        body: fd,
      });
      setMsg(`Image uploaded for Stay #${stayId}.`);
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Image upload failed.");
    }
  };

  const handleCreateStay = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      await apiFetch("/admin/short-term-stays", {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          title: stayForm.title,
          description: stayForm.description,
          stay_type: stayForm.stay_type,
          region_id: stayForm.region_id ? Number(stayForm.region_id) : null,
          locality: stayForm.locality,
          address: stayForm.address,
          pincode: stayForm.pincode,
          hourly_rate_inr: Number(stayForm.hourly_rate_inr),
          daily_rate_inr: Number(stayForm.daily_rate_inr),
          min_hours: Number(stayForm.min_hours),
          cleaning_fee_inr: Number(stayForm.cleaning_fee_inr),
          max_guests: Number(stayForm.max_guests),
          bedrooms: Number(stayForm.bedrooms),
          bathrooms: Number(stayForm.bathrooms),
          amenities: stayForm.amenities.split(",").map((s) => s.trim()).filter(Boolean),
        }),
      });
      setMsg("New Bengaluru Short-Term Stay created and published.");
      setShowAddStay(false);
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to create stay.");
    }
  };

  const stats = data?.stats;
  const stays: any[] = data?.stays || [];
  const bookings: any[] = data?.bookings || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-[var(--color-text)]">Short-Term Stays &amp; Booking Requests</h2>
          <p className="text-xs text-[var(--color-text-muted)]">
            Manage Bengaluru short-stay rooms, upload room images, and manually confirm/reject customer booking requests.
          </p>
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={load} className="btn-outline-light !py-2 text-xs">
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
          <button type="button" onClick={() => setShowAddStay((s) => !s)} className="btn-gradient-primary !py-2 text-xs">
            <Plus className="h-3.5 w-3.5" /> Add Room / Stay
          </button>
        </div>
      </div>

      {err && <div className="rounded-xl bg-rose-50 p-3 text-xs font-bold text-rose-700">{err}</div>}
      {msg && <div className="rounded-xl bg-emerald-50 p-3 text-xs font-bold text-emerald-700">{msg}</div>}

      {stats && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {[
            { label: "Total Rooms", val: stats.total_rooms ?? 0 },
            { label: "Active Rooms", val: stats.active_rooms ?? 0 },
            { label: "Awaiting Confirm", val: stats.awaiting_confirmation ?? 0 },
            { label: "Confirmed", val: stats.confirmed_bookings ?? 0 },
            { label: "Cancelled/Rej.", val: (stats.cancelled_bookings ?? 0) + (stats.rejected_bookings ?? 0) },
            { label: "Completed", val: stats.completed_bookings ?? 0 },
          ].map((k) => (
            <div key={k.label} className="card-premium p-3.5">
              <p className="text-[10px] font-bold uppercase text-[var(--color-text-muted)]">{k.label}</p>
              <p className="mt-1 text-xl font-extrabold text-[var(--color-text)]">{k.val}</p>
            </div>
          ))}
        </div>
      )}

      {showAddStay && (
        <form onSubmit={handleCreateStay} className="card-premium p-5 space-y-3">
          <h3 className="text-sm font-extrabold">Add Bengaluru Short-Term Stay Room</h3>
          <div className="grid gap-3 sm:grid-cols-3">
            <input required placeholder="Stay / Room Title *" value={stayForm.title} onChange={(e) => setStayForm({ ...stayForm, title: e.target.value })} className="input-premium text-xs sm:col-span-2" />
            <select value={stayForm.region_id} onChange={(e) => setStayForm({ ...stayForm, region_id: e.target.value })} className="input-premium text-xs">
              <option value="">Select Bengaluru Zone</option>
              {regions.map((r) => (
                <option key={r.id} value={r.id}>{r.name}</option>
              ))}
            </select>
            <input required placeholder="Locality (e.g. Indiranagar) *" value={stayForm.locality} onChange={(e) => setStayForm({ ...stayForm, locality: e.target.value })} className="input-premium text-xs" />
            <input required placeholder="Address *" value={stayForm.address} onChange={(e) => setStayForm({ ...stayForm, address: e.target.value })} className="input-premium text-xs sm:col-span-2" />
            <input required type="number" placeholder="Hourly Rate (₹) *" value={stayForm.hourly_rate_inr} onChange={(e) => setStayForm({ ...stayForm, hourly_rate_inr: e.target.value })} className="input-premium text-xs" />
            <input required type="number" placeholder="Daily Rate (₹) *" value={stayForm.daily_rate_inr} onChange={(e) => setStayForm({ ...stayForm, daily_rate_inr: e.target.value })} className="input-premium text-xs" />
            <input required type="number" placeholder="Max Guests" value={stayForm.max_guests} onChange={(e) => setStayForm({ ...stayForm, max_guests: e.target.value })} className="input-premium text-xs" />
            <textarea required rows={2} placeholder="Room Description (min 20 chars) *" value={stayForm.description} onChange={(e) => setStayForm({ ...stayForm, description: e.target.value })} className="input-premium text-xs sm:col-span-3" />
          </div>
          <button type="submit" className="btn-gradient-primary !py-2 text-xs">Publish Short-Term Stay</button>
        </form>
      )}

      {/* Booking Requests Queue */}
      <div className="card-premium overflow-x-auto">
        <div className="border-b p-4 font-extrabold text-sm flex items-center gap-2">
          <Calendar className="h-4 w-4 text-indigo-600" /> Booking Requests Queue ({bookings.length})
        </div>
        <table className="w-full min-w-[820px] text-left text-xs">
          <thead className="border-b bg-[var(--color-surface)] uppercase text-[var(--color-text-muted)]">
            <tr>
              <th className="p-3">Code / Guest</th>
              <th className="p-3">Room &amp; Stay</th>
              <th className="p-3">Slot &amp; Guests</th>
              <th className="p-3">Total</th>
              <th className="p-3">Status</th>
              <th className="p-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {bookings.map((b) => (
              <tr key={b.id}>
                <td className="p-3">
                  <p className="font-bold">{b.booking_code}</p>
                  <p className="text-[11px]">{b.guest_name} • {b.guest_phone}</p>
                </td>
                <td className="p-3">
                  <p className="font-bold">{b.stay_title}</p>
                  <p className="text-[11px] text-[var(--color-text-muted)]">{b.room_name} ({b.stay_locality})</p>
                </td>
                <td className="p-3 text-[11px]">
                  <p>{new Date(b.check_in_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}</p>
                  <p className="text-[var(--color-text-muted)]">
                    {b.booking_mode === "hourly" ? `${b.duration_hours} hrs` : `${b.duration_days} day(s)`} • {b.guests_count} guest(s)
                  </p>
                  {b.overlapping_pending_count > 0 && (
                    <span className="mt-1 inline-flex items-center gap-1 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-800">
                      <AlertTriangle className="h-3 w-3" /> {b.overlapping_pending_count} overlapping pending req
                    </span>
                  )}
                </td>
                <td className="p-3 font-bold">₹{Math.round(b.total_amount_inr).toLocaleString("en-IN")}</td>
                <td className="p-3">
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-slate-800">
                    {b.status.replace(/_/g, " ")}
                  </span>
                </td>
                <td className="p-3 text-right space-x-1">
                  {(b.status === "awaiting_confirmation" || b.status === "request_submitted") && (
                    <>
                      <button
                        type="button"
                        onClick={() => updateBookingStatus(b.id, "confirm")}
                        className="rounded-lg bg-emerald-600 px-2.5 py-1 text-[11px] font-bold text-white"
                      >
                        Confirm
                      </button>
                      <button
                        type="button"
                        onClick={() => updateBookingStatus(b.id, "reject")}
                        className="rounded-lg bg-rose-600 px-2.5 py-1 text-[11px] font-bold text-white"
                      >
                        Reject
                      </button>
                    </>
                  )}
                  {b.status === "confirmed" && (
                    <>
                      <button
                        type="button"
                        onClick={() => updateBookingStatus(b.id, "complete")}
                        className="rounded-lg bg-indigo-600 px-2.5 py-1 text-[11px] font-bold text-white"
                      >
                        Complete
                      </button>
                      <button
                        type="button"
                        onClick={() => updateBookingStatus(b.id, "cancel")}
                        className="rounded-lg bg-slate-200 px-2.5 py-1 text-[11px] font-bold text-slate-800"
                      >
                        Cancel
                      </button>
                    </>
                  )}
                </td>
              </tr>
            ))}
            {bookings.length === 0 && (
              <tr>
                <td colSpan={6} className="p-6 text-center text-[var(--color-text-muted)]">No booking requests yet.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Stays & Rooms Inventory */}
      <div className="card-premium overflow-x-auto">
        <div className="border-b p-4 font-extrabold text-sm flex items-center gap-2">
          <Building2 className="h-4 w-4 text-indigo-600" /> Stays &amp; Rooms Inventory ({stays.length})
        </div>
        <table className="w-full min-w-[780px] text-left text-xs">
          <thead className="border-b bg-[var(--color-surface)] uppercase text-[var(--color-text-muted)]">
            <tr>
              <th className="p-3">Stay</th>
              <th className="p-3">Locality</th>
              <th className="p-3">Rates</th>
              <th className="p-3">Status</th>
              <th className="p-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {stays.map((s) => (
              <tr key={s.id}>
                <td className="p-3">
                  <Link href={`/short-term-stays/${s.slug}`} className="inline-flex items-center gap-1 font-bold hover:text-indigo-600">
                    {s.title} <ExternalLink className="h-3 w-3" />
                  </Link>
                  <p className="text-[11px] text-[var(--color-text-muted)]">{s.rooms?.length || 0} room type(s)</p>
                </td>
                <td className="p-3">{s.locality}, {s.region_name || "Bengaluru"}</td>
                <td className="p-3">₹{s.hourly_rate_inr}/hr • ₹{s.daily_rate_inr}/day</td>
                <td className="p-3 uppercase font-bold text-[10px]">{s.status}</td>
                <td className="p-3 text-right space-x-1">
                  <label className="inline-flex cursor-pointer items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-bold">
                    <Upload className="h-3 w-3" /> Photo
                    <input type="file" accept="image/jpeg,image/png,image/webp,image/avif" className="hidden" onChange={(e) => handleUploadStayImage(s.id, e)} />
                  </label>
                  <button type="button" onClick={() => moderateStay(s.id, s.status === "published" ? "suspend" : "approve")} className="rounded-lg bg-slate-100 px-2 py-1 text-[11px] font-bold text-slate-800">
                    {s.status === "published" ? "Disable" : "Enable"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
