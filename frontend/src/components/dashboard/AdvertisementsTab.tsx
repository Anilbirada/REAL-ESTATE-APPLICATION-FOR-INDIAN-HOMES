"use client";

import React, { useEffect, useState } from "react";
import { Megaphone, Plus, CheckCircle2, PauseCircle, XCircle, Trash2, Video } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

export default function AdvertisementsTab() {
  const { user } = useAuth();
  const isAdmin = ["super_admin", "admin"].includes(user?.role || "");

  const [ads, setAds] = useState<any[]>([]);
  const [analytics, setAnalytics] = useState<any>(null);
  const [media, setMedia] = useState<any[]>([]);
  const [catMedia, setCatMedia] = useState<any[]>([]);
  const [editingCat, setEditingCat] = useState<any>(null);
  const [showCreateAd, setShowCreateAd] = useState(false);
  const [showAddMedia, setShowAddMedia] = useState(false);
  const [msg, setMsg] = useState("");

  const today = new Date().toISOString().slice(0, 10);
  const nextMonth = new Date(Date.now() + 86400000 * 60).toISOString().slice(0, 10);

  const [adForm, setAdForm] = useState({
    advertiser_name: "INDIAN HOMES Promotions",
    business_name: "",
    mobile: "+91-9800000001",
    email: "admin@indianhomes.in",
    title: "",
    description: "",
    category: "real_estate_projects",
    placement: "homepage_below_search",
    image_url: "https://images.unsplash.com/photo-1600585154340-be6161a56a0c?auto=format&fit=crop&w=1200&q=80",
    destination_url: "/properties/bengaluru",
    start_date: today,
    end_date: nextMonth,
    package_type: "premium_featured",
  });

  const [mediaForm, setMediaForm] = useState({
    title: "",
    media_type: "video",
    media_url: "",
    poster_url: "",
    headline: "",
    subheadline: "",
  });

  const load = async () => {
    if (isAdmin) {
      const [aRes, anRes, mRes, cmRes] = await Promise.all([
        apiFetch("/admin/ads", { auth: true }),
        apiFetch("/admin/ads/analytics", { auth: true }),
        apiFetch("/homepage-media"),
        apiFetch("/category-media?include_inactive=true"),
      ]);
      setAds(aRes || []);
      setAnalytics(anRes);
      setMedia(mRes || []);
      setCatMedia(cmRes || []);
    } else {
      const myRes = await apiFetch("/ads/my-campaigns", { auth: true });
      setAds(myRes || []);
    }
  };

  useEffect(() => {
    load().catch(console.error);
  }, [isAdmin]);

  const handleAdminCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      await apiFetch("/admin/ads", { method: "POST", auth: true, body: JSON.stringify(adForm) });
      setShowCreateAd(false);
      setMsg("Advertisement created & activated!");
      await load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  const moderate = async (id: number, action: string) => {
    await apiFetch(`/admin/ads/${id}/moderate`, { method: "POST", auth: true, body: JSON.stringify({ action }) });
    await load();
  };

  const removeAd = async (id: number) => {
    if (!confirm("Delete this advertisement?")) return;
    await apiFetch(`/admin/ads/${id}`, { method: "DELETE", auth: true });
    await load();
  };

  const handleAddMedia = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/admin/homepage-media", { method: "POST", auth: true, body: JSON.stringify(mediaForm) });
    setShowAddMedia(false);
    setMediaForm({ title: "", media_type: "video", media_url: "", poster_url: "", headline: "", subheadline: "" });
    await load();
  };

  const removeMedia = async (id: number) => {
    await apiFetch(`/admin/homepage-media/${id}`, { method: "DELETE", auth: true });
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-bold text-slate-900">
            <Megaphone className="h-5 w-5 text-purple-600" />
            {isAdmin ? "Advertisement Management & Homepage Media CMS" : "My Advertisement Campaigns"}
          </h2>
          <p className="text-xs text-slate-500">Manage sponsored campaigns, approvals, impressions, clicks, and CTR.</p>
        </div>
        {isAdmin && (
          <button onClick={() => setShowCreateAd((s) => !s)} className="btn-gradient-primary">
            <Plus className="h-4 w-4" /> Create Advertisement
          </button>
        )}
      </div>

      {msg && <p className="rounded-xl bg-emerald-50 px-4 py-2 text-xs font-semibold text-emerald-700">{msg}</p>}

      {analytics && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: "Active / Pending Ads", val: `${analytics.active_ads} / ${analytics.pending_ads}`, cls: "text-blue-700" },
            { label: "Total Impressions", val: analytics.total_impressions.toLocaleString("en-IN"), cls: "text-purple-700" },
            { label: "Total Clicks", val: analytics.total_clicks.toLocaleString("en-IN"), cls: "text-emerald-700" },
            { label: "Overall CTR", val: `${analytics.overall_ctr_pct}%`, cls: "text-orange-600" },
          ].map((c) => (
            <div key={c.label} className="card-premium p-4">
              <p className="text-xs font-bold uppercase text-slate-500">{c.label}</p>
              <p className={`mt-1 text-2xl font-extrabold ${c.cls}`}>{c.val}</p>
            </div>
          ))}
        </div>
      )}

      {showCreateAd && isAdmin && (
        <form onSubmit={handleAdminCreate} className="card-premium p-5 grid gap-3 sm:grid-cols-3">
          <input required placeholder="Business / Brand Name *" value={adForm.business_name} onChange={(e) => setAdForm({ ...adForm, business_name: e.target.value })} className="input-premium" />
          <input required placeholder="Ad Title *" value={adForm.title} onChange={(e) => setAdForm({ ...adForm, title: e.target.value })} className="input-premium sm:col-span-2" />
          <input required placeholder="Banner Image URL" value={adForm.image_url} onChange={(e) => setAdForm({ ...adForm, image_url: e.target.value })} className="input-premium" />
          <input required placeholder="Destination URL" value={adForm.destination_url} onChange={(e) => setAdForm({ ...adForm, destination_url: e.target.value })} className="input-premium" />
          <select value={adForm.placement} onChange={(e) => setAdForm({ ...adForm, placement: e.target.value })} className="input-premium">
            <option value="homepage_below_search">Homepage Below Search</option>
            <option value="between_sections">Between Sections</option>
            <option value="property_detail">Property Detail Sidebar</option>
            <option value="sidebar">General Sidebar</option>
          </select>
          <textarea required rows={2} placeholder="Ad Description *" value={adForm.description} onChange={(e) => setAdForm({ ...adForm, description: e.target.value })} className="input-premium sm:col-span-3" />
          <div className="sm:col-span-3 flex justify-end gap-2">
            <button type="button" onClick={() => setShowCreateAd(false)} className="btn-outline-light">Cancel</button>
            <button type="submit" className="btn-gradient-emerald">Publish Ad</button>
          </div>
        </form>
      )}

      {/* Ads Table */}
      <div className="card-premium overflow-x-auto">
        <table className="w-full min-w-[760px] text-left text-xs">
          <thead className="border-b border-slate-100 bg-slate-50 uppercase text-slate-600">
            <tr>
              <th className="p-3.5">Campaign</th>
              <th className="p-3.5">Placement &amp; Target</th>
              <th className="p-3.5">Schedule</th>
              <th className="p-3.5">Impr / Clicks / CTR</th>
              <th className="p-3.5">Status</th>
              {isAdmin && <th className="p-3.5 text-right">Actions</th>}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {ads.map((ad) => (
              <tr key={ad.id} className="hover:bg-slate-50/70">
                <td className="p-3.5">
                  <p className="font-bold text-slate-900">{ad.title}</p>
                  <p className="text-[11px] text-slate-500">{ad.business_name} • <span className="font-mono">{ad.ad_code}</span></p>
                </td>
                <td className="p-3.5">
                  <span className="font-semibold capitalize">{ad.placement.replace(/_/g, " ")}</span>
                  <p className="text-[11px] text-slate-500">{ad.target_region_name}</p>
                </td>
                <td className="p-3.5 font-mono text-[11px] text-slate-600">{ad.start_date} → {ad.end_date}</td>
                <td className="p-3.5 font-semibold text-slate-700">
                  {ad.impressions_count} / {ad.clicks_count} (<span className="text-blue-700">{ad.ctr_pct}%</span>)
                </td>
                <td className="p-3.5">
                  <span className={`rounded-full px-2.5 py-0.5 font-bold capitalize ${
                    ad.status === "active" ? "bg-emerald-50 text-emerald-700"
                    : ad.status === "pending_approval" ? "bg-amber-50 text-amber-700"
                    : "bg-slate-100 text-slate-600"
                  }`}>
                    {ad.status.replace(/_/g, " ")}
                  </span>
                </td>
                {isAdmin && (
                  <td className="p-3.5 text-right space-x-1">
                    {ad.status !== "active" && (
                      <button onClick={() => moderate(ad.id, "approve")} title="Approve & Activate" className="rounded-lg bg-emerald-50 px-2 py-1 font-semibold text-emerald-700">
                        <CheckCircle2 className="inline h-3.5 w-3.5" /> Approve
                      </button>
                    )}
                    {ad.status === "active" && (
                      <button onClick={() => moderate(ad.id, "pause")} title="Pause" className="rounded-lg bg-amber-50 px-2 py-1 font-semibold text-amber-700">
                        <PauseCircle className="inline h-3.5 w-3.5" />
                      </button>
                    )}
                    {ad.status === "pending_approval" && (
                      <button onClick={() => moderate(ad.id, "reject")} title="Reject" className="rounded-lg bg-rose-50 px-2 py-1 font-semibold text-rose-600">
                        <XCircle className="inline h-3.5 w-3.5" />
                      </button>
                    )}
                    <button onClick={() => removeAd(ad.id)} title="Delete" className="rounded-lg bg-slate-100 px-2 py-1 text-slate-600 hover:text-rose-600">
                      <Trash2 className="inline h-3.5 w-3.5" />
                    </button>
                  </td>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Homepage Hero Media CMS (Admin Only) */}
      {isAdmin && (
        <div className="card-premium p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <Video className="h-4 w-4 text-blue-600" /> Homepage Hero Video &amp; Image CMS
            </h3>
            <button onClick={() => setShowAddMedia((s) => !s)} className="btn-outline-light !py-1.5 text-xs">
              <Plus className="h-3.5 w-3.5" /> Add Slide
            </button>
          </div>
          {showAddMedia && (
            <form onSubmit={handleAddMedia} className="grid gap-3 sm:grid-cols-3 border-b border-slate-100 pb-4">
              <input required placeholder="Slide Title" value={mediaForm.title} onChange={(e) => setMediaForm({ ...mediaForm, title: e.target.value })} className="input-premium" />
              <select value={mediaForm.media_type} onChange={(e) => setMediaForm({ ...mediaForm, media_type: e.target.value })} className="input-premium">
                <option value="video">MP4 Video</option>
                <option value="image">Luxury Image</option>
              </select>
              <input required placeholder="Media URL (MP4 / Image)" value={mediaForm.media_url} onChange={(e) => setMediaForm({ ...mediaForm, media_url: e.target.value })} className="input-premium" />
              <input placeholder="Poster Fallback Image URL" value={mediaForm.poster_url} onChange={(e) => setMediaForm({ ...mediaForm, poster_url: e.target.value })} className="input-premium" />
              <input placeholder="Hero Headline" value={mediaForm.headline} onChange={(e) => setMediaForm({ ...mediaForm, headline: e.target.value })} className="input-premium" />
              <button type="submit" className="btn-gradient-primary">Save Media Slide</button>
            </form>
          )}
          <div className="grid gap-3 sm:grid-cols-3">
            {media.map((m) => (
              <div key={m.id} className="rounded-xl border border-slate-200 p-3 text-xs space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className="rounded bg-blue-50 px-2 py-0.5 font-bold uppercase text-blue-700">{m.media_type}</span>
                  <button onClick={() => removeMedia(m.id)} className="text-rose-500 hover:underline">Remove</button>
                </div>
                <p className="font-bold text-slate-900">{m.title}</p>
                <p className="text-[11px] text-slate-500 truncate">{m.headline}</p>
              </div>
            ))}
          </div>

          {/* 6-Category Dynamic Hero Media CMS */}
          <div className="border-t border-slate-100 pt-4 space-y-3">
            <h4 className="text-sm font-bold text-slate-900">Category-Specific Hero Backgrounds (6 Categories)</h4>
            {editingCat && (
              <form
                onSubmit={async (e) => {
                  e.preventDefault();
                  await apiFetch(`/admin/category-media/${editingCat.category_key}`, {
                    method: "PUT",
                    auth: true,
                    body: JSON.stringify({
                      headline: editingCat.headline,
                      search_placeholder: editingCat.search_placeholder,
                      background_image: editingCat.background_image,
                      background_video: editingCat.background_video || null,
                    }),
                  });
                  setEditingCat(null);
                  await load();
                }}
                className="grid gap-2.5 rounded-xl border border-blue-200 bg-blue-50/40 p-4 sm:grid-cols-2"
              >
                <p className="sm:col-span-2 text-xs font-bold text-blue-900">Editing: {editingCat.category_name}</p>
                <input value={editingCat.headline} onChange={(e) => setEditingCat({ ...editingCat, headline: e.target.value })} placeholder="Headline" className="input-premium text-xs" />
                <input value={editingCat.search_placeholder} onChange={(e) => setEditingCat({ ...editingCat, search_placeholder: e.target.value })} placeholder="Search Placeholder" className="input-premium text-xs" />
                <input value={editingCat.background_image} onChange={(e) => setEditingCat({ ...editingCat, background_image: e.target.value })} placeholder="Background Image URL" className="input-premium text-xs" />
                <input value={editingCat.background_video || ""} onChange={(e) => setEditingCat({ ...editingCat, background_video: e.target.value })} placeholder="Background Video MP4 URL (optional)" className="input-premium text-xs" />
                <div className="sm:col-span-2 flex justify-end gap-2">
                  <button type="button" onClick={() => setEditingCat(null)} className="btn-outline-light !py-1.5 text-xs">Cancel</button>
                  <button type="submit" className="btn-gradient-primary !py-1.5 text-xs">Save Category Media</button>
                </div>
              </form>
            )}
            <div className="grid gap-3 sm:grid-cols-3">
              {catMedia.map((cm) => (
                <div key={cm.category_key} className="overflow-hidden rounded-xl border border-slate-200 bg-white">
                  <img src={cm.background_image} alt={cm.category_name} className="h-24 w-full object-cover" />
                  <div className="p-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-extrabold text-blue-700">{cm.category_name}</span>
                      <button onClick={() => setEditingCat(cm)} className="font-semibold text-purple-600 hover:underline">Edit</button>
                    </div>
                    <p className="mt-1 text-[11px] text-slate-600 line-clamp-1">{cm.headline}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
