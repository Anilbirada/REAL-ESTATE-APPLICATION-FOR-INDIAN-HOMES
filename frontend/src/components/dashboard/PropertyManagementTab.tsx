"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Plus, CheckCircle2, XCircle, Trash2, ExternalLink, MapPin, Pencil, X, Upload, Tag, KeyRound, ChevronLeft, ChevronRight,
} from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";
import { BUILDING_AGE_OPTIONS } from "@/lib/constants";
import {
  BengaluruRegion,
  BengaluruLocality,
  fetchBengaluruRegions,
  fetchBengaluruLocalities,
} from "@/lib/locations";
import { useAuth } from "@/context/AuthContext";

const COMMON_AMENITIES = [
  "24x7 Security", "Power Backup", "Covered Parking", "Lift", "Swimming Pool",
  "Gymnasium", "Clubhouse", "Children Play Area", "CCTV", "Water Supply",
];

export default function PropertyManagementTab() {
  const { user } = useAuth();
  const [items, setItems] = useState<any[]>([]);
  const [listLoading, setListLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [regions, setRegions] = useState<BengaluruRegion[]>([]);
  const [regionLocalities, setRegionLocalities] = useState<BengaluruLocality[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [msg, setMsg] = useState("");

  // Edit Modal state
  const [editingProp, setEditingProp] = useState<any | null>(null);
  const [editLoading, setEditLoading] = useState(false);
  const [editSaving, setEditSaving] = useState(false);
  const [editLocalities, setEditLocalities] = useState<BengaluruLocality[]>([]);
  const [editImages, setEditImages] = useState<any[]>([]);
  const [newUploadFiles, setNewUploadFiles] = useState<File[]>([]);
  const [editForm, setEditForm] = useState({
    title: "",
    description: "",
    listing_type: "buy",
    category: "apartment",
    price_inr: "",
    bedrooms: "0",
    bathrooms: "0",
    balconies: "0",
    built_up_area_sqft: "",
    carpet_area_sqft: "",
    furnishing_status: "semi_furnished",
    possession_status: "ready_to_move",
    building_age: "New Building",
    is_resale: false,
    is_company_managed: false,
    floor_number: "",
    total_floors: "",
    parking_count: "1",
    region_id: "",
    location_id: "",
    locality: "",
    pincode: "",
    address: "",
    latitude: "",
    longitude: "",
    video_url: "",
    amenities: [] as string[],
  });

  const [form, setForm] = useState({
    title: "",
    description: "",
    listing_type: "buy",
    category: "apartment",
    region_id: "",
    location_id: "",
    locality: "",
    pincode: "",
    address: "",
    latitude: "",
    longitude: "",
    price_inr: "12500000",
    bedrooms: "3",
    bathrooms: "3",
    built_up_area_sqft: "1800",
    furnishing_status: "semi_furnished",
    possession_status: "ready_to_move",
    rera_registered: true,
    image_url: "https://images.unsplash.com/photo-1545324418-cc1a3fa10c00?auto=format&fit=crop&w=1200&q=80",
  });

  const isStaff = ["super_admin", "admin", "property_manager"].includes(user?.role || "");

  const load = async () => {
    setListLoading(true);
    setLoadError("");
    try {
      const res = await apiFetch("/properties/my-listings", { auth: true });
      setItems(Array.isArray(res) ? res : []);
    } catch (err: any) {
      setLoadError(err?.message || "Could not load your properties.");
    } finally {
      setListLoading(false);
    }
  };

  useEffect(() => {
    if (user?.id) {
      load();
    }
    fetchBengaluruRegions(false).then(setRegions).catch(() => {});
  }, [user?.id]);

  useEffect(() => {
    if (!form.region_id) {
      setRegionLocalities([]);
      return;
    }
    fetchBengaluruLocalities({ region_id: form.region_id })
      .then(setRegionLocalities)
      .catch(() => setRegionLocalities([]));
  }, [form.region_id]);

  useEffect(() => {
    if (!editForm.region_id) {
      setEditLocalities([]);
      return;
    }
    fetchBengaluruLocalities({ region_id: editForm.region_id })
      .then(setEditLocalities)
      .catch(() => setEditLocalities([]));
  }, [editForm.region_id]);

  const handleRegionChange = (regionId: string) => {
    setForm((f) => ({
      ...f,
      region_id: regionId,
      location_id: "",
      locality: "",
      pincode: "",
      latitude: "",
      longitude: "",
    }));
  };

  const handleLocalityChange = (locId: string) => {
    const found = regionLocalities.find((l) => String(l.id) === locId);
    setForm((f) => ({
      ...f,
      location_id: locId,
      locality: found?.locality || "",
      pincode: found?.pincode || "",
      latitude: found?.latitude != null ? String(found.latitude) : "",
      longitude: found?.longitude != null ? String(found.longitude) : "",
    }));
  };

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      await apiFetch("/properties", {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          title: form.title,
          description: form.description,
          listing_type: form.listing_type,
          category: form.category,
          state_name: "Karnataka",
          city_name: "Bengaluru",
          region_id: Number(form.region_id),
          location_id: Number(form.location_id),
          locality: form.locality,
          pincode: form.pincode,
          address: form.address,
          latitude: form.latitude ? Number(form.latitude) : null,
          longitude: form.longitude ? Number(form.longitude) : null,
          price_inr: Number(form.price_inr),
          bedrooms: Number(form.bedrooms),
          bathrooms: Number(form.bathrooms),
          built_up_area_sqft: Number(form.built_up_area_sqft),
          furnishing_status: form.furnishing_status,
          possession_status: form.possession_status,
          rera_registered: form.rera_registered,
          image_urls: form.image_url ? [form.image_url] : [],
          amenity_names: ["24x7 Security", "Power Backup", "Covered Parking"],
        }),
      });
      setShowCreate(false);
      setMsg("Bengaluru property listing created successfully!");
      await load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  const openEditModal = async (summary: any) => {
    setMsg("");
    setEditLoading(true);
    setNewUploadFiles([]);
    setEditingProp(summary);
    try {
      const full = await apiFetch(`/properties/${summary.slug}`, { auth: true });
      setEditingProp(full);
      setEditImages(full.images || []);
      setEditForm({
        title: full.title || "",
        description: full.description || "",
        listing_type: full.listing_type || "buy",
        category: full.category || "apartment",
        price_inr: String(full.price_inr || ""),
        bedrooms: String(full.bedrooms ?? 0),
        bathrooms: String(full.bathrooms ?? 0),
        balconies: String(full.balconies ?? 0),
        built_up_area_sqft: String(full.built_up_area_sqft || ""),
        carpet_area_sqft: full.carpet_area_sqft ? String(full.carpet_area_sqft) : "",
        furnishing_status: full.furnishing_status || "semi_furnished",
        possession_status: full.possession_status || "ready_to_move",
        building_age: full.building_age || "New Building",
        is_resale: Boolean(full.is_resale),
        is_company_managed: Boolean(full.is_company_managed),
        floor_number: full.floor_number != null ? String(full.floor_number) : "",
        total_floors: full.total_floors != null ? String(full.total_floors) : "",
        parking_count: String(full.parking_count ?? 1),
        region_id: full.region_id ? String(full.region_id) : "",
        location_id: full.location_id ? String(full.location_id) : "",
        locality: full.locality || "",
        pincode: full.pincode || "",
        address: full.address || "",
        latitude: full.latitude != null ? String(full.latitude) : "",
        longitude: full.longitude != null ? String(full.longitude) : "",
        video_url: full.video_url || "",
        amenities: Array.isArray(full.amenities) ? full.amenities : [],
      });
    } catch (err: any) {
      setMsg(`Error loading property details: ${err.message}`);
      setEditingProp(null);
    } finally {
      setEditLoading(false);
    }
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingProp) return;
    setEditSaving(true);
    setMsg("");
    try {
      const payload: any = {
        title: editForm.title.trim(),
        description: editForm.description.trim(),
        listing_type: editForm.listing_type,
        category: editForm.category,
        price_inr: Number(editForm.price_inr),
        bedrooms: Number(editForm.bedrooms || 0),
        bathrooms: Number(editForm.bathrooms || 0),
        balconies: Number(editForm.balconies || 0),
        built_up_area_sqft: Number(editForm.built_up_area_sqft),
        furnishing_status: editForm.furnishing_status,
        possession_status: editForm.possession_status,
        building_age: editForm.building_age,
        is_resale: editForm.is_resale,
        parking_count: Number(editForm.parking_count || 0),
        pincode: editForm.pincode.trim(),
        address: editForm.address.trim(),
        video_url: editForm.video_url.trim() || null,
        amenity_names: editForm.amenities,
      };
      if (isStaff) payload.is_company_managed = editForm.is_company_managed;
      if (editForm.carpet_area_sqft) payload.carpet_area_sqft = Number(editForm.carpet_area_sqft);
      if (editForm.floor_number !== "") payload.floor_number = Number(editForm.floor_number);
      if (editForm.total_floors !== "") payload.total_floors = Number(editForm.total_floors);
      if (editForm.region_id) payload.region_id = Number(editForm.region_id);
      if (editForm.location_id) payload.location_id = Number(editForm.location_id);
      if (editForm.latitude !== "") payload.latitude = Number(editForm.latitude);
      if (editForm.longitude !== "") payload.longitude = Number(editForm.longitude);

      await apiFetch(`/properties/${editingProp.id}`, {
        method: "PUT",
        auth: true,
        body: JSON.stringify(payload),
      });

      // Upload any newly selected photos
      for (const file of newUploadFiles) {
        const fd = new FormData();
        fd.append("file", file);
        await apiFetch(`/properties/${editingProp.id}/images`, {
          method: "POST",
          auth: true,
          body: fd,
        });
      }

      setEditingProp(null);
      setNewUploadFiles([]);
      setMsg("Property updated successfully! Changes are now live on the website.");
      await load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    } finally {
      setEditSaving(false);
    }
  };

  const handleDeleteImage = async (imageId: number) => {
    if (!editingProp) return;
    try {
      await apiFetch(`/properties/${editingProp.id}/images/${imageId}`, { method: "DELETE", auth: true });
      setEditImages((prev) => prev.filter((img) => img.id !== imageId));
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleMoveImage = async (idx: number, dir: -1 | 1) => {
    if (!editingProp) return;
    const target = idx + dir;
    if (target < 0 || target >= editImages.length) return;
    const reordered = [...editImages];
    [reordered[idx], reordered[target]] = [reordered[target], reordered[idx]];
    setEditImages(reordered);
    try {
      const res = await apiFetch(`/properties/${editingProp.id}/images/reorder`, {
        method: "PUT",
        auth: true,
        body: JSON.stringify({ image_ids: reordered.map((im) => im.id) }),
      });
      if (Array.isArray(res?.images)) {
        setEditImages(res.images);
      }
    } catch (err: any) {
      alert(err.message || "Could not save image order");
    }
  };

  const toggleEditAmenity = (name: string) => {
    setEditForm((f) => ({
      ...f,
      amenities: f.amenities.includes(name)
        ? f.amenities.filter((a) => a !== name)
        : [...f.amenities, name],
    }));
  };

  const moderate = async (id: number, action: string) => {
    try {
      await apiFetch(`/properties/${id}/moderate`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({ action }),
      });
      await load();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const updateOwnerStatus = async (id: number, action: "mark_sold" | "mark_rented" | "renew") => {
    try {
      await apiFetch(`/properties/${id}/owner-status`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({ action }),
      });
      setMsg(`Property status updated (${action.replace("_", " ")}).`);
      await load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  const remove = async (id: number) => {
    if (!confirm("Archive this property listing?")) return;
    await apiFetch(`/properties/${id}`, { method: "DELETE", auth: true });
    setMsg("Property archived.");
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">My Properties &amp; Listings</h2>
          <p className="text-xs text-slate-500">Edit details, update prices or photos, mark as Sold/Rented, or post a new Bengaluru listing.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link href="/post-property" className="btn-gradient-emerald text-xs">
            <Plus className="h-4 w-4" /> Free Quick Post
          </Link>
          <button onClick={() => setShowCreate((s) => !s)} className="btn-gradient-primary text-xs">
            <Plus className="h-4 w-4" /> Inline Create
          </button>
        </div>
      </div>

      {msg && (
        <p className={`rounded-xl px-4 py-2.5 text-xs font-semibold ${msg.startsWith("Error") ? "bg-rose-50 text-rose-700" : "bg-emerald-50 text-emerald-700"}`}>
          {msg}
        </p>
      )}

      {showCreate && (
        <form onSubmit={handleCreate} className="card-premium p-6 space-y-4">
          <div className="flex items-center gap-2 border-b border-slate-100 pb-3 text-sm font-bold text-blue-900">
            <MapPin className="h-4 w-4 text-blue-600" /> Step 1: Bengaluru Location Selection (Database-Validated)
          </div>

          <div className="grid gap-3 sm:grid-cols-4">
            <div>
              <label className="text-xs font-semibold text-slate-600">1. State (Locked)</label>
              <input value="Karnataka" disabled className="input-premium mt-1 bg-slate-100 text-slate-600 cursor-not-allowed" />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">2. City (Locked)</label>
              <input value="Bengaluru" disabled className="input-premium mt-1 bg-slate-100 text-slate-600 cursor-not-allowed" />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">3. Bengaluru Region *</label>
              <select required value={form.region_id} onChange={(e) => handleRegionChange(e.target.value)} className="input-premium mt-1">
                <option value="">Select Region...</option>
                {regions.map((r) => (
                  <option key={r.id} value={r.id}>{r.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">4. Locality *</label>
              <select
                required
                disabled={!form.region_id}
                value={form.location_id}
                onChange={(e) => handleLocalityChange(e.target.value)}
                className="input-premium mt-1 disabled:bg-slate-100"
              >
                <option value="">{form.region_id ? "Select Locality..." : "Select Region First"}</option>
                {regionLocalities.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.locality} {l.is_peripheral ? "(Peripheral)" : ""} — {l.pincode}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-4">
            <div>
              <label className="text-xs font-semibold text-slate-600">5. PIN Code *</label>
              <input required value={form.pincode} onChange={(e) => setForm({ ...form, pincode: e.target.value })} placeholder="560066" className="input-premium mt-1" />
            </div>
            <div className="sm:col-span-3">
              <label className="text-xs font-semibold text-slate-600">6. Complete Property Address *</label>
              <input required value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} placeholder="Flat/Plot No., Street, Landmark, Bengaluru" className="input-premium mt-1" />
            </div>
          </div>

          <div className="border-t border-slate-100 pt-4 text-sm font-bold text-slate-900">Step 2: Property Details</div>
          <div className="grid gap-3 sm:grid-cols-3">
            <input required placeholder="Property Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="input-premium sm:col-span-2" />
            <select value={form.listing_type} onChange={(e) => setForm({ ...form, listing_type: e.target.value })} className="input-premium">
              <option value="buy">For Sale (Buy)</option>
              <option value="rent">For Rent</option>
            </select>
            <select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} className="input-premium">
              <option value="apartment">Apartment / Flat</option>
              <option value="villa">Luxury Villa</option>
              <option value="independent_house">Independent House</option>
              <option value="commercial">Commercial / Shop</option>
              <option value="plot">Residential Plot</option>
            </select>
            <input required type="number" placeholder="Price (₹ INR)" value={form.price_inr} onChange={(e) => setForm({ ...form, price_inr: e.target.value })} className="input-premium" />
            <input required type="number" placeholder="Built-up Area (sq.ft)" value={form.built_up_area_sqft} onChange={(e) => setForm({ ...form, built_up_area_sqft: e.target.value })} className="input-premium" />
            <input type="number" placeholder="Bedrooms" value={form.bedrooms} onChange={(e) => setForm({ ...form, bedrooms: e.target.value })} className="input-premium" />
            <input type="number" placeholder="Bathrooms" value={form.bathrooms} onChange={(e) => setForm({ ...form, bathrooms: e.target.value })} className="input-premium" />
            <input placeholder="Primary Image URL" value={form.image_url} onChange={(e) => setForm({ ...form, image_url: e.target.value })} className="input-premium" />
            <textarea required rows={3} placeholder="Detailed property description..." value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="input-premium sm:col-span-3" />
          </div>

          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowCreate(false)} className="btn-outline-light">Cancel</button>
            <button type="submit" className="btn-gradient-emerald">Submit Bengaluru Listing</button>
          </div>
        </form>
      )}

      {/* Property List Table */}
      <div className="card-premium overflow-x-auto">
        {listLoading ? (
          <div className="p-10 text-center text-sm text-slate-500">Loading your properties...</div>
        ) : loadError ? (
          <div className="p-10 text-center text-sm text-rose-600">
            {loadError}{" "}
            <button type="button" onClick={load} className="font-bold underline ml-2">
              Retry
            </button>
          </div>
        ) : items.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-500">
            You haven&apos;t posted any properties yet. Click <strong>Free Quick Post</strong> above to publish your first listing!
          </div>
        ) : (
          <table className="w-full min-w-[820px] text-left text-xs">
            <thead className="border-b border-slate-100 bg-slate-50 text-slate-600 uppercase">
              <tr>
                <th className="p-3.5">Property</th>
                <th className="p-3.5">Region &amp; Locality</th>
                <th className="p-3.5">Price &amp; Type</th>
                <th className="p-3.5">Posted By</th>
                <th className="p-3.5">Status</th>
                <th className="p-3.5">Views / Enq</th>
                <th className="p-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {items.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50/70">
                  <td className="p-3.5">
                    <div className="flex items-center gap-3">
                      <img
                        src={resolveImageUrl(p.primary_image)}
                        alt={p.title}
                        className="h-12 w-16 rounded-lg object-cover border border-slate-200 shrink-0"
                      />
                      <div>
                        <Link href={`/property/${p.slug}`} className="inline-flex items-center gap-1 font-bold text-slate-900 hover:text-blue-600">
                          {p.title} <ExternalLink className="h-3 w-3" />
                        </Link>
                        <p className="font-mono text-[10px] text-slate-500">
                          {p.property_code} {p.is_demo ? "• DEMO" : "• LIVE"} • {p.created_at ? new Date(p.created_at).toLocaleDateString("en-IN") : ""}
                        </p>
                      </div>
                    </div>
                  </td>
                  <td className="p-3.5 text-slate-700">
                    <span className="font-semibold">{p.locality}</span>
                    <p className="text-[11px] text-slate-500">{p.region_name || "Bengaluru"}</p>
                  </td>
                  <td className="p-3.5">
                    <p className="font-bold text-blue-700">{p.price_display}</p>
                    <p className="text-[11px] capitalize text-slate-500">{p.listing_type} • {p.category?.replace("_", " ")}</p>
                  </td>
                  <td className="p-3.5">
                    <p className="font-semibold text-slate-800">
                      {p.public_contact?.name || (p.posted_by_type === "agent" ? "Agent" : "Owner")}
                    </p>
                    <p className="text-[10px] font-bold uppercase text-indigo-600">
                      {p.public_contact?.type === "agent" ? "Agent Contact" : "Direct Owner"}
                    </p>
                    {p.public_contact?.type === "agent" && p.internal_owner?.name && (
                      <p className="text-[10px] text-slate-500">Owner: {p.internal_owner.name}</p>
                    )}
                  </td>
                  <td className="p-3.5">
                    <span className="rounded-full bg-blue-50 px-2.5 py-0.5 font-bold capitalize text-blue-700">
                      {p.status === "pending_approval"
                        ? "Pending Approval"
                        : p.status === "published"
                        ? "Active"
                        : p.status?.replace(/_/g, " ")}
                    </span>
                  </td>
                  <td className="p-3.5 text-slate-600">{p.views_count || 0} / {p.enquiries_count || 0}</td>
                  <td className="p-3.5 text-right">
                    <div className="inline-flex flex-wrap justify-end gap-1.5">
                      <button
                        type="button"
                        onClick={() => openEditModal(p)}
                        data-testid={`edit-property-${p.id}`}
                        className="inline-flex items-center gap-1 rounded-lg bg-blue-50 px-2.5 py-1 font-semibold text-blue-700 hover:bg-blue-100"
                      >
                        <Pencil className="h-3.5 w-3.5" /> Edit
                      </button>
                      {p.listing_type === "buy" && p.status !== "sold" && (
                        <button
                          type="button"
                          onClick={() => updateOwnerStatus(p.id, "mark_sold")}
                          className="inline-flex items-center gap-1 rounded-lg bg-amber-50 px-2 py-1 font-semibold text-amber-700 hover:bg-amber-100"
                        >
                          <Tag className="h-3 w-3" /> Sold
                        </button>
                      )}
                      {p.listing_type === "rent" && p.status !== "rented" && (
                        <button
                          type="button"
                          onClick={() => updateOwnerStatus(p.id, "mark_rented")}
                          className="inline-flex items-center gap-1 rounded-lg bg-purple-50 px-2 py-1 font-semibold text-purple-700 hover:bg-purple-100"
                        >
                          <KeyRound className="h-3 w-3" /> Rented
                        </button>
                      )}
                      {isStaff && p.status !== "published" && (
                        <button onClick={() => moderate(p.id, "approve")} className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-2 py-1 font-semibold text-emerald-700 hover:bg-emerald-100">
                          <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                        </button>
                      )}
                      {isStaff && p.status === "published" && (
                        <button onClick={() => moderate(p.id, "reject")} className="inline-flex items-center gap-1 rounded-lg bg-amber-50 px-2 py-1 font-semibold text-amber-700 hover:bg-amber-100">
                          <XCircle className="h-3.5 w-3.5" /> Reject
                        </button>
                      )}
                      {isStaff && (
                        <>
                          <button
                            type="button"
                            onClick={() => moderate(p.id, "toggle_company_managed")}
                            className={`inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold ${
                              p.is_company_managed
                                ? "bg-indigo-600 text-white"
                                : "bg-indigo-50 text-indigo-700 hover:bg-indigo-100"
                            }`}
                          >
                            {p.is_company_managed ? "Maintained ✓" : "Mark Maintained"}
                          </button>
                          <button
                            type="button"
                            onClick={() => moderate(p.id, "toggle_resale")}
                            className={`inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold ${
                              p.is_resale
                                ? "bg-amber-600 text-white"
                                : "bg-amber-50 text-amber-700 hover:bg-amber-100"
                            }`}
                          >
                            {p.is_resale ? "Resale ✓" : "Mark Resale"}
                          </button>
                        </>
                      )}
                      <button onClick={() => remove(p.id)} title="Archive Property" className="inline-flex items-center gap-1 rounded-lg bg-rose-50 px-2 py-1 font-semibold text-rose-600 hover:bg-rose-100">
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* EDIT PROPERTY MODAL */}
      {editingProp && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm">
          <div className="card-premium relative max-h-[90vh] w-full max-w-3xl overflow-y-auto p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b pb-3" style={{ borderColor: "var(--color-border)" }}>
              <div>
                <h3 className="text-lg font-extrabold">Edit Property — {editingProp.property_code}</h3>
                <p className="text-xs text-slate-500">Updates are saved directly to the database while preserving your Property ID &amp; enquiries.</p>
              </div>
              <button type="button" onClick={() => setEditingProp(null)} className="rounded-lg p-1.5 hover:bg-slate-100">
                <X className="h-5 w-5" />
              </button>
            </div>

            {editLoading ? (
              <p className="py-12 text-center text-sm text-slate-500">Loading property details...</p>
            ) : (
              <form onSubmit={handleSaveEdit} className="mt-4 space-y-5">
                {/* Basic Details */}
                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="sm:col-span-2">
                    <label className="text-xs font-bold">Property Title *</label>
                    <input required value={editForm.title} onChange={(e) => setEditForm({ ...editForm, title: e.target.value })} className="input-premium mt-1" />
                  </div>
                  <div>
                    <label className="text-xs font-bold">Transaction Type</label>
                    <select value={editForm.listing_type} onChange={(e) => setEditForm({ ...editForm, listing_type: e.target.value })} className="input-premium mt-1">
                      <option value="buy">For Sale (Buy)</option>
                      <option value="rent">For Rent</option>
                      <option value="pg">PG / Co-Living</option>
                      <option value="flatmate">Flatmate</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-xs font-bold">Property Category</label>
                    <select value={editForm.category} onChange={(e) => setEditForm({ ...editForm, category: e.target.value })} className="input-premium mt-1">
                      <option value="apartment">Apartment / Flat</option>
                      <option value="villa">Villa</option>
                      <option value="independent_house">Independent House</option>
                      <option value="plot">Residential Plot</option>
                      <option value="commercial">Commercial</option>
                      <option value="pg">PG / Co-Living</option>
                      <option value="flatmate">Flatmate</option>
                    </select>
                  </div>
                  <div>
                    <label className="text-xs font-bold">Price (₹ INR) *</label>
                    <input required type="number" min="1" value={editForm.price_inr} onChange={(e) => setEditForm({ ...editForm, price_inr: e.target.value })} className="input-premium mt-1" />
                  </div>
                  <div>
                    <label className="text-xs font-bold">Furnishing Status</label>
                    <select value={editForm.furnishing_status} onChange={(e) => setEditForm({ ...editForm, furnishing_status: e.target.value })} className="input-premium mt-1">
                      <option value="unfurnished">Unfurnished</option>
                      <option value="semi_furnished">Semi-Furnished</option>
                      <option value="fully_furnished">Fully Furnished</option>
                    </select>
                  </div>
                  <div className="sm:col-span-2">
                    <label className="text-xs font-bold">Description *</label>
                    <textarea required rows={3} value={editForm.description} onChange={(e) => setEditForm({ ...editForm, description: e.target.value })} className="input-premium mt-1" />
                  </div>
                </div>

                {/* Specifications */}
                <div className="grid gap-3 sm:grid-cols-4 border-t pt-4" style={{ borderColor: "var(--color-border)" }}>
                  <div>
                    <label className="text-xs font-bold">Bedrooms</label>
                    <input type="number" min="0" value={editForm.bedrooms} onChange={(e) => setEditForm({ ...editForm, bedrooms: e.target.value })} className="input-premium mt-1" />
                  </div>
                  <div>
                    <label className="text-xs font-bold">Bathrooms</label>
                    <input type="number" min="0" value={editForm.bathrooms} onChange={(e) => setEditForm({ ...editForm, bathrooms: e.target.value })} className="input-premium mt-1" />
                  </div>
                  <div>
                    <label className="text-xs font-bold">Balconies</label>
                    <input type="number" min="0" value={editForm.balconies} onChange={(e) => setEditForm({ ...editForm, balconies: e.target.value })} className="input-premium mt-1" />
                  </div>
                  <div>
                    <label className="text-xs font-bold">Parking</label>
                    <input type="number" min="0" value={editForm.parking_count} onChange={(e) => setEditForm({ ...editForm, parking_count: e.target.value })} className="input-premium mt-1" />
                  </div>
                  <div>
                    <label className="text-xs font-bold">Built-up Area (sq.ft) *</label>
                    <input required type="number" min="1" value={editForm.built_up_area_sqft} onChange={(e) => setEditForm({ ...editForm, built_up_area_sqft: e.target.value })} className="input-premium mt-1" />
                  </div>
                  <div>
                    <label className="text-xs font-bold">Carpet Area (sq.ft)</label>
                    <input type="number" min="1" value={editForm.carpet_area_sqft} onChange={(e) => setEditForm({ ...editForm, carpet_area_sqft: e.target.value })} className="input-premium mt-1" />
                  </div>
                  <div>
                    <label className="text-xs font-bold">Floor No.</label>
                    <input type="number" value={editForm.floor_number} onChange={(e) => setEditForm({ ...editForm, floor_number: e.target.value })} className="input-premium mt-1" />
                  </div>
                  <div>
                    <label className="text-xs font-bold">Total Floors</label>
                    <input type="number" value={editForm.total_floors} onChange={(e) => setEditForm({ ...editForm, total_floors: e.target.value })} className="input-premium mt-1" />
                  </div>
                  <div>
                    <label className="text-xs font-bold">Building Age</label>
                    <select value={editForm.building_age} onChange={(e) => setEditForm({ ...editForm, building_age: e.target.value })} className="input-premium mt-1">
                      {BUILDING_AGE_OPTIONS.map((age) => (
                        <option key={age} value={age}>{age}</option>
                      ))}
                    </select>
                  </div>
                  <div className="sm:col-span-3 flex flex-wrap items-center gap-4 pt-1">
                    <label className="flex items-center gap-2 text-xs font-bold cursor-pointer">
                      <input
                        type="checkbox"
                        checked={editForm.is_resale}
                        onChange={(e) => setEditForm({ ...editForm, is_resale: e.target.checked })}
                      />
                      Resale Property
                    </label>
                    {isStaff && (
                      <label className="flex items-center gap-2 text-xs font-bold cursor-pointer text-indigo-700">
                        <input
                          type="checkbox"
                          checked={editForm.is_company_managed}
                          onChange={(e) => setEditForm({ ...editForm, is_company_managed: e.target.checked })}
                        />
                        Properties Maintained by Us (Company Managed)
                      </label>
                    )}
                  </div>
                </div>

                {/* Location */}
                <div className="grid gap-3 sm:grid-cols-3 border-t pt-4" style={{ borderColor: "var(--color-border)" }}>
                  <div>
                    <label className="text-xs font-bold">Bengaluru Region</label>
                    <select
                      value={editForm.region_id}
                      onChange={(e) => setEditForm({ ...editForm, region_id: e.target.value, location_id: "" })}
                      className="input-premium mt-1"
                    >
                      <option value="">Select Region...</option>
                      {regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="text-xs font-bold">Locality</label>
                    <select
                      value={editForm.location_id}
                      onChange={(e) => {
                        const found = editLocalities.find((l) => String(l.id) === e.target.value);
                        setEditForm({
                          ...editForm,
                          location_id: e.target.value,
                          locality: found?.locality || editForm.locality,
                          pincode: found?.pincode || editForm.pincode,
                        });
                      }}
                      className="input-premium mt-1"
                    >
                      <option value="">Keep Current ({editForm.locality})</option>
                      {editLocalities.map((l) => <option key={l.id} value={l.id}>{l.locality} — {l.pincode}</option>)}
                    </select>
                  </div>
                  <div>
                    <label className="text-xs font-bold">PIN Code</label>
                    <input value={editForm.pincode} onChange={(e) => setEditForm({ ...editForm, pincode: e.target.value })} className="input-premium mt-1" />
                  </div>
                  <div className="sm:col-span-3">
                    <label className="text-xs font-bold">Complete Address</label>
                    <input value={editForm.address} onChange={(e) => setEditForm({ ...editForm, address: e.target.value })} className="input-premium mt-1" />
                  </div>
                </div>

                {/* Amenities */}
                <div className="border-t pt-4" style={{ borderColor: "var(--color-border)" }}>
                  <label className="text-xs font-bold">Amenities</label>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {COMMON_AMENITIES.map((am) => {
                      const active = editForm.amenities.includes(am);
                      return (
                        <button
                          key={am}
                          type="button"
                          onClick={() => toggleEditAmenity(am)}
                          className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                            active ? "bg-emerald-600 text-white border-emerald-600" : "border-slate-200 text-slate-600"
                          }`}
                        >
                          {am}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Media Management */}
                <div className="border-t pt-4 space-y-3" style={{ borderColor: "var(--color-border)" }}>
                  <label className="text-xs font-bold">Property Photos ({editImages.length})</label>
                  {editImages.length > 0 && (
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                      {editImages.map((img, idx) => (
                        <div key={img.id} className="relative group rounded-xl overflow-hidden border p-1">
                          <img src={resolveImageUrl(img.image_url)} alt={`Property photo ${idx + 1}`} className="h-20 w-full rounded-lg object-cover" />
                          {idx === 0 && (
                            <span className="absolute left-2 top-2 rounded bg-blue-600 px-1.5 py-0.5 text-[9px] font-bold text-white">
                              Cover
                            </span>
                          )}
                          <button
                            type="button"
                            onClick={() => handleDeleteImage(img.id)}
                            title="Remove Image"
                            className="absolute top-2 right-2 rounded-full bg-rose-600 p-1 text-white shadow hover:bg-rose-700"
                          >
                            <X className="h-3 w-3" />
                          </button>
                          <div className="mt-1 flex items-center justify-between gap-1">
                            <button
                              type="button"
                              disabled={idx === 0}
                              onClick={() => handleMoveImage(idx, -1)}
                              aria-label="Move image left"
                              className="rounded border px-1.5 py-0.5 text-xs disabled:opacity-30"
                            >
                              <ChevronLeft className="h-3.5 w-3.5" />
                            </button>
                            <span className="text-[10px] font-bold text-slate-500">#{idx + 1}</span>
                            <button
                              type="button"
                              disabled={idx === editImages.length - 1}
                              onClick={() => handleMoveImage(idx, 1)}
                              aria-label="Move image right"
                              className="rounded border px-1.5 py-0.5 text-xs disabled:opacity-30"
                            >
                              <ChevronRight className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="text-xs font-semibold flex items-center gap-1">
                        <Upload className="h-3.5 w-3.5" /> Add More Photos
                      </label>
                      <input
                        type="file"
                        multiple
                        accept="image/*"
                        onChange={(e) => setNewUploadFiles(Array.from(e.target.files || []))}
                        className="input-premium mt-1 !py-1.5 text-xs"
                      />
                    </div>
                    <div>
                      <label className="text-xs font-semibold">Video URL (Optional)</label>
                      <input value={editForm.video_url} onChange={(e) => setEditForm({ ...editForm, video_url: e.target.value })} placeholder="https://..." className="input-premium mt-1" />
                    </div>
                  </div>
                </div>

                <div className="flex justify-end gap-2 border-t pt-4" style={{ borderColor: "var(--color-border)" }}>
                  <button type="button" onClick={() => setEditingProp(null)} className="btn-outline-light">Cancel</button>
                  <button type="submit" disabled={editSaving} className="btn-gradient-primary">
                    {editSaving ? "Saving Changes..." : "Save Changes"}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
