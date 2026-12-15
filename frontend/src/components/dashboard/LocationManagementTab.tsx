"use client";

import React, { useEffect, useState } from "react";
import { MapPin, Plus, Search, CheckCircle2, XCircle, Edit3, History } from "lucide-react";
import { apiFetch } from "@/lib/api";
import {
  BengaluruRegion,
  BengaluruLocality,
  fetchBengaluruRegions,
  fetchBengaluruLocalities,
} from "@/lib/locations";

export default function LocationManagementTab() {
  const [regions, setRegions] = useState<BengaluruRegion[]>([]);
  const [localities, setLocalities] = useState<BengaluruLocality[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [filterRegion, setFilterRegion] = useState("");
  const [searchQ, setSearchQ] = useState("");
  const [showAdd, setShowAdd] = useState(false);
  const [editing, setEditing] = useState<BengaluruLocality | null>(null);
  const [msg, setMsg] = useState("");

  const [form, setForm] = useState({
    region_id: "",
    locality: "",
    pincode: "",
    latitude: "",
    longitude: "",
    is_peripheral: false,
    is_popular: false,
  });

  const load = async () => {
    const [r, l, logs] = await Promise.all([
      fetchBengaluruRegions(false),
      fetchBengaluruLocalities({ include_inactive: true }),
      apiFetch("/admin/locations/audit-logs", { auth: true }),
    ]);
    setRegions(r || []);
    setLocalities(l || []);
    setAuditLogs(logs || []);
  };

  useEffect(() => {
    load().catch(console.error);
  }, []);

  const filtered = localities.filter((l) => {
    if (filterRegion && String(l.region_id) !== filterRegion) return false;
    if (searchQ.trim()) {
      const t = searchQ.toLowerCase();
      if (!l.locality.toLowerCase().includes(t) && !l.pincode.includes(t)) return false;
    }
    return true;
  });

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      await apiFetch("/admin/locations/localities", {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          region_id: Number(form.region_id),
          locality: form.locality,
          pincode: form.pincode,
          latitude: form.latitude ? Number(form.latitude) : null,
          longitude: form.longitude ? Number(form.longitude) : null,
          is_peripheral: form.is_peripheral,
          is_popular: form.is_popular,
        }),
      });
      setShowAdd(false);
      setForm({ region_id: "", locality: "", pincode: "", latitude: "", longitude: "", is_peripheral: false, is_popular: false });
      setMsg("Locality added successfully!");
      await load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setMsg("");
    try {
      await apiFetch(`/admin/locations/localities/${editing.id}`, {
        method: "PUT",
        auth: true,
        body: JSON.stringify({
          region_id: Number(editing.region_id),
          locality: editing.locality,
          pincode: editing.pincode,
          latitude: editing.latitude,
          longitude: editing.longitude,
          is_peripheral: editing.is_peripheral,
          is_popular: editing.is_popular,
        }),
      });
      setEditing(null);
      setMsg("Locality updated successfully!");
      await load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  const toggleActive = async (loc: BengaluruLocality) => {
    setMsg("");
    try {
      await apiFetch(`/admin/locations/localities/${loc.id}`, {
        method: "PUT",
        auth: true,
        body: JSON.stringify({ is_active: !loc.is_active }),
      });
      setMsg(`Locality '${loc.locality}' ${loc.is_active ? "deactivated" : "activated"}.`);
      await load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-bold text-slate-900">
            <MapPin className="h-5 w-5 text-blue-600" /> Settings → Bengaluru Location Management
          </h2>
          <p className="text-xs text-slate-500">
            Manage all 5 Bengaluru regions and {localities.length} localities (PIN codes, coordinates, activation, audit trail).
          </p>
        </div>
        <button onClick={() => setShowAdd((s) => !s)} className="btn-gradient-primary">
          <Plus className="h-4 w-4" /> Add Locality
        </button>
      </div>

      {msg && (
        <p className={`rounded-xl px-4 py-2.5 text-xs font-semibold ${msg.startsWith("Error") ? "bg-rose-50 text-rose-700" : "bg-emerald-50 text-emerald-700"}`}>
          {msg}
        </p>
      )}

      {/* Add Locality Form */}
      {showAdd && (
        <form onSubmit={handleCreate} className="card-premium p-5 grid gap-3 sm:grid-cols-3">
          <select required value={form.region_id} onChange={(e) => setForm({ ...form, region_id: e.target.value })} className="input-premium">
            <option value="">Select Bengaluru Region *</option>
            {regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
          <input required placeholder="Locality Name *" value={form.locality} onChange={(e) => setForm({ ...form, locality: e.target.value })} className="input-premium" />
          <input required placeholder="PIN Code (e.g. 560066) *" value={form.pincode} onChange={(e) => setForm({ ...form, pincode: e.target.value })} className="input-premium" />
          <input placeholder="Latitude (optional)" value={form.latitude} onChange={(e) => setForm({ ...form, latitude: e.target.value })} className="input-premium" />
          <input placeholder="Longitude (optional)" value={form.longitude} onChange={(e) => setForm({ ...form, longitude: e.target.value })} className="input-premium" />
          <div className="flex items-center gap-4 text-xs font-semibold text-slate-700">
            <label className="flex items-center gap-1.5">
              <input type="checkbox" checked={form.is_peripheral} onChange={(e) => setForm({ ...form, is_peripheral: e.target.checked })} /> Peripheral
            </label>
            <label className="flex items-center gap-1.5">
              <input type="checkbox" checked={form.is_popular} onChange={(e) => setForm({ ...form, is_popular: e.target.checked })} /> Popular
            </label>
          </div>
          <div className="sm:col-span-3 flex justify-end gap-2">
            <button type="button" onClick={() => setShowAdd(false)} className="btn-outline-light">Cancel</button>
            <button type="submit" className="btn-gradient-emerald">Save Locality</button>
          </div>
        </form>
      )}

      {/* Edit Modal Inline */}
      {editing && (
        <form onSubmit={handleUpdate} className="card-premium border-blue-200 bg-blue-50/40 p-5 grid gap-3 sm:grid-cols-3">
          <div className="sm:col-span-3 text-sm font-bold text-blue-900">Editing Locality: {editing.locality}</div>
          <select value={editing.region_id} onChange={(e) => setEditing({ ...editing, region_id: Number(e.target.value) })} className="input-premium">
            {regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
          <input required value={editing.locality} onChange={(e) => setEditing({ ...editing, locality: e.target.value })} className="input-premium" />
          <input required value={editing.pincode} onChange={(e) => setEditing({ ...editing, pincode: e.target.value })} className="input-premium" />
          <input type="number" step="any" value={editing.latitude ?? ""} onChange={(e) => setEditing({ ...editing, latitude: Number(e.target.value) })} placeholder="Latitude" className="input-premium" />
          <input type="number" step="any" value={editing.longitude ?? ""} onChange={(e) => setEditing({ ...editing, longitude: Number(e.target.value) })} placeholder="Longitude" className="input-premium" />
          <div className="flex items-center justify-end gap-2">
            <button type="button" onClick={() => setEditing(null)} className="btn-outline-light !py-2 text-xs">Cancel</button>
            <button type="submit" className="btn-gradient-primary !py-2 text-xs">Save Changes</button>
          </div>
        </form>
      )}

      {/* Search & Region Filter */}
      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
          <input value={searchQ} onChange={(e) => setSearchQ(e.target.value)} placeholder="Search locality name or PIN code..." className="input-premium pl-9" />
        </div>
        <select value={filterRegion} onChange={(e) => setFilterRegion(e.target.value)} className="input-premium !w-60">
          <option value="">All 5 Bengaluru Regions ({localities.length})</option>
          {regions.map((r) => (
            <option key={r.id} value={r.id}>{r.name} ({r.locality_count})</option>
          ))}
        </select>
      </div>

      {/* Localities Table */}
      <div className="card-premium overflow-x-auto max-h-[460px] overflow-y-auto">
        <table className="w-full min-w-[700px] text-left text-xs">
          <thead className="sticky top-0 border-b border-slate-100 bg-slate-50 uppercase text-slate-600">
            <tr>
              <th className="p-3">Locality</th>
              <th className="p-3">Region</th>
              <th className="p-3">PIN Code</th>
              <th className="p-3">Coordinates</th>
              <th className="p-3">Listings</th>
              <th className="p-3">Status</th>
              <th className="p-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filtered.map((loc) => (
              <tr key={loc.id} className="hover:bg-slate-50/70">
                <td className="p-3 font-bold text-slate-900">
                  {loc.locality}
                  {loc.is_peripheral && (
                    <span className="ml-1.5 rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-bold text-amber-700">Peripheral</span>
                  )}
                </td>
                <td className="p-3 text-slate-700">{loc.region_name}</td>
                <td className="p-3 font-mono text-slate-600">{loc.pincode}</td>
                <td className="p-3 font-mono text-[11px] text-slate-500">
                  {loc.latitude ? `${loc.latitude.toFixed(4)}, ${loc.longitude?.toFixed(4)}` : "—"}
                </td>
                <td className="p-3 font-bold text-blue-700">{loc.property_count}</td>
                <td className="p-3">
                  {loc.is_active ? (
                    <span className="inline-flex items-center gap-1 font-bold text-emerald-600"><CheckCircle2 className="h-3.5 w-3.5" /> Active</span>
                  ) : (
                    <span className="inline-flex items-center gap-1 font-bold text-rose-600"><XCircle className="h-3.5 w-3.5" /> Inactive</span>
                  )}
                </td>
                <td className="p-3 text-right space-x-1.5">
                  <button onClick={() => setEditing(loc)} className="rounded-lg border border-slate-200 px-2 py-1 font-semibold hover:bg-blue-50">
                    <Edit3 className="inline h-3.5 w-3.5 text-blue-600" /> Edit
                  </button>
                  <button onClick={() => toggleActive(loc)} className="rounded-lg border border-slate-200 px-2 py-1 font-semibold hover:bg-slate-50">
                    {loc.is_active ? "Deactivate" : "Activate"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Location Audit Logs */}
      <div className="card-premium p-5">
        <h3 className="flex items-center gap-2 text-sm font-bold text-slate-900">
          <History className="h-4 w-4 text-purple-600" /> Location Change Audit Logs
        </h3>
        {auditLogs.length === 0 ? (
          <p className="mt-2 text-xs text-slate-500">No location changes recorded yet.</p>
        ) : (
          <div className="mt-3 space-y-2 max-h-48 overflow-y-auto">
            {auditLogs.map((l) => (
              <div key={l.id} className="flex items-center justify-between border-b border-slate-100 pb-2 text-xs">
                <span><strong className="text-blue-700">{l.action}</strong> #{l.entity_id} — {l.details}</span>
                <span className="font-mono text-[10px] text-slate-400">{new Date(l.created_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
