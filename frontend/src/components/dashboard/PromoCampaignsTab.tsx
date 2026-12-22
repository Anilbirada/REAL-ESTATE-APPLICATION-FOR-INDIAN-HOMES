"use client";

import React, { useEffect, useState } from "react";
import {
  Sparkles, Plus, Upload, Eye, Trash2, CheckCircle2, PauseCircle, BarChart3, RefreshCw, X,
} from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";

export default function PromoCampaignsTab() {
  const [campaigns, setCampaigns] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [previewCampaign, setPreviewCampaign] = useState<any | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [uploading, setUploading] = useState(false);

  const [form, setForm] = useState({
    name: "",
    label: "SHORT-TERM STAY",
    headline: "NEED A COMFORTABLE ROOM FOR A FEW HOURS?",
    description:
      "Find clean and comfortable short-stay rooms in Bengaluru. Choose hourly, day-wise or overnight accommodation according to your requirements.",
    highlightsText: "Hourly Stays, Day-use Rooms, Daily Stays, Convenient Bengaluru Locations",
    cta_text: "CHECK ROOMS & AVAILABILITY",
    cta_url: "/short-term-stays",
    primary_image_url: "",
    is_representative_imagery: true,
    target_pages: "/, /properties, /properties/bengaluru",
    priority: 10,
    is_active: false,
  });

  const load = async () => {
    setLoading(true);
    setErr("");
    try {
      const res = await apiFetch("/admin/promo-popups", { auth: true });
      setCampaigns(res?.items || []);
    } catch (e: any) {
      setErr(e?.message || "Failed to load promotional campaigns.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleUploadImage = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setErr("");
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await apiFetch("/admin/promo-popups/upload-image", {
        method: "POST",
        auth: true,
        body: fd,
      });
      setForm((f) => ({ ...f, primary_image_url: res.url, is_representative_imagery: false }));
      setMsg("Campaign image uploaded and saved persistently.");
    } catch (e: any) {
      setErr(e?.message || "Image upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    const payload = {
      name: form.name,
      label: form.label,
      headline: form.headline,
      description: form.description,
      highlights: form.highlightsText.split(",").map((s) => s.trim()).filter(Boolean),
      cta_text: form.cta_text,
      cta_url: form.cta_url,
      primary_image_url: form.primary_image_url || null,
      gallery_images: form.primary_image_url ? [form.primary_image_url] : [],
      is_representative_imagery: form.is_representative_imagery,
      target_pages: form.target_pages.split(",").map((s) => s.trim()).filter(Boolean),
      priority: Number(form.priority) || 10,
      is_active: form.is_active,
    };
    try {
      if (editingId) {
        await apiFetch(`/admin/promo-popups/${editingId}`, {
          method: "PUT",
          auth: true,
          body: JSON.stringify(payload),
        });
        setMsg("Promotional campaign updated.");
      } else {
        await apiFetch("/admin/promo-popups", {
          method: "POST",
          auth: true,
          body: JSON.stringify(payload),
        });
        setMsg("Promotional campaign created.");
      }
      setShowForm(false);
      setEditingId(null);
      await load();
    } catch (e: any) {
      setErr(e?.message || "Failed to save campaign.");
    }
  };

  const toggleActive = async (c: any) => {
    setMsg("");
    setErr("");
    try {
      await apiFetch(`/admin/promo-popups/${c.id}`, {
        method: "PUT",
        auth: true,
        body: JSON.stringify({ is_active: !c.is_active }),
      });
      setMsg(`Campaign "${c.name}" ${!c.is_active ? "activated" : "paused"}.`);
      await load();
    } catch (e: any) {
      setErr(e?.message || "Toggle failed.");
    }
  };

  const deleteCampaign = async (id: number) => {
    if (!confirm("Delete this promotional campaign permanently?")) return;
    try {
      await apiFetch(`/admin/promo-popups/${id}`, { method: "DELETE", auth: true });
      setMsg("Campaign deleted.");
      await load();
    } catch (e: any) {
      setErr(e?.message || "Delete failed.");
    }
  };

  const startEdit = (c: any) => {
    setEditingId(c.id);
    setForm({
      name: c.name || "",
      label: c.label || "SHORT-TERM STAY",
      headline: c.headline || "",
      description: c.description || "",
      highlightsText: (c.highlights || []).join(", "),
      cta_text: c.cta_text || "CHECK ROOMS & AVAILABILITY",
      cta_url: c.cta_url || "/short-term-stays",
      primary_image_url: c.primary_image_url || "",
      is_representative_imagery: Boolean(c.is_representative_imagery),
      target_pages: (c.target_pages || []).join(", "),
      priority: c.priority || 10,
      is_active: Boolean(c.is_active),
    });
    setShowForm(true);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-[var(--color-text)]">
            Promotional Popups &amp; Funnel Analytics
          </h2>
          <p className="text-xs text-[var(--color-text-muted)]">
            Manage Short-Term Stay promotional popups, targeting rules, live previews, and real DB-backed conversion rates.
          </p>
        </div>
        <div className="flex gap-2">
          <button type="button" onClick={load} className="btn-outline-light !py-2 text-xs">
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
          <button
            type="button"
            onClick={() => {
              setEditingId(null);
              setShowForm((s) => !s);
            }}
            className="btn-gradient-primary !py-2 text-xs"
          >
            <Plus className="h-3.5 w-3.5" /> New Campaign
          </button>
        </div>
      </div>

      {err && <div className="rounded-xl bg-rose-50 p-3 text-xs font-bold text-rose-700">{err}</div>}
      {msg && <div className="rounded-xl bg-emerald-50 p-3 text-xs font-bold text-emerald-700">{msg}</div>}

      {showForm && (
        <form onSubmit={handleSave} className="card-premium p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-extrabold">{editingId ? "Edit Campaign" : "Create Promotional Popup Campaign"}</h3>
            <button type="button" onClick={() => setShowForm(false)} className="text-xs text-slate-500 hover:underline">
              Cancel
            </button>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="text-[11px] font-bold">Campaign Name *</label>
              <input
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                className="input-premium mt-1 text-xs"
                placeholder="e.g. Bengaluru Short-Term Stay Promo"
              />
            </div>
            <div>
              <label className="text-[11px] font-bold">Small Label</label>
              <input
                value={form.label}
                onChange={(e) => setForm({ ...form, label: e.target.value })}
                className="input-premium mt-1 text-xs"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="text-[11px] font-bold">Headline *</label>
              <input
                required
                value={form.headline}
                onChange={(e) => setForm({ ...form, headline: e.target.value })}
                className="input-premium mt-1 text-xs"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="text-[11px] font-bold">Description *</label>
              <textarea
                required
                rows={2}
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                className="input-premium mt-1 text-xs"
              />
            </div>
            <div>
              <label className="text-[11px] font-bold">Highlights (comma-separated)</label>
              <input
                value={form.highlightsText}
                onChange={(e) => setForm({ ...form, highlightsText: e.target.value })}
                className="input-premium mt-1 text-xs"
              />
            </div>
            <div>
              <label className="text-[11px] font-bold">Target Pages (comma-separated)</label>
              <input
                value={form.target_pages}
                onChange={(e) => setForm({ ...form, target_pages: e.target.value })}
                className="input-premium mt-1 text-xs"
              />
            </div>
            <div>
              <label className="text-[11px] font-bold">CTA Text</label>
              <input
                value={form.cta_text}
                onChange={(e) => setForm({ ...form, cta_text: e.target.value })}
                className="input-premium mt-1 text-xs"
              />
            </div>
            <div>
              <label className="text-[11px] font-bold">CTA Destination URL</label>
              <input
                value={form.cta_url}
                onChange={(e) => setForm({ ...form, cta_url: e.target.value })}
                className="input-premium mt-1 text-xs"
              />
            </div>
            <div className="sm:col-span-2 flex flex-wrap items-center gap-3">
              <label className="btn-outline-light !py-2 text-xs cursor-pointer">
                <Upload className="h-3.5 w-3.5" /> {uploading ? "Uploading..." : "Upload Room Image"}
                <input type="file" accept="image/jpeg,image/png,image/webp,image/avif" className="hidden" onChange={handleUploadImage} />
              </label>
              <input
                value={form.primary_image_url}
                onChange={(e) => setForm({ ...form, primary_image_url: e.target.value })}
                placeholder="Or paste image URL..."
                className="input-premium flex-1 text-xs"
              />
            </div>
            <div className="flex items-center gap-4 sm:col-span-2">
              <label className="flex items-center gap-2 text-xs font-semibold">
                <input
                  type="checkbox"
                  checked={form.is_representative_imagery}
                  onChange={(e) => setForm({ ...form, is_representative_imagery: e.target.checked })}
                />
                Label as Representative Room Image
              </label>
              <label className="flex items-center gap-2 text-xs font-semibold">
                <input
                  type="checkbox"
                  checked={form.is_active}
                  onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
                />
                Active (Show Live on Website)
              </label>
            </div>
          </div>
          <button type="submit" className="btn-gradient-primary !py-2.5 text-xs">
            {editingId ? "Save Changes" : "Create Campaign"}
          </button>
        </form>
      )}

      {/* Campaigns List & Funnel Analytics */}
      <div className="space-y-4">
        {campaigns.map((c) => {
          const a = c.analytics || {};
          return (
            <div key={c.id} className="card-premium p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  {c.primary_image_url && (
                    <img
                      src={resolveImageUrl(c.primary_image_url)}
                      alt={c.name}
                      className="h-16 w-24 rounded-xl object-cover border"
                    />
                  )}
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-extrabold text-sm">{c.name}</span>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[10px] font-extrabold uppercase ${
                          c.is_active ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"
                        }`}
                      >
                        {c.is_active ? "Active" : c.status || "Draft"}
                      </span>
                      <span className="text-[11px] text-slate-500">Priority: {c.priority}</span>
                    </div>
                    <p className="mt-1 text-xs font-bold text-indigo-700">{c.headline}</p>
                    <p className="text-[11px] text-[var(--color-text-muted)] line-clamp-1">{c.description}</p>
                  </div>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <button type="button" onClick={() => setPreviewCampaign(c)} className="btn-outline-light !px-2.5 !py-1.5 text-[11px]">
                    <Eye className="h-3.5 w-3.5" /> Preview
                  </button>
                  <button type="button" onClick={() => startEdit(c)} className="btn-outline-light !px-2.5 !py-1.5 text-[11px]">
                    Edit
                  </button>
                  <button
                    type="button"
                    onClick={() => toggleActive(c)}
                    className={`rounded-xl px-2.5 py-1.5 text-[11px] font-bold ${
                      c.is_active ? "bg-amber-100 text-amber-800" : "bg-emerald-600 text-white"
                    }`}
                  >
                    {c.is_active ? (
                      <span className="inline-flex items-center gap-1"><PauseCircle className="h-3.5 w-3.5" /> Pause</span>
                    ) : (
                      <span className="inline-flex items-center gap-1"><CheckCircle2 className="h-3.5 w-3.5" /> Activate</span>
                    )}
                  </button>
                  <button
                    type="button"
                    onClick={() => deleteCampaign(c.id)}
                    className="rounded-xl bg-rose-50 px-2.5 py-1.5 text-[11px] font-bold text-rose-600"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>

              {/* Funnel Metrics */}
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-7 rounded-xl bg-[var(--color-surface)] p-3">
                {[
                  { label: "Impressions", val: a.impressions ?? 0 },
                  { label: "CTA Clicks", val: a.clicks ?? 0 },
                  { label: "Closures", val: a.closes ?? 0 },
                  { label: "Page Visits", val: a.landing_visits ?? 0 },
                  { label: "Booking Reqs", val: a.booking_requests ?? 0 },
                  { label: "Confirmed", val: a.confirmed_bookings ?? 0 },
                  { label: "CTR / Conv.", val: `${a.ctr_pct ?? 0}% / ${a.conversion_rate_pct ?? 0}%` },
                ].map((m) => (
                  <div key={m.label} className="text-center">
                    <p className="text-[10px] font-bold text-[var(--color-text-muted)] uppercase">{m.label}</p>
                    <p className="mt-0.5 text-sm font-extrabold text-[var(--color-text)]">{m.val}</p>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>

      {/* Live Preview Modal */}
      {previewCampaign && (
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-950/70 p-4 backdrop-blur-sm"
          onClick={(e) => e.target === e.currentTarget && setPreviewCampaign(null)}
        >
          <div className="relative w-full max-w-xl rounded-3xl bg-white p-6 shadow-2xl text-slate-900">
            <button
              type="button"
              onClick={() => setPreviewCampaign(null)}
              className="absolute right-3 top-3 rounded-full bg-slate-900/80 p-2 text-white"
            >
              <X className="h-4 w-4" />
            </button>
            <p className="text-[10px] font-extrabold uppercase tracking-wider text-indigo-600">
              <Sparkles className="inline h-3.5 w-3.5 mr-1" /> Admin Live Preview — {previewCampaign.label}
            </p>
            {previewCampaign.primary_image_url && (
              <img
                src={resolveImageUrl(previewCampaign.primary_image_url)}
                alt={previewCampaign.headline}
                className="mt-3 h-44 w-full rounded-2xl object-cover"
              />
            )}
            <h3 className="mt-3 text-lg font-extrabold">{previewCampaign.headline}</h3>
            <p className="mt-1 text-xs text-slate-600">{previewCampaign.description}</p>
            <div className="mt-4">
              <span className="btn-gradient-primary w-full !py-2.5 text-xs">{previewCampaign.cta_text}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
