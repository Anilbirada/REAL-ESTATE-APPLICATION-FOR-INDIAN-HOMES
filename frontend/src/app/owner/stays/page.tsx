"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Plus, Building2, ExternalLink, MapPin, Calendar } from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { BengaluruRegion, BengaluruLocality, fetchBengaluruRegions } from "@/lib/locations";
import BengaluruLocationPicker from "@/components/post-property/BengaluruLocationPicker";

export default function OwnerStaysPage() {
  const { user, loading: authLoading } = useAuth();
  const [stays, setStays] = useState<any[]>([]);
  const [bookings, setBookings] = useState<any[]>([]);
  const [regions, setRegions] = useState<BengaluruRegion[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [msg, setMsg] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [form, setForm] = useState({
    title: "",
    description: "",
    stay_type: "serviced_apartment",
    region_id: "",
    region_name: "",
    location_id: "",
    locality: "",
    pincode: "",
    address: "",
    hourly_rate_inr: "450",
    daily_rate_inr: "3000",
    min_hours: "3",
    cleaning_fee_inr: "300",
    max_guests: "2",
    bedrooms: "1",
    bathrooms: "1",
  });

  const loadOwnerData = async () => {
    try {
      const res = await apiFetch("/short-term-stays/owner/stays", { auth: true });
      setStays(res?.stays || []);
      setBookings(res?.bookings || []);
    } catch {
      setStays([]);
    }
  };

  useEffect(() => {
    fetchBengaluruRegions(false).then(setRegions).catch(() => {});
    if (user) loadOwnerData();
  }, [user]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;
    setMsg("");
    setSubmitting(true);
    try {
      await apiFetch("/short-term-stays/owner/stays", {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          title: form.title,
          description: form.description,
          stay_type: form.stay_type,
          state_name: "Karnataka",
          city_name: "Bengaluru",
          region_id: Number(form.region_id) || null,
          location_id: Number(form.location_id) || null,
          locality: form.locality,
          pincode: form.pincode,
          address: form.address,
          hourly_rate_inr: Number(form.hourly_rate_inr),
          daily_rate_inr: Number(form.daily_rate_inr),
          min_hours: Number(form.min_hours) || 3,
          cleaning_fee_inr: Number(form.cleaning_fee_inr) || 0,
          max_guests: Number(form.max_guests) || 2,
          bedrooms: Number(form.bedrooms) || 1,
          bathrooms: Number(form.bathrooms) || 1,
          amenities: ["High Speed Wi-Fi", "Air Conditioning", "24x7 Security", "Power Backup"],
        }),
      });
      setShowCreate(false);
      setMsg("Short-Term Stay listed successfully in Bengaluru!");
      await loadOwnerData();
    } catch (err: any) {
      setMsg(`Error: ${err?.message || "Failed to create stay"}`);
    } finally {
      setSubmitting(false);
    }
  };

  if (authLoading) return <div className="p-16 text-center text-sm text-slate-500">Loading host workspace...</div>;

  if (!user) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-4">
        <h1 className="text-2xl font-extrabold">Owner Short-Term Stays Dashboard</h1>
        <p className="text-sm text-[var(--color-text-muted)]">Sign in to list your Bengaluru property for hourly and daily bookings.</p>
        <Link href="/login?next=/owner/stays" className="btn-gradient-primary">Login to Host</Link>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-10">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold text-[var(--color-text)]">Owner Short-Term Stays</h1>
            <p className="text-xs text-[var(--color-text-muted)]">List and manage your Bengaluru hourly &amp; daily stays and view incoming guest bookings.</p>
          </div>
          <button type="button" onClick={() => setShowCreate((s) => !s)} className="btn-gradient-primary !py-2 text-xs">
            <Plus className="h-4 w-4" /> {showCreate ? "Close Form" : "Add New Stay"}
          </button>
        </div>

        {msg && (
          <div className={`rounded-xl px-4 py-3 text-xs font-bold ${msg.startsWith("Error") ? "bg-rose-50 text-rose-700" : "bg-emerald-50 text-emerald-700"}`}>
            {msg}
          </div>
        )}

        {showCreate && (
          <form onSubmit={handleCreate} className="card-premium p-6 space-y-5">
            <h2 className="text-lg font-extrabold">List a New Bengaluru Short-Term Stay</h2>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <label className="text-xs font-bold text-[var(--color-text-muted)]">Stay Title *</label>
                <input required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="e.g. Executive Studio Suite in Indiranagar" className="input-premium mt-1" />
              </div>
              <div>
                <label className="text-xs font-bold text-[var(--color-text-muted)]">Stay Type</label>
                <select value={form.stay_type} onChange={(e) => setForm({ ...form, stay_type: e.target.value })} className="input-premium mt-1">
                  <option value="serviced_apartment">Serviced Apartment</option>
                  <option value="studio">Boutique Studio</option>
                  <option value="boutique_room">Boutique Room</option>
                  <option value="guest_suite">Guest Suite</option>
                  <option value="homestay">Homestay</option>
                  <option value="villa_stay">Villa Stay</option>
                </select>
              </div>
              <div>
                <label className="text-xs font-bold text-[var(--color-text-muted)]">Max Guests</label>
                <input type="number" min={1} max={20} value={form.max_guests} onChange={(e) => setForm({ ...form, max_guests: e.target.value })} className="input-premium mt-1" />
              </div>
              <div>
                <label className="text-xs font-bold text-[var(--color-text-muted)]">Hourly Rate (₹/hr) *</label>
                <input required type="number" min={100} value={form.hourly_rate_inr} onChange={(e) => setForm({ ...form, hourly_rate_inr: e.target.value })} className="input-premium mt-1" />
              </div>
              <div>
                <label className="text-xs font-bold text-[var(--color-text-muted)]">Daily Rate (₹/day) *</label>
                <input required type="number" min={500} value={form.daily_rate_inr} onChange={(e) => setForm({ ...form, daily_rate_inr: e.target.value })} className="input-premium mt-1" />
              </div>
              <div className="sm:col-span-2">
                <label className="text-xs font-bold text-[var(--color-text-muted)]">Description (min 20 chars) *</label>
                <textarea required rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="input-premium mt-1" />
              </div>
            </div>

            <BengaluruLocationPicker
              regions={regions}
              regionId={form.region_id}
              locationId={form.location_id}
              locality={form.locality}
              pincode={form.pincode}
              address={form.address}
              onSelectRegion={(region_id, region_name) => setForm((f) => ({ ...f, region_id, region_name, location_id: "", locality: "" }))}
              onSelectLocality={(loc: BengaluruLocality) =>
                setForm((f) => ({ ...f, region_id: String(loc.region_id), region_name: loc.region_name, location_id: String(loc.id), locality: loc.locality, pincode: loc.pincode }))
              }
              onChangePincode={(pincode) => setForm((f) => ({ ...f, pincode }))}
              onChangeAddress={(address) => setForm((f) => ({ ...f, address }))}
            />

            <div className="flex justify-end">
              <button type="submit" disabled={submitting} className="btn-gradient-emerald">
                {submitting ? "Publishing..." : "Publish Bengaluru Stay"}
              </button>
            </div>
          </form>
        )}

        {/* Owner Stays */}
        <div className="card-premium p-6 space-y-4">
          <h2 className="flex items-center gap-2 text-base font-extrabold"><Building2 className="h-4 w-4 text-indigo-600" /> Your Stays ({stays.length})</h2>
          {stays.length === 0 ? (
            <p className="text-xs text-[var(--color-text-muted)]">You have not listed any short-term stays yet.</p>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              {stays.map((s) => (
                <div key={s.id} className="flex items-center gap-3 rounded-xl border p-3 text-xs" style={{ borderColor: "var(--color-border)" }}>
                  <img src={resolveImageUrl(s.primary_image)} alt={s.title} className="h-16 w-20 rounded-lg object-cover shrink-0" />
                  <div className="min-w-0 flex-1">
                    <Link href={`/short-term-stays/${s.slug}`} className="inline-flex items-center gap-1 font-extrabold text-[var(--color-text)] hover:text-[var(--color-primary)] truncate">
                      {s.title} <ExternalLink className="h-3 w-3 shrink-0" />
                    </Link>
                    <p className="text-[var(--color-text-muted)]"><MapPin className="inline h-3 w-3" /> {s.locality}, Bengaluru</p>
                    <p className="font-bold text-indigo-700">₹{Math.round(s.hourly_rate_inr)}/hr • ₹{Math.round(s.daily_rate_inr)}/day</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Incoming Bookings */}
        <div className="card-premium p-6 space-y-4">
          <h2 className="flex items-center gap-2 text-base font-extrabold"><Calendar className="h-4 w-4 text-emerald-600" /> Incoming Guest Bookings ({bookings.length})</h2>
          {bookings.length === 0 ? (
            <p className="text-xs text-[var(--color-text-muted)]">No bookings received yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[680px] text-left text-xs">
                <thead className="border-b bg-slate-50 uppercase text-slate-600">
                  <tr>
                    <th className="p-3">Booking</th>
                    <th className="p-3">Stay / Room</th>
                    <th className="p-3">Guest</th>
                    <th className="p-3">Window</th>
                    <th className="p-3">Amount</th>
                    <th className="p-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {bookings.map((b) => (
                    <tr key={b.id}>
                      <td className="p-3 font-mono font-bold">{b.booking_code}</td>
                      <td className="p-3">{b.stay_title}<p className="text-[10px] text-slate-500">{b.room_name}</p></td>
                      <td className="p-3">{b.guest_name}<p className="font-mono text-[10px] text-blue-700">{b.guest_phone}</p></td>
                      <td className="p-3 text-[11px]">{new Date(b.check_in_at).toLocaleString("en-IN")}</td>
                      <td className="p-3 font-bold">₹{Math.round(b.total_amount_inr).toLocaleString("en-IN")}</td>
                      <td className="p-3 capitalize font-bold">{b.status?.replace(/_/g, " ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
