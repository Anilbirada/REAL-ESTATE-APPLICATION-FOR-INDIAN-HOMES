"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Plus, CheckCircle2, XCircle, Trash2, ExternalLink, MapPin } from "lucide-react";
import { apiFetch } from "@/lib/api";
import {
  BengaluruRegion,
  BengaluruLocality,
  fetchBengaluruRegions,
  fetchBengaluruLocalities,
} from "@/lib/locations";
import { useAuth } from "@/context/AuthContext";

export default function PropertyManagementTab() {
  const { user } = useAuth();
  const [items, setItems] = useState<any[]>([]);
  const [regions, setRegions] = useState<BengaluruRegion[]>([]);
  const [regionLocalities, setRegionLocalities] = useState<BengaluruLocality[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [msg, setMsg] = useState("");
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
    const res = await apiFetch("/properties/my-listings", { auth: true });
    setItems(res || []);
  };

  useEffect(() => {
    load().catch(console.error);
    fetchBengaluruRegions(false).then(setRegions).catch(() => {});
  }, []);

  // Dynamically load localities whenever Region changes
  useEffect(() => {
    if (!form.region_id) {
      setRegionLocalities([]);
      return;
    }
    fetchBengaluruLocalities({ region_id: form.region_id })
      .then(setRegionLocalities)
      .catch(() => setRegionLocalities([]));
  }, [form.region_id]);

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

  const remove = async (id: number) => {
    if (!confirm("Archive this property listing?")) return;
    await apiFetch(`/properties/${id}`, { method: "DELETE", auth: true });
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Bengaluru Property Listings</h2>
          <p className="text-xs text-slate-500">All listings enforce Karnataka → Bengaluru → Region → Locality validation.</p>
        </div>
        <button onClick={() => setShowCreate((s) => !s)} className="btn-gradient-primary">
          <Plus className="h-4 w-4" /> Post Bengaluru Property
        </button>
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
            <div>
              <label className="text-xs font-semibold text-slate-600">7. Latitude</label>
              <input value={form.latitude} onChange={(e) => setForm({ ...form, latitude: e.target.value })} placeholder="12.9698" className="input-premium mt-1" />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-600">Longitude</label>
              <input value={form.longitude} onChange={(e) => setForm({ ...form, longitude: e.target.value })} placeholder="77.7500" className="input-premium mt-1" />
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
            <textarea required rows={3} placeholder="Detailed property description (min 20 chars)..." value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} className="input-premium sm:col-span-3" />
          </div>

          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setShowCreate(false)} className="btn-outline-light">Cancel</button>
            <button type="submit" className="btn-gradient-emerald">Submit Bengaluru Listing</button>
          </div>
        </form>
      )}

      <div className="card-premium overflow-x-auto">
        <table className="w-full min-w-[760px] text-left text-xs">
          <thead className="border-b border-slate-100 bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="p-3.5">Property</th>
              <th className="p-3.5">Region &amp; Locality</th>
              <th className="p-3.5">Price</th>
              <th className="p-3.5">Status</th>
              <th className="p-3.5">Views / Enq</th>
              <th className="p-3.5 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((p) => (
              <tr key={p.id} className="hover:bg-slate-50/70">
                <td className="p-3.5 font-bold text-slate-900">
                  <Link href={`/property/${p.slug}`} className="inline-flex items-center gap-1 hover:text-blue-600">
                    {p.title} <ExternalLink className="h-3 w-3" />
                  </Link>
                  <p className="font-mono text-[10px] font-normal text-slate-500">{p.property_code} {p.is_demo ? "• DEMO" : "• LIVE"}</p>
                </td>
                <td className="p-3.5 text-slate-700">
                  <span className="font-semibold">{p.locality}</span>
                  <p className="text-[11px] text-slate-500">{p.region_name || "Bengaluru"}</p>
                </td>
                <td className="p-3.5 font-bold text-blue-700">{p.price_display}</td>
                <td className="p-3.5">
                  <span className="rounded-full bg-blue-50 px-2.5 py-0.5 font-bold capitalize text-blue-700">{p.status}</span>
                </td>
                <td className="p-3.5 text-slate-600">{p.views_count} / {p.enquiries_count}</td>
                <td className="p-3.5 text-right space-x-1.5">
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
                  <button onClick={() => remove(p.id)} className="inline-flex items-center gap-1 rounded-lg bg-rose-50 px-2 py-1 font-semibold text-rose-600 hover:bg-rose-100">
                    <Trash2 className="h-3.5 w-3.5" />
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
