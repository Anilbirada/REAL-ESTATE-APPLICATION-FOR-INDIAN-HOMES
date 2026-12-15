"use client";

import React, { useState } from "react";
import { Mail, MapPin, Phone, Send, CheckCircle2 } from "lucide-react";
import { apiFetch } from "@/lib/api";

export default function ContactPage() {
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

  return (
    <div className="min-h-screen bg-slate-50/60 py-14">
      <div className="mx-auto max-w-5xl px-4 sm:px-6 lg:px-8">
        <div className="text-center">
          <h1 className="text-3xl font-extrabold text-slate-900 sm:text-4xl">Contact INDIAN HOMES</h1>
          <p className="mt-2 text-slate-600">Have a question about buying, selling, renting, or enterprise real estate CRM? We&apos;re here to help.</p>
        </div>

        <div className="mt-10 grid gap-8 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-5">
            {[
              { icon: MapPin, title: "Headquarters", value: "Whitefield Main Road, Bengaluru, Karnataka 560066" },
              { icon: Phone, title: "Toll-Free Advisory", value: "+91 1800-120-4663 (9 AM – 9 PM IST)" },
              { icon: Mail, title: "Email Support", value: "support@indianhomes.in" },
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
          </div>

          <div className="card-premium p-6 sm:p-8 lg:col-span-7">
            <h2 className="text-xl font-bold text-slate-900">Send Us a Message</h2>
            <form onSubmit={handleSubmit} className="mt-5 space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <input required placeholder="Full Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="input-premium" />
                <input required type="email" placeholder="Email Address" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="input-premium" />
              </div>
              <input required placeholder="Phone Number (+91...)" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} className="input-premium" />
              <textarea required rows={4} placeholder="Tell us about your property requirement..." value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} className="input-premium" />
              <button type="submit" disabled={busy} className="btn-gradient-primary w-full py-3">
                <Send className="h-4 w-4" /> {busy ? "Submitting..." : "Submit Enquiry"}
              </button>
              {statusMsg && (
                <p className="flex items-center gap-2 rounded-xl bg-emerald-50 p-3 text-sm font-semibold text-emerald-700">
                  <CheckCircle2 className="h-4 w-4" /> {statusMsg}
                </p>
              )}
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
