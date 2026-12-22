"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Bell, Trash2, ShieldCheck, Upload, CheckCircle2, XCircle, RefreshCw } from "lucide-react";
import { apiFetch } from "@/lib/api";

export function SavedSearchesTab() {
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [name, setName] = useState("");
  const [locality, setLocality] = useState("");
  const [listingType, setListingType] = useState("buy");
  const [maxPrice, setMaxPrice] = useState("");
  const [msg, setMsg] = useState("");

  const load = async () => {
    setLoading(true);
    try {
      const res = await apiFetch("/saved-searches", { auth: true });
      setItems(res?.items || []);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    await apiFetch("/saved-searches", {
      method: "POST",
      auth: true,
      body: JSON.stringify({
        name,
        filters: {
          listing_type: listingType,
          locality: locality || undefined,
          max_price: maxPrice ? Number(maxPrice) : undefined,
        },
        notify_in_app: true,
        frequency: "daily",
      }),
    });
    setName("");
    setLocality("");
    setMaxPrice("");
    setMsg("Saved search created.");
    await load();
  };

  const toggleActive = async (s: any) => {
    await apiFetch(`/saved-searches/${s.id}`, {
      method: "PUT",
      auth: true,
      body: JSON.stringify({ is_active: !s.is_active }),
    });
    await load();
  };

  const remove = async (id: number) => {
    await apiFetch(`/saved-searches/${id}`, { method: "DELETE", auth: true });
    await load();
  };

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-extrabold">Saved Searches &amp; Property Alerts</h2>
        <p className="text-xs text-[var(--color-text-muted)]">
          Save your Bengaluru search criteria and manage alert frequency or unsubscribe anytime.
        </p>
      </div>
      {msg && <div className="rounded-xl bg-emerald-50 p-3 text-xs font-bold text-emerald-700">{msg}</div>}

      <form onSubmit={handleCreate} className="card-premium p-4 grid gap-3 sm:grid-cols-4">
        <input required placeholder="Alert Name (e.g. 2 BHK Electronic City)" value={name} onChange={(e) => setName(e.target.value)} className="input-premium text-xs sm:col-span-2" />
        <select value={listingType} onChange={(e) => setListingType(e.target.value)} className="input-premium text-xs">
          <option value="buy">Buy</option>
          <option value="rent">Rent</option>
        </select>
        <input placeholder="Bengaluru Locality" value={locality} onChange={(e) => setLocality(e.target.value)} className="input-premium text-xs" />
        <input type="number" placeholder="Max Budget (₹)" value={maxPrice} onChange={(e) => setMaxPrice(e.target.value)} className="input-premium text-xs sm:col-span-2" />
        <button type="submit" className="btn-gradient-primary !py-2 text-xs sm:col-span-2">
          <Bell className="h-3.5 w-3.5" /> Save Search Alert
        </button>
      </form>

      <div className="space-y-3">
        {loading ? (
          <p className="text-xs text-slate-500">Loading saved searches...</p>
        ) : items.length === 0 ? (
          <div className="card-premium p-6 text-center text-xs text-[var(--color-text-muted)]">No saved searches yet.</div>
        ) : (
          items.map((s) => (
            <div key={s.id} className="card-premium p-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="font-extrabold text-sm">{s.name}</p>
                <p className="text-xs text-[var(--color-text-muted)]">
                  Matching active listings: <strong>{s.match_count}</strong> • Frequency: {s.frequency}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => toggleActive(s)}
                  className={`rounded-xl px-3 py-1.5 text-xs font-bold ${
                    s.is_active ? "bg-emerald-100 text-emerald-800" : "bg-slate-200 text-slate-700"
                  }`}
                >
                  {s.is_active ? "Alerts On" : "Unsubscribed"}
                </button>
                <button type="button" onClick={() => remove(s.id)} className="rounded-xl bg-rose-50 p-2 text-rose-600">
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

export function VerificationTab({ isAdmin = false }: { isAdmin?: boolean }) {
  const [me, setMe] = useState<any>(null);
  const [adminItems, setAdminItems] = useState<any[]>([]);
  const [category, setCategory] = useState("owner_identity");
  const [docType, setDocType] = useState("Aadhaar / PAN (Masked)");
  const [mediaId, setMediaId] = useState<number | null>(null);
  const [notes, setNotes] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const load = async () => {
    try {
      const m = await apiFetch("/verifications/me", { auth: true });
      setMe(m);
      if (isAdmin) {
        const adm = await apiFetch("/admin/verifications", { auth: true });
        setAdminItems(adm?.items || []);
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    load();
  }, [isAdmin]);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setErr("");
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await apiFetch("/verifications/upload-document", { method: "POST", auth: true, body: fd });
      setMediaId(res.media_id);
      setMsg("Private verification document uploaded securely (never publicly visible).");
    } catch (ex: any) {
      setErr(ex?.message || "Upload failed.");
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      await apiFetch("/verifications/submit", {
        method: "POST",
        auth: true,
        body: JSON.stringify({ category, document_type: docType, document_media_id: mediaId, notes }),
      });
      setMsg("Verification request submitted for admin review.");
      setNotes("");
      setMediaId(null);
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Submission failed.");
    }
  };

  const review = async (id: number, status: string) => {
    await apiFetch(`/admin/verifications/${id}`, {
      method: "PATCH",
      auth: true,
      body: JSON.stringify({ status }),
    });
    setMsg(`Verification #${id} updated to ${status}.`);
    await load();
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-extrabold flex items-center gap-2">
          <ShieldCheck className="h-5 w-5 text-emerald-600" /> Account &amp; Property Verification
        </h2>
        <p className="text-xs text-[var(--color-text-muted)]">
          Mobile verification is separate from owner/agent identity and property document review. Uploaded documents are stored privately.
        </p>
      </div>

      {err && <div className="rounded-xl bg-rose-50 p-3 text-xs font-bold text-rose-700">{err}</div>}
      {msg && <div className="rounded-xl bg-emerald-50 p-3 text-xs font-bold text-emerald-700">{msg}</div>}

      {me && (
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="card-premium p-4 flex items-center justify-between">
            <span className="text-xs font-bold">Mobile Number Verified</span>
            <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-extrabold uppercase ${me.mobile_verified ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"}`}>
              {me.mobile_verified ? "Verified" : "Pending"}
            </span>
          </div>
          <div className="card-premium p-4 flex items-center justify-between">
            <span className="text-xs font-bold">Email Verified</span>
            <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-extrabold uppercase ${me.email_verified ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"}`}>
              {me.email_verified ? "Verified" : "Not Verified"}
            </span>
          </div>
        </div>
      )}

      <form onSubmit={handleSubmit} className="card-premium p-5 space-y-3">
        <h3 className="text-sm font-extrabold">Submit Identity or Property Verification</h3>
        <div className="grid gap-3 sm:grid-cols-2">
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="input-premium text-xs">
            <option value="owner_identity">Owner Identity Verification</option>
            <option value="agent_identity">Agent Identity Verification</option>
            <option value="property_documents">Property Documents Review</option>
            <option value="property_info">Property Information Review</option>
          </select>
          <input value={docType} onChange={(e) => setDocType(e.target.value)} placeholder="Document Type" className="input-premium text-xs" />
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <label className="btn-outline-light !py-2 text-xs cursor-pointer">
            <Upload className="h-3.5 w-3.5" /> {mediaId ? "Private Document Attached ✓" : "Upload Private Document (PDF/JPG/PNG)"}
            <input type="file" accept=".pdf,image/jpeg,image/png,image/webp" className="hidden" onChange={handleUpload} />
          </label>
        </div>
        <textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Additional notes for reviewer..." className="input-premium text-xs" />
        <button type="submit" className="btn-gradient-primary !py-2 text-xs">Submit for Review</button>
      </form>

      {isAdmin && (
        <div className="card-premium overflow-x-auto">
          <div className="border-b p-4 font-extrabold text-sm flex items-center justify-between">
            <span>Admin Verification Review Queue ({adminItems.length})</span>
            <button type="button" onClick={load} className="text-xs text-indigo-600 inline-flex items-center gap-1">
              <RefreshCw className="h-3.5 w-3.5" /> Refresh
            </button>
          </div>
          <table className="w-full min-w-[700px] text-left text-xs">
            <thead className="border-b bg-[var(--color-surface)] uppercase text-[var(--color-text-muted)]">
              <tr>
                <th className="p-3">Applicant</th>
                <th className="p-3">Category</th>
                <th className="p-3">Status</th>
                <th className="p-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {adminItems.map((r) => (
                <tr key={r.id}>
                  <td className="p-3">
                    <p className="font-bold">{r.user_name}</p>
                    <p className="text-[11px] text-[var(--color-text-muted)]">{r.user_phone} • {r.document_type || "No doc type"}</p>
                  </td>
                  <td className="p-3 capitalize">{r.category.replace(/_/g, " ")}</td>
                  <td className="p-3 uppercase font-bold text-[10px]">{r.status}</td>
                  <td className="p-3 text-right space-x-1">
                    <button type="button" onClick={() => review(r.id, "approved")} className="rounded-lg bg-emerald-600 px-2.5 py-1 text-[11px] font-bold text-white">Approve</button>
                    <button type="button" onClick={() => review(r.id, "correction_requested")} className="rounded-lg bg-amber-100 px-2.5 py-1 text-[11px] font-bold text-amber-800">Correction</button>
                    <button type="button" onClick={() => review(r.id, "rejected")} className="rounded-lg bg-rose-600 px-2.5 py-1 text-[11px] font-bold text-white">Reject</button>
                  </td>
                </tr>
              ))}
              {adminItems.length === 0 && (
                <tr><td colSpan={4} className="p-6 text-center text-[var(--color-text-muted)]">No verification requests yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
