"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Building2, Calendar, IndianRupee, CheckCircle2, ShieldAlert, ExternalLink, RefreshCw } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

export default function AdminShortTermStaysPage() {
  const { user, loading: authLoading } = useAuth();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [msg, setMsg] = useState("");

  const isAdmin = ["super_admin", "admin"].includes(user?.role || "");

  const loadData = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await apiFetch("/admin/short-term-stays", { auth: true });
      setData(res);
    } catch (err: any) {
      setError(err?.message || "Failed to load Admin Short-Term Stays dashboard.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user && isAdmin) loadData();
    else if (!authLoading) setLoading(false);
  }, [user, authLoading, isAdmin]);

  const moderate = async (stayId: number, action: string) => {
    setMsg("");
    try {
      await apiFetch(`/admin/short-term-stays/${stayId}/moderate`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({ action }),
      });
      setMsg(`Stay #${stayId} updated (${action}).`);
      await loadData();
    } catch (err: any) {
      setMsg(`Error: ${err?.message || "Moderation failed"}`);
    }
  };

  if (authLoading) return <div className="p-16 text-center text-sm text-slate-500">Loading admin panel...</div>;

  if (!user || !isAdmin) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-4">
        <h1 className="text-2xl font-extrabold text-rose-700">Admin Authorization Required</h1>
        <p className="text-sm text-[var(--color-text-muted)]">Only authorized Administrators and Super Admins can access Short-Term Stay Management.</p>
        <Link href="/login?next=/admin/short-term-stays" className="btn-gradient-primary">Admin Login</Link>
      </div>
    );
  }

  const stats = data?.stats;
  const stays: any[] = data?.stays || [];
  const bookings: any[] = data?.bookings || [];

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-10">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-indigo-800">
              Admin RBAC • Audit Logged
            </span>
            <h1 className="mt-1 text-2xl font-extrabold text-[var(--color-text)]">Admin — Short-Term Stays Management</h1>
          </div>
          <button type="button" onClick={loadData} className="btn-outline-light !py-2 text-xs">
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
        </div>

        {error && <div className="rounded-xl bg-rose-50 p-4 text-xs font-bold text-rose-700">{error}</div>}
        {msg && <div className="rounded-xl bg-emerald-50 p-3 text-xs font-bold text-emerald-700">{msg}</div>}

        {stats && (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            {[
              { label: "Total Stays", val: stats.total_stays, icon: Building2 },
              { label: "Published Stays", val: stats.published_stays, icon: CheckCircle2 },
              { label: "Total Bookings", val: stats.total_bookings, icon: Calendar },
              { label: "Confirmed Bookings", val: stats.confirmed_bookings, icon: CheckCircle2 },
              { label: "Booking Revenue", val: `₹${Math.round(stats.total_revenue_inr).toLocaleString("en-IN")}`, icon: IndianRupee },
            ].map((k) => (
              <div key={k.label} className="card-premium p-4">
                <p className="text-[11px] font-bold text-slate-500">{k.label}</p>
                <p className="mt-1.5 text-2xl font-extrabold text-slate-900">{k.val}</p>
              </div>
            ))}
          </div>
        )}

        {/* Stays Table */}
        <div className="card-premium overflow-x-auto">
          <div className="border-b p-4 font-extrabold text-sm">All Short-Term Stays ({stays.length})</div>
          <table className="w-full min-w-[820px] text-left text-xs">
            <thead className="border-b bg-slate-50 uppercase text-slate-600">
              <tr>
                <th className="p-3.5">Stay</th>
                <th className="p-3.5">Locality</th>
                <th className="p-3.5">Rates</th>
                <th className="p-3.5">Status</th>
                <th className="p-3.5 text-right">Admin Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {stays.map((s) => (
                <tr key={s.id}>
                  <td className="p-3.5">
                    <Link href={`/short-term-stays/${s.slug}`} className="inline-flex items-center gap-1 font-bold text-slate-900 hover:text-blue-600">
                      {s.title} <ExternalLink className="h-3 w-3" />
                    </Link>
                    <p className="font-mono text-[10px] text-slate-500">{s.stay_code} • {s.is_demo ? "DEMO" : "LIVE"}</p>
                  </td>
                  <td className="p-3.5">{s.locality}, Bengaluru</td>
                  <td className="p-3.5 font-bold">₹{Math.round(s.hourly_rate_inr)}/hr • ₹{Math.round(s.daily_rate_inr)}/day</td>
                  <td className="p-3.5 capitalize font-bold">{s.status}</td>
                  <td className="p-3.5 text-right space-x-1">
                    <button type="button" onClick={() => moderate(s.id, "approve")} className="rounded-lg bg-emerald-50 px-2.5 py-1 font-bold text-emerald-700 hover:bg-emerald-100">Approve</button>
                    <button type="button" onClick={() => moderate(s.id, "toggle_featured")} className="rounded-lg bg-indigo-50 px-2.5 py-1 font-bold text-indigo-700 hover:bg-indigo-100">{s.is_featured ? "Unfeature" : "Feature"}</button>
                    <button type="button" onClick={() => moderate(s.id, "suspend")} className="rounded-lg bg-rose-50 px-2.5 py-1 font-bold text-rose-700 hover:bg-rose-100"><ShieldAlert className="inline h-3 w-3" /> Suspend</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Bookings Table */}
        <div className="card-premium overflow-x-auto">
          <div className="border-b p-4 font-extrabold text-sm">Recent Bookings ({bookings.length})</div>
          <table className="w-full min-w-[780px] text-left text-xs">
            <thead className="border-b bg-slate-50 uppercase text-slate-600">
              <tr>
                <th className="p-3.5">Code</th>
                <th className="p-3.5">Stay</th>
                <th className="p-3.5">Guest &amp; Mobile</th>
                <th className="p-3.5">Mode</th>
                <th className="p-3.5">Total</th>
                <th className="p-3.5">Status / Payment</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {bookings.length === 0 ? (
                <tr><td colSpan={6} className="p-6 text-center text-slate-500">No bookings recorded yet.</td></tr>
              ) : bookings.map((b) => (
                <tr key={b.id}>
                  <td className="p-3.5 font-mono font-bold">{b.booking_code}</td>
                  <td className="p-3.5">{b.stay_title}</td>
                  <td className="p-3.5">{b.guest_name} <span className="font-mono text-blue-700">({b.guest_phone})</span></td>
                  <td className="p-3.5 capitalize">{b.booking_mode}</td>
                  <td className="p-3.5 font-bold">₹{Math.round(b.total_amount_inr).toLocaleString("en-IN")}</td>
                  <td className="p-3.5 capitalize font-bold">{b.status} • {b.payment_status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
