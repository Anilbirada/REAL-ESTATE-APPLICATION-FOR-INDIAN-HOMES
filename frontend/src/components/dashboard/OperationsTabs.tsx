"use client";

import React, { useEffect, useState } from "react";
import {
  Calendar, CheckCircle2, FileText, Upload, Download, IndianRupee, Wrench, Bell, Shield, Heart,
} from "lucide-react";
import { apiFetch, API_V1, formatINR } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import PropertyCard from "@/components/PropertyCard";

export function SiteVisitsTab() {
  const { user } = useAuth();
  const [visits, setVisits] = useState<any[]>([]);
  const canManage = ["super_admin", "admin", "property_manager", "sales_manager", "agent"].includes(user?.role || "");

  const load = () => apiFetch("/site-visits", { auth: true }).then((r) => setVisits(r || []));
  useEffect(() => { load().catch(console.error); }, []);

  const setStatus = async (id: number, status: string) => {
    await apiFetch(`/site-visits/${id}`, { method: "PUT", auth: true, body: JSON.stringify({ status }) });
    await load();
  };

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-bold text-slate-900">Site Visit Schedule & History</h2>
      {visits.length === 0 ? (
        <div className="card-premium p-8 text-center text-sm text-slate-500">No site visits scheduled yet.</div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {visits.map((v) => (
            <div key={v.id} className="card-premium p-5">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-sm font-bold text-slate-900">{v.property_title}</h3>
                  <p className="text-xs text-slate-500">{v.property_city} • Visitor: {v.visitor_name} ({v.visitor_phone})</p>
                </div>
                <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-[11px] font-bold capitalize text-blue-700">{v.status}</span>
              </div>
              <p className="mt-3 flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                <Calendar className="h-3.5 w-3.5 text-purple-600" /> {v.visit_date} • {v.time_slot}
              </p>
              {v.feedback && <p className="mt-2 rounded-lg bg-slate-50 p-2 text-xs text-slate-600">Feedback: {v.feedback}</p>}
              {canManage && v.status !== "completed" && v.status !== "cancelled" && (
                <div className="mt-4 flex flex-wrap gap-2">
                  {v.status === "requested" && (
                    <button onClick={() => setStatus(v.id, "confirmed")} className="btn-gradient-emerald !px-3 !py-1.5 text-xs">Confirm</button>
                  )}
                  <button onClick={() => setStatus(v.id, "completed")} className="btn-gradient-primary !px-3 !py-1.5 text-xs">Mark Completed</button>
                  <button onClick={() => setStatus(v.id, "cancelled")} className="btn-outline-light !px-3 !py-1.5 text-xs text-rose-600">Cancel</button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function BookingsFinanceTab() {
  const { user } = useAuth();
  const [bookings, setBookings] = useState<any[]>([]);
  const [payments, setPayments] = useState<any[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const isStaff = ["super_admin", "admin", "property_manager", "sales_manager"].includes(user?.role || "");

  const load = async () => {
    const [b, p] = await Promise.all([
      apiFetch("/bookings", { auth: true }),
      apiFetch("/payments", { auth: true }),
    ]);
    setBookings(b || []);
    setPayments(p || []);
    if (isStaff) {
      const s = await apiFetch("/finance/summary", { auth: true });
      setSummary(s);
    }
  };
  useEffect(() => { load().catch(console.error); }, [isStaff]);

  const updateBooking = async (id: number, status: string) => {
    await apiFetch(`/bookings/${id}/status`, { method: "PUT", auth: true, body: JSON.stringify({ status }) });
    await load();
  };

  return (
    <div className="space-y-6">
      {summary && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: "Total Revenue", val: formatINR(summary.total_revenue_inr), cls: "text-emerald-700" },
            { label: "Pending Payments", val: formatINR(summary.pending_payments_inr), cls: "text-amber-600" },
            { label: "Agent Commissions", val: formatINR(summary.total_commissions_inr), cls: "text-purple-700" },
            { label: "Net Income", val: formatINR(summary.net_income_inr), cls: "text-blue-700" },
          ].map((c) => (
            <div key={c.label} className="card-premium p-4">
              <p className="text-xs font-bold uppercase text-slate-500">{c.label}</p>
              <p className={`mt-1 text-2xl font-extrabold ${c.cls}`}>{c.val}</p>
            </div>
          ))}
        </div>
      )}

      <div>
        <h2 className="text-xl font-bold text-slate-900">Property Bookings</h2>
        <div className="mt-3 card-premium overflow-x-auto">
          <table className="w-full min-w-[680px] text-left text-xs">
            <thead className="border-b border-slate-100 bg-slate-50 uppercase text-slate-600">
              <tr>
                <th className="p-3.5">Booking #</th>
                <th className="p-3.5">Property</th>
                <th className="p-3.5">Customer</th>
                <th className="p-3.5">Token / Total</th>
                <th className="p-3.5">Status</th>
                <th className="p-3.5 text-right">Workflow</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {bookings.map((b) => (
                <tr key={b.id}>
                  <td className="p-3.5 font-mono font-bold text-slate-900">{b.booking_number}</td>
                  <td className="p-3.5 font-semibold">{b.property_title}</td>
                  <td className="p-3.5">{b.customer_name}</td>
                  <td className="p-3.5">
                    <span className="font-bold text-blue-700">{formatINR(b.booking_amount_inr)}</span>
                    <span className="text-slate-400"> / {formatINR(b.total_property_price_inr)}</span>
                  </td>
                  <td className="p-3.5">
                    <span className="rounded-full bg-blue-50 px-2.5 py-0.5 font-bold capitalize text-blue-700">{b.status}</span>
                    <span className="ml-1.5 text-[10px] font-semibold uppercase text-emerald-700">({b.payment_status})</span>
                  </td>
                  <td className="p-3.5 text-right space-x-1">
                    {isStaff && b.status !== "completed" && b.status !== "cancelled" && (
                      <>
                        <button onClick={() => updateBooking(b.id, "confirmed")} className="rounded-lg bg-blue-50 px-2 py-1 font-semibold text-blue-700">Confirm</button>
                        <button onClick={() => updateBooking(b.id, "completed")} className="rounded-lg bg-emerald-50 px-2 py-1 font-semibold text-emerald-700">Complete Sale</button>
                      </>
                    )}
                    {b.status !== "cancelled" && b.status !== "completed" && (
                      <button onClick={() => updateBooking(b.id, "cancelled")} className="rounded-lg bg-rose-50 px-2 py-1 font-semibold text-rose-600">Cancel</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div>
        <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
          <IndianRupee className="h-5 w-5 text-emerald-600" /> Payment Receipts (Test Mode Gateway)
        </h2>
        <div className="mt-3 card-premium overflow-x-auto">
          <table className="w-full min-w-[600px] text-left text-xs">
            <thead className="border-b border-slate-100 bg-slate-50 uppercase text-slate-600">
              <tr>
                <th className="p-3.5">Receipt #</th>
                <th className="p-3.5">Category</th>
                <th className="p-3.5">Method</th>
                <th className="p-3.5">Amount</th>
                <th className="p-3.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {payments.map((p) => (
                <tr key={p.id}>
                  <td className="p-3.5 font-mono font-bold text-slate-900">{p.receipt_number}</td>
                  <td className="p-3.5 capitalize">{p.payment_category}</td>
                  <td className="p-3.5 uppercase">{p.payment_method || "UPI"} {p.is_test_mode && <span className="text-amber-600">(TEST)</span>}</td>
                  <td className="p-3.5 font-bold text-emerald-700">{formatINR(p.amount_inr)}</td>
                  <td className="p-3.5 capitalize font-semibold">{p.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function RentalsTab() {
  const { t } = useLanguage();
  const [templateLang, setTemplateLang] = useState("en-IN");
  const [agreements, setAgreements] = useState<any[]>([]);
  const [maintenance, setMaintenance] = useState<any[]>([]);
  const [mForm, setMForm] = useState({ rental_agreement_id: "", title: "", description: "", priority: "medium" });

  const load = async () => {
    const [a, m] = await Promise.all([
      apiFetch("/rentals/agreements", { auth: true }),
      apiFetch("/rentals/maintenance", { auth: true }),
    ]);
    setAgreements(a || []);
    setMaintenance(m || []);
    if (a?.length > 0 && !mForm.rental_agreement_id) {
      setMForm((f) => ({ ...f, rental_agreement_id: String(a[0].id) }));
    }
  };
  useEffect(() => { load().catch(console.error); }, []);

  const markPaid = async (rpId: number) => {
    await apiFetch(`/rentals/rent-payments/${rpId}/mark-paid`, { method: "POST", auth: true });
    await load();
  };

  const createMaintenance = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/rentals/maintenance", {
      method: "POST",
      auth: true,
      body: JSON.stringify({ ...mForm, rental_agreement_id: Number(mForm.rental_agreement_id) }),
    });
    setMForm((f) => ({ ...f, title: "", description: "" }));
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-bold text-slate-900">{t("rental.rentalAgreements")}</h2>
        <div className="flex items-center gap-2 text-xs">
          <label className="font-bold text-slate-600">{t("rental.agreementLanguage")}:</label>
          <select
            value={templateLang}
            onChange={(e) => setTemplateLang(e.target.value)}
            className="input-premium !py-1 !w-36 text-xs"
          >
            <option value="en-IN">English (en-IN)</option>
            <option value="kn-IN">ಕನ್ನಡ (kn-IN)</option>
            <option value="hi-IN">हिन्दी (hi-IN)</option>
          </select>
        </div>
      </div>
      <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs font-semibold text-amber-900">
        {t("rental.legalNotice")}
      </div>
      {agreements.length === 0 ? (
        <div className="card-premium p-8 text-center text-sm text-slate-500">No active rental agreements linked to your account.</div>
      ) : (
        agreements.map((a) => (
          <div key={a.id} className="card-premium p-5 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="font-mono text-xs font-bold text-blue-600">{a.agreement_number}</p>
                <h3 className="text-base font-bold text-slate-900">{a.property_title}</h3>
                <p className="text-xs text-slate-500">Tenant: {a.tenant_name} • Landlord: {a.landlord_name}</p>
              </div>
              <div className="text-right">
                <p className="text-lg font-extrabold text-blue-700">{formatINR(a.monthly_rent_inr)}/mo</p>
                <p className="text-xs text-slate-500">Deposit: {formatINR(a.security_deposit_inr)} • Valid {a.start_date} to {a.end_date}</p>
              </div>
            </div>
            <div className="grid gap-2 sm:grid-cols-2">
              {a.rent_payments?.map((rp: any) => (
                <div key={rp.id} className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5 text-xs">
                  <div>
                    <p className="font-bold text-slate-800">{rp.billing_month} (Due {rp.due_date})</p>
                    <p className="text-slate-600">{formatINR(rp.amount_inr)} • <span className="capitalize font-semibold">{rp.status}</span></p>
                  </div>
                  {rp.status !== "paid" ? (
                    <button onClick={() => markPaid(rp.id)} className="btn-gradient-emerald !px-3 !py-1 text-xs">Mark Paid</button>
                  ) : (
                    <span className="inline-flex items-center gap-1 font-bold text-emerald-600"><CheckCircle2 className="h-3.5 w-3.5" /> Paid</span>
                  )}
                </div>
              ))}
            </div>
          </div>
        ))
      )}

      {agreements.length > 0 && (
        <div className="card-premium p-5">
          <h3 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <Wrench className="h-4 w-4 text-orange-500" /> Maintenance Requests
          </h3>
          <form onSubmit={createMaintenance} className="mt-4 grid gap-3 sm:grid-cols-3">
            <input required placeholder="Issue Title (e.g. AC Servicing)" value={mForm.title} onChange={(e) => setMForm({ ...mForm, title: e.target.value })} className="input-premium" />
            <input required placeholder="Describe the issue..." value={mForm.description} onChange={(e) => setMForm({ ...mForm, description: e.target.value })} className="input-premium" />
            <button type="submit" className="btn-gradient-primary">Submit Request</button>
          </form>
          {maintenance.length > 0 && (
            <div className="mt-4 space-y-2">
              {maintenance.map((m) => (
                <div key={m.id} className="flex items-center justify-between rounded-xl bg-slate-50 px-3.5 py-2 text-xs">
                  <span><strong>{m.title}</strong> — {m.description}</span>
                  <span className="rounded-full bg-orange-50 px-2.5 py-0.5 font-bold capitalize text-orange-700">{m.status}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export function DocumentsTab() {
  const { user } = useAuth();
  const [docs, setDocs] = useState<any[]>([]);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("ownership");
  const [file, setFile] = useState<File | null>(null);
  const [msg, setMsg] = useState("");
  const isStaff = ["super_admin", "admin", "property_manager"].includes(user?.role || "");

  const load = () => apiFetch("/documents", { auth: true }).then((r) => setDocs(r || []));
  useEffect(() => { load().catch(console.error); }, []);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setMsg("");
    const fd = new FormData();
    fd.append("file", file);
    fd.append("title", title);
    fd.append("category", category);
    try {
      await apiFetch("/documents/upload", { method: "POST", auth: true, body: fd });
      setTitle("");
      setFile(null);
      setMsg("Document uploaded securely!");
      await load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  const verifyDoc = async (id: number, action: string) => {
    await apiFetch(`/documents/${id}/verify?action=${action}`, { method: "POST", auth: true });
    await load();
  };

  return (
    <div className="space-y-6">
      <h2 className="text-xl font-bold text-slate-900">Property Document Vault</h2>
      <form onSubmit={handleUpload} className="card-premium p-5 grid gap-3 sm:grid-cols-4 items-end">
        <div>
          <label className="text-xs font-semibold text-slate-600">Document Title</label>
          <input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Sale Deed Copy" className="input-premium mt-1" />
        </div>
        <div>
          <label className="text-xs font-semibold text-slate-600">Category</label>
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="input-premium mt-1">
            <option value="ownership">Ownership Document</option>
            <option value="sale_deed">Sale Deed</option>
            <option value="encumbrance_certificate">Encumbrance Certificate</option>
            <option value="rera">RERA Certificate</option>
            <option value="rental_agreement">Rental Agreement</option>
            <option value="identity_kyc">Identity KYC</option>
            <option value="booking_agreement">Booking Agreement</option>
            <option value="property_tax">Property Tax Receipt</option>
          </select>
        </div>
        <div>
          <label className="text-xs font-semibold text-slate-600">File (PDF / PNG / JPG)</label>
          <input required type="file" onChange={(e) => setFile(e.target.files?.[0] || null)} className="input-premium mt-1 !py-1.5 text-xs" />
        </div>
        <button type="submit" className="btn-gradient-primary"><Upload className="h-4 w-4" /> Upload</button>
      </form>
      {msg && <p className="text-xs font-semibold text-emerald-700">{msg}</p>}

      <div className="space-y-3">
        {docs.map((d) => (
          <div key={d.id} className="card-premium p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <FileText className="h-8 w-8 text-blue-600" />
              <div>
                <p className="text-sm font-bold text-slate-900">{d.title}</p>
                <p className="text-xs text-slate-500 capitalize">{d.category.replace(/_/g, " ")} • {d.file_name} • Status: <strong>{d.status}</strong></p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              {isStaff && d.status === "pending" && (
                <>
                  <button onClick={() => verifyDoc(d.id, "verified")} className="rounded-lg bg-emerald-50 px-3 py-1.5 text-xs font-bold text-emerald-700">Verify</button>
                  <button onClick={() => verifyDoc(d.id, "rejected")} className="rounded-lg bg-rose-50 px-3 py-1.5 text-xs font-bold text-rose-600">Reject</button>
                </>
              )}
              <a
                href={`${API_V1}/documents/${d.id}/download`}
                onClick={(e) => {
                  e.preventDefault();
                  fetch(`${API_V1}/documents/${d.id}/download`, { credentials: "include" })
                    .then((r) => r.blob())
                    .then((blob) => {
                      const url = URL.createObjectURL(blob);
                      const a = document.createElement("a");
                      a.href = url;
                      a.download = d.file_name;
                      a.click();
                    });
                }}
                className="btn-outline-light !py-1.5 text-xs"
              >
                <Download className="h-3.5 w-3.5" /> Download
              </a>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function WishlistTab() {
  const { wishlistIds } = useAuth();
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const loadWishlist = () => {
    setLoading(true);
    apiFetch("/wishlist", { auth: true })
      .then((r) => setItems(Array.isArray(r) ? r : []))
      .catch(() => setItems([]))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadWishlist();
  }, []);

  // Keep visible cards in immediate sync when a user removes a property via the Heart button
  const visibleItems = items.filter((p) => wishlistIds.includes(p.id));

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-xl font-bold text-slate-900">
          <Heart className="h-5 w-5 text-rose-500 fill-current" /> Saved Wishlist ({visibleItems.length})
        </h2>
        <a href="/properties" className="btn-outline-light !py-1.5 text-xs">
          Browse More Properties →
        </a>
      </div>
      {loading ? (
        <div className="card-premium p-8 text-center text-sm text-slate-500">Loading your saved properties...</div>
      ) : visibleItems.length === 0 ? (
        <div className="card-premium p-8 text-center text-sm text-slate-500">
          You haven&apos;t saved any properties to your wishlist yet. Click the heart icon on any property card to save it here.
        </div>
      ) : (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {visibleItems.map((p) => <PropertyCard key={p.id} property={p} />)}
        </div>
      )}
    </div>
  );
}

export function NotificationsTab() {
  const { refreshUserData } = useAuth();
  const [items, setItems] = useState<any[]>([]);
  const load = () => apiFetch("/notifications", { auth: true }).then((r) => setItems(r.items || []));
  useEffect(() => { load().catch(console.error); }, []);

  const readAll = async () => {
    await apiFetch("/notifications/read-all", { method: "POST", auth: true });
    await load();
    await refreshUserData();
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="flex items-center gap-2 text-xl font-bold text-slate-900"><Bell className="h-5 w-5 text-blue-600" /> Notification History</h2>
        <button onClick={readAll} className="btn-outline-light !py-1.5 text-xs">Mark All Read</button>
      </div>
      <div className="space-y-2.5">
        {items.map((n) => (
          <div key={n.id} className={`card-premium p-4 ${!n.is_read ? "border-blue-200 bg-blue-50/40" : ""}`}>
            <div className="flex items-center justify-between">
              <p className="text-sm font-bold text-slate-900">{n.title}</p>
              <span className="text-[11px] uppercase font-semibold text-slate-400">{n.channel}</span>
            </div>
            <p className="mt-1 text-xs text-slate-600">{n.message}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

export function AdminUsersTab() {
  const [users, setUsers] = useState<any[]>([]);
  const [logs, setLogs] = useState<any[]>([]);
  const [adminError, setAdminError] = useState("");
  const [adminSuccess, setAdminSuccess] = useState("");
  const load = async () => {
    const [u, l] = await Promise.all([
      apiFetch("/admin/users", { auth: true }),
      apiFetch("/admin/audit-logs", { auth: true }),
    ]);
    setUsers(u || []);
    setLogs(l || []);
  };
  useEffect(() => { load().catch(console.error); }, []);

  const toggleSuspend = async (u: any) => {
    setAdminError("");
    setAdminSuccess("");
    try {
      await apiFetch(`/admin/users/${u.id}`, {
        method: "PUT",
        auth: true,
        body: JSON.stringify({ is_suspended: !u.is_suspended }),
      });
      await load();
    } catch (err: any) {
      setAdminError(err?.message || "Action not permitted.");
    }
  };

  const recoverMobile = async (u: any) => {
    setAdminError("");
    setAdminSuccess("");
    const mobile = window.prompt(`Enter verified 10-digit Indian mobile (+91) for ${u.full_name}:`);
    if (!mobile) return;
    const reason = window.prompt("Enter identity verification reason (min 10 characters):");
    if (!reason || reason.trim().length < 10) {
      setAdminError("A verification reason of at least 10 characters is required.");
      return;
    }
    try {
      await apiFetch(`/admin/users/${u.id}/mobile`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({ mobile: mobile.trim(), country_code: "+91", reason: reason.trim() }),
      });
      setAdminSuccess(`Verified mobile updated for ${u.full_name}.`);
      await load();
    } catch (err: any) {
      setAdminError(err?.message || "Could not update mobile number.");
    }
  };

  return (
    <div className="space-y-6">
      <h2 className="flex items-center gap-2 text-xl font-bold text-slate-900"><Shield className="h-5 w-5 text-purple-600" /> Users & Access Control</h2>
      {adminError && (
        <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-semibold text-rose-700">
          {adminError}
        </div>
      )}
      {adminSuccess && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-semibold text-emerald-700">
          {adminSuccess}
        </div>
      )}
      <div className="card-premium overflow-x-auto">
        <table className="w-full min-w-[740px] text-left text-xs">
          <thead className="border-b border-slate-100 bg-slate-50 uppercase text-slate-600">
            <tr>
              <th className="p-3.5">Name</th>
              <th className="p-3.5">Mobile / Email</th>
              <th className="p-3.5">Role</th>
              <th className="p-3.5">OTP Status</th>
              <th className="p-3.5">Status</th>
              <th className="p-3.5 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {users.map((u) => (
              <tr key={u.id}>
                <td className="p-3.5 font-bold text-slate-900">{u.full_name}</td>
                <td className="p-3.5 text-slate-600">
                  <div className="font-semibold text-slate-800">{u.phone || "No mobile"}</div>
                  {u.email && <div className="text-[11px] text-slate-400">{u.email}</div>}
                </td>
                <td className="p-3.5"><span className="rounded-full bg-purple-50 px-2.5 py-0.5 font-bold text-purple-700">{u.role_display}</span></td>
                <td className="p-3.5">
                  {u.mobile_login_ready ? (
                    <span className="rounded-full bg-emerald-50 px-2 py-0.5 font-bold text-emerald-700">OTP Ready</span>
                  ) : (
                    <span className="rounded-full bg-amber-50 px-2 py-0.5 font-bold text-amber-700">Needs Recovery</span>
                  )}
                </td>
                <td className="p-3.5">{u.is_suspended ? <span className="text-rose-600 font-bold">Suspended</span> : <span className="text-emerald-600 font-bold">Active</span>}</td>
                <td className="p-3.5 text-right space-x-1.5">
                  <button onClick={() => recoverMobile(u)} className="rounded-lg border border-blue-200 bg-blue-50 px-2.5 py-1 font-semibold text-blue-700 hover:bg-blue-100">
                    Recover Mobile
                  </button>
                  <button onClick={() => toggleSuspend(u)} className="rounded-lg border border-slate-200 px-2.5 py-1 font-semibold hover:bg-slate-50">
                    {u.is_suspended ? "Activate" : "Suspend"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div>
        <h3 className="text-base font-bold text-slate-900">Recent Security Audit Logs</h3>
        <div className="mt-3 card-premium p-4 space-y-2 max-h-64 overflow-y-auto">
          {logs.slice(0, 20).map((l) => (
            <div key={l.id} className="flex items-center justify-between border-b border-slate-100 pb-2 text-xs">
              <span><strong className="text-blue-700">{l.action}</strong> on {l.entity_type} #{l.entity_id || "-"} {l.details ? `— ${l.details}` : ""}</span>
              <span className="font-mono text-[10px] text-slate-400">{new Date(l.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
