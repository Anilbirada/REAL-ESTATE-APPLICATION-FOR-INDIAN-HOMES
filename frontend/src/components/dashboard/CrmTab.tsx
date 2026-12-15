"use client";

import React, { useEffect, useState } from "react";
import { Plus, Phone, Mail, MessageSquare } from "lucide-react";
import { apiFetch, formatINR } from "@/lib/api";

const STATUSES = ["new", "contacted", "interested", "site_visit_scheduled", "negotiation", "converted", "lost"];

export default function CrmTab() {
  const [leads, setLeads] = useState<any[]>([]);
  const [stats, setStats] = useState<any>(null);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    customer_name: "", customer_email: "", customer_phone: "", source: "website", priority: "high", preferred_city: "Bengaluru", budget_inr: "12000000", notes: "",
  });
  const [noteInputs, setNoteInputs] = useState<Record<number, string>>({});

  const load = async () => {
    const [lRes, sRes] = await Promise.all([
      apiFetch("/crm/leads", { auth: true }),
      apiFetch("/crm/stats", { auth: true }),
    ]);
    setLeads(lRes || []);
    setStats(sRes);
  };

  useEffect(() => {
    load().catch(console.error);
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/crm/leads", {
      method: "POST",
      auth: true,
      body: JSON.stringify({ ...form, budget_inr: Number(form.budget_inr) || null }),
    });
    setShowForm(false);
    setForm({ customer_name: "", customer_email: "", customer_phone: "", source: "website", priority: "high", preferred_city: "Bengaluru", budget_inr: "12000000", notes: "" });
    await load();
  };

  const updateStatus = async (leadId: number, status: string) => {
    await apiFetch(`/crm/leads/${leadId}`, { method: "PUT", auth: true, body: JSON.stringify({ status }) });
    await load();
  };

  const addNote = async (leadId: number) => {
    const content = noteInputs[leadId]?.trim();
    if (!content) return;
    await apiFetch(`/crm/leads/${leadId}/activities`, {
      method: "POST",
      auth: true,
      body: JSON.stringify({ activity_type: "note", content }),
    });
    setNoteInputs({ ...noteInputs, [leadId]: "" });
    await load();
  };

  return (
    <div className="space-y-6">
      {/* CRM Summary Bar */}
      {stats && (
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="card-premium p-5">
            <p className="text-xs font-bold uppercase text-slate-500">Total Pipeline Leads</p>
            <p className="mt-1 text-3xl font-extrabold text-blue-700">{stats.total_leads}</p>
          </div>
          <div className="card-premium p-5">
            <p className="text-xs font-bold uppercase text-slate-500">Converted Deals</p>
            <p className="mt-1 text-3xl font-extrabold text-emerald-600">{stats.converted_leads}</p>
          </div>
          <div className="card-premium p-5">
            <p className="text-xs font-bold uppercase text-slate-500">Conversion Rate</p>
            <p className="mt-1 text-3xl font-extrabold text-purple-600">{stats.conversion_rate_pct}%</p>
          </div>
        </div>
      )}

      <div className="flex items-center justify-between">
        <h2 className="text-xl font-bold text-slate-900">Real Estate Sales Pipeline</h2>
        <button onClick={() => setShowForm((s) => !s)} className="btn-gradient-primary">
          <Plus className="h-4 w-4" /> Add Lead
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleCreate} className="card-premium p-5 grid gap-3 sm:grid-cols-3">
          <input required placeholder="Customer Name" value={form.customer_name} onChange={(e) => setForm({ ...form, customer_name: e.target.value })} className="input-premium" />
          <input required type="email" placeholder="Customer Email" value={form.customer_email} onChange={(e) => setForm({ ...form, customer_email: e.target.value })} className="input-premium" />
          <input required placeholder="Phone (+91...)" value={form.customer_phone} onChange={(e) => setForm({ ...form, customer_phone: e.target.value })} className="input-premium" />
          <input placeholder="Preferred City" value={form.preferred_city} onChange={(e) => setForm({ ...form, preferred_city: e.target.value })} className="input-premium" />
          <input type="number" placeholder="Budget (₹ INR)" value={form.budget_inr} onChange={(e) => setForm({ ...form, budget_inr: e.target.value })} className="input-premium" />
          <select value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })} className="input-premium">
            <option value="low">Priority: Low</option>
            <option value="medium">Priority: Medium</option>
            <option value="high">Priority: High</option>
            <option value="urgent">Priority: Urgent</option>
          </select>
          <input placeholder="Notes" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} className="input-premium sm:col-span-2" />
          <button type="submit" className="btn-gradient-emerald">Save Lead</button>
        </form>
      )}

      {/* Leads List */}
      <div className="space-y-4">
        {leads.map((lead) => (
          <div key={lead.id} className="card-premium p-5">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <h3 className="text-base font-bold text-slate-900">{lead.customer_name}</h3>
                  <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-[11px] font-bold uppercase text-blue-700">{lead.priority}</span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-600">{lead.source}</span>
                </div>
                <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-slate-600">
                  <span className="inline-flex items-center gap-1"><Phone className="h-3.5 w-3.5 text-blue-500" /> {lead.customer_phone}</span>
                  <span className="inline-flex items-center gap-1"><Mail className="h-3.5 w-3.5 text-purple-500" /> {lead.customer_email}</span>
                  {lead.budget_inr && <span className="font-bold text-emerald-700">Budget: {formatINR(lead.budget_inr)}</span>}
                </div>
                {lead.property_title && <p className="mt-1 text-xs font-semibold text-slate-700">Property: {lead.property_title}</p>}
              </div>

              <select
                value={lead.status}
                onChange={(e) => updateStatus(lead.id, e.target.value)}
                className="input-premium !w-48 text-xs font-bold capitalize"
              >
                {STATUSES.map((st) => (
                  <option key={st} value={st}>{st.replace(/_/g, " ")}</option>
                ))}
              </select>
            </div>

            {/* Activities & Quick Note */}
            <div className="mt-4 border-t border-slate-100 pt-3">
              <div className="flex gap-2">
                <input
                  value={noteInputs[lead.id] || ""}
                  onChange={(e) => setNoteInputs({ ...noteInputs, [lead.id]: e.target.value })}
                  placeholder="Log call, follow-up, or negotiation note..."
                  className="input-premium !py-1.5 text-xs"
                />
                <button onClick={() => addNote(lead.id)} className="btn-outline-light !py-1.5 text-xs shrink-0">
                  <MessageSquare className="h-3.5 w-3.5" /> Add Note
                </button>
              </div>
              {lead.activities?.length > 0 && (
                <div className="mt-2.5 space-y-1">
                  {lead.activities.slice(0, 3).map((act: any) => (
                    <p key={act.id} className="text-xs text-slate-500">
                      <span className="font-semibold text-slate-700 capitalize">[{act.activity_type}]</span> {act.content}
                    </p>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
