"use client";

import React, { useEffect, useState } from "react";
import { Save, Globe, Phone, Share2, FileText, CheckCircle2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useSiteConfig, SiteConfig } from "@/context/SiteConfigContext";

export default function SiteSettingsTab() {
  const { config, refreshConfig } = useSiteConfig();
  const [form, setForm] = useState<SiteConfig>(config);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    setForm(config);
  }, [config]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg("");
    try {
      await apiFetch("/admin/site-config", {
        method: "PUT",
        auth: true,
        body: JSON.stringify(form),
      });
      await refreshConfig();
      setMsg("Website branding, contact details, social links, and settings updated live!");
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={handleSave} className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-extrabold text-slate-900">Website Branding &amp; Company Settings</h2>
          <p className="text-xs text-slate-500">
            Configure official branding, homepage headline, contact details, social media URLs, and Terms &amp; Conditions without editing code.
          </p>
        </div>
        <button type="submit" disabled={saving} className="btn-gradient-primary text-xs">
          <Save className="h-4 w-4" /> {saving ? "Saving..." : "Save Site Settings"}
        </button>
      </div>

      {msg && (
        <p className={`flex items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-semibold ${msg.startsWith("Error") ? "bg-rose-50 text-rose-700" : "bg-emerald-50 text-emerald-700"}`}>
          <CheckCircle2 className="h-4 w-4" /> {msg}
        </p>
      )}

      {/* Branding & Hero */}
      <div className="card-premium p-5 space-y-4">
        <h3 className="flex items-center gap-2 text-sm font-extrabold text-slate-900">
          <Globe className="h-4 w-4 text-blue-600" /> Branding &amp; Homepage Hero
        </h3>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="text-xs font-bold">Website Display Name</label>
            <input value={form.brand_name} onChange={(e) => setForm({ ...form, brand_name: e.target.value })} className="input-premium mt-1" />
          </div>
          <div>
            <label className="text-xs font-bold">Hero Banner Image URL</label>
            <input value={form.hero_banner_url} onChange={(e) => setForm({ ...form, hero_banner_url: e.target.value })} className="input-premium mt-1" />
          </div>
          <div className="sm:col-span-2">
            <label className="text-xs font-bold">Official Homepage Headline</label>
            <input value={form.hero_headline} onChange={(e) => setForm({ ...form, hero_headline: e.target.value })} className="input-premium mt-1" />
          </div>
          <div className="sm:col-span-2">
            <label className="text-xs font-bold">Homepage Subheadline</label>
            <textarea rows={2} value={form.hero_subheadline} onChange={(e) => setForm({ ...form, hero_subheadline: e.target.value })} className="input-premium mt-1" />
          </div>
        </div>
      </div>

      {/* Contact Information */}
      <div className="card-premium p-5 space-y-4">
        <h3 className="flex items-center gap-2 text-sm font-extrabold text-slate-900">
          <Phone className="h-4 w-4 text-emerald-600" /> Official Company Contact Information
        </h3>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="text-xs font-bold">Company Name</label>
            <input value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} className="input-premium mt-1" />
          </div>
          <div>
            <label className="text-xs font-bold">Official Contact Phone</label>
            <input value={form.contact_phone} onChange={(e) => setForm({ ...form, contact_phone: e.target.value })} className="input-premium mt-1" />
          </div>
          <div>
            <label className="text-xs font-bold">WhatsApp Number (with country code)</label>
            <input placeholder="+9198XXXXXXXX" value={form.whatsapp_number} onChange={(e) => setForm({ ...form, whatsapp_number: e.target.value })} className="input-premium mt-1" />
          </div>
          <div>
            <label className="text-xs font-bold">Official Email</label>
            <input value={form.contact_email} onChange={(e) => setForm({ ...form, contact_email: e.target.value })} className="input-premium mt-1" />
          </div>
          <div>
            <label className="text-xs font-bold">Business Hours</label>
            <input value={form.business_hours} onChange={(e) => setForm({ ...form, business_hours: e.target.value })} className="input-premium mt-1" />
          </div>
          <div>
            <label className="text-xs font-bold">Google Maps Embed URL</label>
            <input placeholder="https://www.google.com/maps/embed?..." value={form.maps_embed_url} onChange={(e) => setForm({ ...form, maps_embed_url: e.target.value })} className="input-premium mt-1" />
          </div>
          <div className="sm:col-span-2">
            <label className="text-xs font-bold">Office Address</label>
            <input value={form.office_address} onChange={(e) => setForm({ ...form, office_address: e.target.value })} className="input-premium mt-1" />
          </div>
        </div>
      </div>

      {/* Social Media */}
      <div className="card-premium p-5 space-y-4">
        <h3 className="flex items-center gap-2 text-sm font-extrabold text-slate-900">
          <Share2 className="h-4 w-4 text-purple-600" /> Official Social Media URLs
        </h3>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="text-xs font-bold">Facebook URL</label>
            <input placeholder="https://facebook.com/..." value={form.social_facebook} onChange={(e) => setForm({ ...form, social_facebook: e.target.value })} className="input-premium mt-1" />
          </div>
          <div>
            <label className="text-xs font-bold">Instagram URL</label>
            <input placeholder="https://instagram.com/..." value={form.social_instagram} onChange={(e) => setForm({ ...form, social_instagram: e.target.value })} className="input-premium mt-1" />
          </div>
          <div>
            <label className="text-xs font-bold">YouTube URL</label>
            <input placeholder="https://youtube.com/..." value={form.social_youtube} onChange={(e) => setForm({ ...form, social_youtube: e.target.value })} className="input-premium mt-1" />
          </div>
          <div>
            <label className="text-xs font-bold">LinkedIn URL</label>
            <input placeholder="https://linkedin.com/company/..." value={form.social_linkedin} onChange={(e) => setForm({ ...form, social_linkedin: e.target.value })} className="input-premium mt-1" />
          </div>
        </div>
      </div>

      {/* Terms & Footer */}
      <div className="card-premium p-5 space-y-4">
        <h3 className="flex items-center gap-2 text-sm font-extrabold text-slate-900">
          <FileText className="h-4 w-4 text-amber-600" /> Terms &amp; Footer Content
        </h3>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="text-xs font-bold">Terms Version</label>
            <input value={form.terms_version} onChange={(e) => setForm({ ...form, terms_version: e.target.value })} className="input-premium mt-1" />
          </div>
          <div>
            <label className="text-xs font-bold">Footer Notice</label>
            <input value={form.footer_note} onChange={(e) => setForm({ ...form, footer_note: e.target.value })} className="input-premium mt-1" />
          </div>
          <div className="sm:col-span-2">
            <label className="text-xs font-bold">Additional Terms &amp; Conditions Note</label>
            <textarea rows={2} value={form.terms_custom_note} onChange={(e) => setForm({ ...form, terms_custom_note: e.target.value })} className="input-premium mt-1" />
          </div>
        </div>
      </div>
    </form>
  );
}
