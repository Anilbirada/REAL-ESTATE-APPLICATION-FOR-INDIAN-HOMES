"use client";

import React, { useState } from "react";
import { Mail, MapPin, Phone, Send, CheckCircle2, Clock, MessageCircle, Facebook, Instagram, Youtube, Linkedin } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useSiteConfig } from "@/context/SiteConfigContext";

export default function ContactPage() {
  const { config } = useSiteConfig();
  const [form, setForm] = useState({ name: "", email: "", phone: "", message: "" });
  const [statusMsg, setStatusMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setStatusMsg("");
    try {
      const res = await apiFetch("/enquiries", {
        method: "POST",
        body: JSON.stringify({ ...form, enquiry_type: "general" }),
      });
      setStatusMsg(res.message);
      setForm({ name: "", email: "", phone: "", message: "" });
    } catch (err: any) {
      setStatusMsg(`Error: ${err.message}`);
    } finally {
      setBusy(false);
    }
  };

  const whatsappLink = config.whatsapp_number
    ? `https://wa.me/${config.whatsapp_number.replace(/[^0-9]/g, "")}`
    : "";

  const socials = [
    { name: "Facebook", url: config.social_facebook, icon: Facebook },
    { name: "Instagram", url: config.social_instagram, icon: Instagram },
    { name: "YouTube", url: config.social_youtube, icon: Youtube },
    { name: "LinkedIn", url: config.social_linkedin, icon: Linkedin },
  ].filter((s) => Boolean(s.url));

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-14 transition-colors duration-300">
      <div className="mx-auto max-w-5xl px-4 sm:px-6 lg:px-8">
        <div className="text-center">
          <h1 className="text-3xl font-extrabold text-slate-900 sm:text-4xl">Contact {config.company_name}</h1>
          <p className="mt-2 text-slate-600">
            Have a question about buying, selling, renting, or free property listing in Bengaluru? We&apos;re here to help.
          </p>
        </div>

        <div className="mt-10 grid gap-8 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-5">
            {[
              { icon: MapPin, title: "Office Address", value: config.office_address },
              { icon: Phone, title: "Contact Mobile / Phone", value: config.contact_phone },
              { icon: Mail, title: "Official Email", value: config.contact_email },
              { icon: Clock, title: "Business Hours", value: config.business_hours },
            ].map((c) => (
              <div key={c.title} className="card-premium p-5 flex items-start gap-4">
                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
                  <c.icon className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900">{c.title}</h3>
                  <p className="mt-1 text-sm text-slate-600">{c.value}</p>
                </div>
              </div>
            ))}

            {whatsappLink && (
              <a
                href={whatsappLink}
                target="_blank"
                rel="noopener noreferrer"
                className="btn-gradient-emerald w-full py-3"
              >
                <MessageCircle className="h-4 w-4" /> Chat on WhatsApp ({config.whatsapp_number})
              </a>
            )}

            {socials.length > 0 && (
              <div className="card-premium p-5">
                <h3 className="text-sm font-bold text-slate-900">Official Social Channels</h3>
                <div className="mt-3 flex flex-wrap gap-2">
                  {socials.map((s) => (
                    <a
                      key={s.name}
                      href={s.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-outline-light !py-1.5 text-xs"
                    >
                      <s.icon className="h-3.5 w-3.5" /> {s.name}
                    </a>
                  ))}
                </div>
              </div>
            )}
          </div>

          <div className="card-premium p-6 sm:p-8 lg:col-span-7 space-y-6">
            <div>
              <h2 className="text-xl font-bold text-slate-900">Send Us a Message</h2>
              <form onSubmit={handleSubmit} className="mt-5 space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <input required placeholder="Full Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="input-premium" />
                  <input required type="email" placeholder="Email Address" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="input-premium" />
                </div>
                <input required placeholder="Mobile Number (+91...)" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} className="input-premium" />
                <textarea required rows={4} placeholder="Tell us about your property requirement..." value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} className="input-premium" />
                <button type="submit" disabled={busy} className="btn-gradient-primary w-full py-3">
                  <Send className="h-4 w-4" /> {busy ? "Submitting..." : "Submit Enquiry"}
                </button>
                {statusMsg && (
                  <p className={`flex items-center gap-2 rounded-xl p-3 text-sm font-semibold ${statusMsg.startsWith("Error") ? "bg-rose-50 text-rose-700" : "bg-emerald-50 text-emerald-700"}`}>
                    <CheckCircle2 className="h-4 w-4" /> {statusMsg}
                  </p>
                )}
              </form>
            </div>

            {config.maps_embed_url && (
              <div className="overflow-hidden rounded-2xl border" style={{ borderColor: "var(--color-border)" }}>
                <iframe
                  title={`${config.company_name} Location Map`}
                  src={config.maps_embed_url}
                  className="h-56 w-full border-0"
                  loading="lazy"
                />
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
