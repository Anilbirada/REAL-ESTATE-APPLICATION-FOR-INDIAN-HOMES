"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  LayoutGrid, Users, UserCheck, Building2, PhoneCall, CalendarCheck, Kanban,
  Activity, FileSpreadsheet, Download, Plus, RefreshCw, CheckCircle2, Search,
  Menu, X, ArrowUpRight,
} from "lucide-react";
import { apiFetch, API_V1, formatINR } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";

const KANBAN_COLUMNS = [
  { id: "new", label: "New", color: "border-t-blue-600" },
  { id: "contacted", label: "Contacted", color: "border-t-sky-500" },
  { id: "qualified", label: "Qualified", color: "border-t-indigo-600" },
  { id: "property_shortlisted", label: "Shortlisted", color: "border-t-violet-600" },
  { id: "visit_scheduled", label: "Visit Scheduled", color: "border-t-amber-500" },
  { id: "negotiation", label: "Negotiation", color: "border-t-orange-500" },
  { id: "converted", label: "Converted", color: "border-t-emerald-600" },
  { id: "lost", label: "Lost", color: "border-t-rose-500" },
];

const NAV_ITEMS = [
  { id: "overview", label: "CRM Overview", icon: LayoutGrid },
  { id: "leads", label: "Leads", icon: Users },
  { id: "pipeline", label: "Sales Pipeline", icon: Kanban },
  { id: "customers", label: "Customers", icon: UserCheck },
  { id: "buyers", label: "Buyers", icon: UserCheck },
  { id: "sellers", label: "Sellers", icon: Building2 },
  { id: "tenants", label: "Tenants", icon: UserCheck },
  { id: "landlords", label: "Landlords", icon: Building2 },
  { id: "agents", label: "Agents", icon: Users },
  { id: "enquiries", label: "Enquiries", icon: PhoneCall },
  { id: "followups", label: "Follow-ups", icon: CalendarCheck },
  { id: "visits", label: "Property Visits", icon: CalendarCheck },
  { id: "activities", label: "Activities", icon: Activity },
  { id: "reports", label: "Reports & Exports", icon: FileSpreadsheet },
];

function CrmWorkspaceInner() {
  const { user, loading: authLoading } = useAuth();
  const { t } = useLanguage();
  const searchParams = useSearchParams();
  const [section, setSection] = useState(searchParams.get("section") || "overview");
  const [includeDemo, setIncludeDemo] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [dragLeadId, setDragLeadId] = useState<number | null>(null);

  const [leads, setLeads] = useState<any[]>([]);
  const [customers, setCustomers] = useState<any[]>([]);
  const [agents, setAgents] = useState<any[]>([]);
  const [enquiries, setEnquiries] = useState<any[]>([]);
  const [followups, setFollowups] = useState<any[]>([]);
  const [visits, setVisits] = useState<any[]>([]);

  // Quick Add forms
  const [newCustomer, setNewCustomer] = useState({
    full_name: "", phone: "", email: "", customer_type: "buyer", property_interest: "buy", preferred_location: "Whitefield", budget_max_inr: "12000000", notes: "",
  });
  const [newFollowup, setNewFollowup] = useState({
    lead_id: "", scheduled_at: new Date(Date.now() + 86400000).toISOString().slice(0, 16), contact_method: "phone", notes: "",
  });

  const isAuthorized = ["super_admin", "admin", "sales_manager", "property_manager", "agent"].includes(user?.role || "");
  const isAdmin = ["super_admin", "admin"].includes(user?.role || "");

  const loadAll = async (demo = includeDemo) => {
    setLoading(true);
    setErr("");
    try {
      const [lRes, cRes, aRes, eRes, fRes, vRes] = await Promise.all([
        apiFetch(`/crm/leads/v2?include_demo=${demo}&page_size=200`, { auth: true }),
        apiFetch(`/crm/customers?include_demo=${demo}&page_size=200`, { auth: true }),
        apiFetch(`/crm/agents?include_demo=${demo}`, { auth: true }),
        apiFetch("/enquiries", { auth: true }).catch(() => []),
        apiFetch(`/crm/followups?include_demo=${demo}`, { auth: true }),
        apiFetch("/site-visits", { auth: true }).catch(() => []),
      ]);
      const lItems = lRes?.items || [];
      setLeads(lItems);
      setCustomers(cRes?.items || []);
      setAgents(Array.isArray(aRes) ? aRes : []);
      setEnquiries(Array.isArray(eRes) ? eRes : []);
      setFollowups(Array.isArray(fRes) ? fRes : []);
      setVisits(Array.isArray(vRes) ? vRes : []);
      if (lItems.length && !newFollowup.lead_id) {
        setNewFollowup((f) => ({ ...f, lead_id: String(lItems[0].id) }));
      }
    } catch (e: any) {
      setErr(e?.message || "Failed to load CRM data.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user && isAuthorized) loadAll(includeDemo);
    else if (!authLoading) setLoading(false);
  }, [user, authLoading, isAuthorized, includeDemo]);

  const moveLead = async (leadId: number, status: string, assigned_agent_id?: number) => {
    setMsg("");
    setErr("");
    try {
      await apiFetch(`/crm/leads/${leadId}/pipeline`, {
        method: "PUT",
        auth: true,
        body: JSON.stringify({ status, assigned_agent_id }),
      });
      setMsg(`Lead #${leadId} updated to ${status.replace(/_/g, " ")}.`);
      await loadAll();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to update lead.");
    }
  };

  const createCustomer = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      const res = await apiFetch("/crm/customers", {
        method: "POST",
        auth: true,
        body: JSON.stringify({ ...newCustomer, budget_max_inr: Number(newCustomer.budget_max_inr) || undefined }),
      });
      setMsg(res.deduplicated ? `Existing customer ${res.customer_code} reused (duplicate prevented).` : `Customer ${res.customer_code} created.`);
      setNewCustomer({ full_name: "", phone: "", email: "", customer_type: "buyer", property_interest: "buy", preferred_location: "Whitefield", budget_max_inr: "12000000", notes: "" });
      await loadAll();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to create customer.");
    }
  };

  const createFollowup = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      await apiFetch("/crm/followups", {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          lead_id: Number(newFollowup.lead_id),
          scheduled_at: new Date(newFollowup.scheduled_at).toISOString(),
          contact_method: newFollowup.contact_method,
          notes: newFollowup.notes,
        }),
      });
      setMsg("Follow-up scheduled.");
      setNewFollowup((f) => ({ ...f, notes: "" }));
      await loadAll();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to schedule follow-up.");
    }
  };

  const completeFollowup = async (id: number) => {
    const outcome = prompt("Enter call/meeting outcome:") || "Customer contacted successfully.";
    await apiFetch(`/crm/followups/${id}`, {
      method: "PATCH",
      auth: true,
      body: JSON.stringify({ status: "completed", outcome }),
    });
    setMsg("Follow-up marked completed.");
    await loadAll();
  };

  const toggleAgent = async (id: number, isActive: boolean) => {
    await apiFetch(`/crm/agents/${id}/status`, {
      method: "PATCH",
      auth: true,
      body: JSON.stringify({ is_active: !isActive }),
    });
    setMsg(`Agent #${id} ${!isActive ? "activated" : "deactivated"}.`);
    await loadAll();
  };

  if (authLoading) return <div className="p-16 text-center text-sm text-slate-500">{t("common.actions.loading")}</div>;

  if (!user || !isAuthorized) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-4">
        <h1 className="text-2xl font-extrabold text-slate-900">{t("pages.crm.title")}</h1>
        <p className="text-sm text-slate-600">{t("pages.crm.subtitle")}</p>
        <Link href="/login?next=/crm" className="btn-gradient-primary">{t("common.nav.login")}</Link>
      </div>
    );
  }

  const filteredCustomers = customers.filter((c) => {
    if (section === "buyers" && c.customer_type !== "buyer") return false;
    if (section === "sellers" && c.customer_type !== "seller") return false;
    if (section === "tenants" && c.customer_type !== "tenant") return false;
    if (section === "landlords" && c.customer_type !== "landlord") return false;
    if (search && !`${c.full_name} ${c.phone} ${c.preferred_location}`.toLowerCase().includes(search.toLowerCase())) return false;
    return true;
  });

  const filteredLeads = leads.filter((l) => !search || `${l.customer_name} ${l.customer_phone} ${l.preferred_location} ${l.lead_code}`.toLowerCase().includes(search.toLowerCase()));

  return (
    <div className="min-h-screen bg-slate-50 py-6 pb-16">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        {/* Top Bar */}
        <div className="mb-5 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button type="button" onClick={() => setDrawerOpen((o) => !o)} className="lg:hidden rounded-xl border border-slate-200 p-2">
              {drawerOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
            <div>
              <span className="rounded-full bg-blue-600 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-white">{t("pages.crm.badge")}</span>
              <h1 className="mt-1 text-xl font-extrabold text-slate-900">{t("pages.crm.title")}</h1>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-bold text-amber-900">
              <input type="checkbox" checked={includeDemo} onChange={(e) => setIncludeDemo(e.target.checked)} />
              Demo Mode
            </label>
            <Link href="/executive-dashboard" className="rounded-xl bg-blue-600 px-3.5 py-1.5 text-xs font-extrabold text-white inline-flex items-center gap-1">
              {t("pages.executive.title")} <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
            <button type="button" onClick={() => loadAll()} className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-bold text-slate-700 inline-flex items-center gap-1">
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> {t("common.actions.refresh")}
            </button>
          </div>
        </div>

        {err && <div className="mb-4 rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs font-bold text-rose-700">{err}</div>}
        {msg && <div className="mb-4 rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs font-bold text-emerald-700">{msg}</div>}

        <div className="grid gap-5 lg:grid-cols-12">
          {/* Responsive Sidebar / Drawer */}
          <aside className={`lg:col-span-3 ${drawerOpen ? "block" : "hidden lg:block"}`}>
            <div className="rounded-2xl border border-slate-200 bg-white p-2.5 shadow-sm space-y-1">
              {NAV_ITEMS.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => { setSection(item.id); setDrawerOpen(false); }}
                  className={`flex w-full items-center gap-2.5 rounded-xl px-3 py-2 text-xs font-bold transition ${
                    section === item.id ? "bg-blue-600 text-white shadow-sm" : "text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  <item.icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </button>
              ))}
            </div>
          </aside>

          {/* Main Panel */}
          <main className="lg:col-span-9 space-y-5 min-w-0">
            {/* Search bar on list views */}
            {["leads", "customers", "buyers", "sellers", "tenants", "landlords"].includes(section) && (
              <div className="relative">
                <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search by name, phone, Bengaluru locality, or code..."
                  className="input-premium !pl-9 text-xs bg-white"
                />
              </div>
            )}

            {/* CRM OVERVIEW */}
            {section === "overview" && (
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {[
                  { label: "Total Leads", val: leads.length, go: "leads" },
                  { label: "Customers", val: customers.length, go: "customers" },
                  { label: "Enquiries", val: enquiries.length, go: "enquiries" },
                  { label: "Pending Follow-ups", val: followups.filter((f) => f.status !== "completed").length, go: "followups" },
                  { label: "Property Visits", val: visits.length, go: "visits" },
                  { label: "Converted Deals", val: leads.filter((l) => l.status === "converted").length, go: "pipeline" },
                  { label: "Active Agents", val: agents.filter((a) => a.is_active).length, go: "agents" },
                  { label: "Pipeline Value", val: formatINR(leads.reduce((acc, l) => acc + (l.budget_inr || 0), 0)), go: "pipeline" },
                ].map((k) => (
                  <button key={k.label} type="button" onClick={() => setSection(k.go)} className="rounded-2xl border border-slate-200 bg-white p-4 text-left shadow-sm hover:border-blue-400 transition">
                    <p className="text-[11px] font-bold text-slate-500">{k.label}</p>
                    <p className="mt-1 text-xl font-extrabold text-slate-900">{k.val}</p>
                  </button>
                ))}
              </div>
            )}

            {/* DRAG-AND-DROP SALES PIPELINE KANBAN */}
            {section === "pipeline" && (
              <div className="overflow-x-auto pb-2">
                <div className="flex gap-3 min-w-[1100px]">
                  {KANBAN_COLUMNS.map((col) => {
                    const colLeads = leads.filter((l) => l.status === col.id);
                    return (
                      <div
                        key={col.id}
                        onDragOver={(e) => e.preventDefault()}
                        onDrop={() => { if (dragLeadId) { moveLead(dragLeadId, col.id); setDragLeadId(null); } }}
                        className={`w-56 shrink-0 rounded-2xl border border-slate-200 border-t-4 ${col.color} bg-slate-100/70 p-2.5 space-y-2`}
                      >
                        <div className="flex items-center justify-between px-1">
                          <span className="text-xs font-extrabold text-slate-800">{col.label}</span>
                          <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-extrabold text-slate-600">{colLeads.length}</span>
                        </div>
                        <div className="space-y-2 min-h-[160px]">
                          {colLeads.map((l) => (
                            <div
                              key={l.id}
                              draggable
                              onDragStart={() => setDragLeadId(l.id)}
                              className="cursor-grab rounded-xl border border-slate-200 bg-white p-3 shadow-sm space-y-1.5 text-xs active:cursor-grabbing"
                            >
                              <div className="flex items-center justify-between">
                                <span className="font-mono text-[10px] font-bold text-blue-700">{l.lead_code}</span>
                                <span className="rounded-full bg-amber-50 px-1.5 py-0.5 text-[9px] font-extrabold uppercase text-amber-800">{l.priority}</span>
                              </div>
                              <p className="font-extrabold text-slate-900">{l.customer_name}</p>
                              <p className="text-[11px] text-slate-500">{l.preferred_location} • {l.source}</p>
                              {l.budget_inr ? <p className="text-[11px] font-bold text-emerald-700">{formatINR(l.budget_inr)}</p> : null}
                              <select
                                value={l.status}
                                onChange={(e) => moveLead(l.id, e.target.value)}
                                className="w-full rounded-lg border border-slate-200 bg-slate-50 px-1.5 py-1 text-[10px] font-bold"
                              >
                                {KANBAN_COLUMNS.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
                                <option value="not_interested">Not Interested</option>
                                <option value="on_hold">On Hold</option>
                              </select>
                            </div>
                          ))}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* LEADS TABLE */}
            {section === "leads" && (
              <div className="rounded-2xl border border-slate-200 bg-white shadow-sm overflow-x-auto">
                <table className="w-full min-w-[780px] text-left text-xs">
                  <thead className="border-b bg-slate-50 uppercase text-slate-600">
                    <tr>
                      <th className="p-3">Lead / Customer</th>
                      <th className="p-3">Location &amp; Budget</th>
                      <th className="p-3">Source</th>
                      <th className="p-3">Assigned Agent</th>
                      <th className="p-3">Stage</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredLeads.map((l) => (
                      <tr key={l.id} className="hover:bg-slate-50">
                        <td className="p-3">
                          <p className="font-mono text-[10px] font-bold text-blue-700">{l.lead_code} {l.is_demo ? "• DEMO" : ""}</p>
                          <p className="font-extrabold text-slate-900">{l.customer_name}</p>
                          <p className="text-[11px] text-slate-500">{l.customer_phone}</p>
                        </td>
                        <td className="p-3">
                          <p className="font-bold">{l.preferred_location}</p>
                          <p className="text-[11px] text-emerald-700 font-semibold">{l.budget_inr ? formatINR(l.budget_inr) : "—"}</p>
                        </td>
                        <td className="p-3 capitalize">{l.source?.replace(/_/g, " ")}</td>
                        <td className="p-3">
                          <select
                            value={l.assigned_agent_id || ""}
                            onChange={(e) => moveLead(l.id, l.status, Number(e.target.value) || undefined)}
                            className="input-premium !py-1 text-xs"
                          >
                            <option value="">Unassigned</option>
                            {agents.map((a) => <option key={a.id} value={a.id}>{a.full_name}</option>)}
                          </select>
                        </td>
                        <td className="p-3">
                          <select value={l.status} onChange={(e) => moveLead(l.id, e.target.value)} className="input-premium !py-1 text-xs">
                            {KANBAN_COLUMNS.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
                            <option value="not_interested">Not Interested</option>
                            <option value="on_hold">On Hold</option>
                          </select>
                        </td>
                      </tr>
                    ))}
                    {filteredLeads.length === 0 && <tr><td colSpan={5} className="p-6 text-center text-slate-500">No leads found. Toggle Demo Mode or submit a property enquiry.</td></tr>}
                  </tbody>
                </table>
              </div>
            )}

            {/* CUSTOMERS / BUYERS / SELLERS / TENANTS / LANDLORDS */}
            {["customers", "buyers", "sellers", "tenants", "landlords"].includes(section) && (
              <div className="space-y-4">
                <form onSubmit={createCustomer} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-3">
                  <h2 className="text-xs font-extrabold text-slate-900 flex items-center gap-1.5"><Plus className="h-4 w-4 text-blue-600" /> Add Customer Profile (Auto-Deduplicated)</h2>
                  <div className="grid gap-2.5 sm:grid-cols-4">
                    <input required placeholder="Full Name *" value={newCustomer.full_name} onChange={(e) => setNewCustomer({ ...newCustomer, full_name: e.target.value })} className="input-premium !py-1.5 text-xs" />
                    <input required placeholder="Phone *" value={newCustomer.phone} onChange={(e) => setNewCustomer({ ...newCustomer, phone: e.target.value })} className="input-premium !py-1.5 text-xs" />
                    <input placeholder="Email" value={newCustomer.email} onChange={(e) => setNewCustomer({ ...newCustomer, email: e.target.value })} className="input-premium !py-1.5 text-xs" />
                    <select value={newCustomer.customer_type} onChange={(e) => setNewCustomer({ ...newCustomer, customer_type: e.target.value })} className="input-premium !py-1.5 text-xs">
                      {["buyer", "seller", "tenant", "landlord", "investor", "general"].map((t) => <option key={t} value={t}>{t}</option>)}
                    </select>
                    <input placeholder="Preferred Bengaluru Locality" value={newCustomer.preferred_location} onChange={(e) => setNewCustomer({ ...newCustomer, preferred_location: e.target.value })} className="input-premium !py-1.5 text-xs sm:col-span-2" />
                    <input type="number" placeholder="Max Budget (INR)" value={newCustomer.budget_max_inr} onChange={(e) => setNewCustomer({ ...newCustomer, budget_max_inr: e.target.value })} className="input-premium !py-1.5 text-xs" />
                    <button type="submit" className="rounded-xl bg-blue-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-blue-700">Save Customer</button>
                  </div>
                </form>

                <div className="rounded-2xl border border-slate-200 bg-white shadow-sm overflow-x-auto">
                  <table className="w-full min-w-[700px] text-left text-xs">
                    <thead className="border-b bg-slate-50 uppercase text-slate-600">
                      <tr><th className="p-3">Customer</th><th className="p-3">Category</th><th className="p-3">Location &amp; Budget</th><th className="p-3">Agent</th><th className="p-3">Status</th></tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {filteredCustomers.map((c) => (
                        <tr key={c.id} className="hover:bg-slate-50">
                          <td className="p-3"><p className="font-mono text-[10px] font-bold text-blue-700">{c.customer_code}</p><p className="font-extrabold">{c.full_name}</p><p className="text-[11px] text-slate-500">{c.phone} {c.email ? `• ${c.email}` : ""}</p></td>
                          <td className="p-3 uppercase font-bold text-[10px]">{c.customer_type}</td>
                          <td className="p-3"><p className="font-bold">{c.preferred_location || "Bengaluru"}</p><p className="text-[11px] text-emerald-700">{c.budget_max_inr ? formatINR(c.budget_max_inr) : "—"}</p></td>
                          <td className="p-3">{c.assigned_agent_name || "Unassigned"}</td>
                          <td className="p-3 uppercase font-bold text-[10px]">{c.status}</td>
                        </tr>
                      ))}
                      {filteredCustomers.length === 0 && <tr><td colSpan={5} className="p-6 text-center text-slate-500">No customers in this category yet.</td></tr>}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* AGENTS */}
            {section === "agents" && (
              <div className="rounded-2xl border border-slate-200 bg-white shadow-sm overflow-x-auto">
                <table className="w-full min-w-[720px] text-left text-xs">
                  <thead className="border-b bg-slate-50 uppercase text-slate-600">
                    <tr><th className="p-3">Agent</th><th className="p-3">Assigned</th><th className="p-3">Qualified</th><th className="p-3">Converted</th><th className="p-3">Conv %</th><th className="p-3">Follow-ups</th><th className="p-3 text-right">Status</th></tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {agents.map((a) => (
                      <tr key={a.id}>
                        <td className="p-3"><p className="font-mono text-[10px] font-bold text-blue-700">{a.agent_code}</p><p className="font-extrabold">{a.full_name}</p><p className="text-[11px] text-slate-500">{a.specialization}</p></td>
                        <td className="p-3 font-bold">{a.metrics.total_assigned_leads}</td>
                        <td className="p-3">{a.metrics.qualified_leads}</td>
                        <td className="p-3 font-bold text-emerald-700">{a.metrics.converted_leads}</td>
                        <td className="p-3 font-extrabold text-blue-700">{a.metrics.conversion_pct}%</td>
                        <td className="p-3">{a.metrics.pending_followups}</td>
                        <td className="p-3 text-right">
                          {isAdmin ? (
                            <button type="button" onClick={() => toggleAgent(a.id, a.is_active)} className={`rounded-lg px-2.5 py-1 text-[11px] font-bold ${a.is_active ? "bg-emerald-100 text-emerald-800" : "bg-slate-200 text-slate-700"}`}>
                              {a.is_active ? "Active" : "Inactive"}
                            </button>
                          ) : (
                            <span className="font-bold">{a.is_active ? "Active" : "Inactive"}</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* ENQUIRIES */}
            {section === "enquiries" && (
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-2.5 text-xs">
                <h2 className="font-extrabold text-sm">Property Enquiries (Auto-Synced to Leads)</h2>
                {enquiries.map((e) => (
                  <div key={e.id} className="border-t pt-2.5 flex flex-wrap justify-between gap-2">
                    <div><p className="font-extrabold">{e.name} ({e.phone}) — {e.property_title}</p><p className="text-slate-500">{e.message}</p></div>
                    <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-blue-700 h-fit">{e.status}</span>
                  </div>
                ))}
                {enquiries.length === 0 && <p className="text-slate-500">No enquiries recorded yet.</p>}
              </div>
            )}

            {/* FOLLOW-UPS */}
            {section === "followups" && (
              <div className="space-y-4">
                {leads.length > 0 && (
                  <form onSubmit={createFollowup} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-3">
                    <h2 className="text-xs font-extrabold text-slate-900">Schedule Follow-up</h2>
                    <div className="grid gap-2.5 sm:grid-cols-4">
                      <select value={newFollowup.lead_id} onChange={(e) => setNewFollowup({ ...newFollowup, lead_id: e.target.value })} className="input-premium !py-1.5 text-xs">
                        {leads.map((l) => <option key={l.id} value={l.id}>{l.lead_code} — {l.customer_name}</option>)}
                      </select>
                      <input type="datetime-local" value={newFollowup.scheduled_at} onChange={(e) => setNewFollowup({ ...newFollowup, scheduled_at: e.target.value })} className="input-premium !py-1.5 text-xs" />
                      <select value={newFollowup.contact_method} onChange={(e) => setNewFollowup({ ...newFollowup, contact_method: e.target.value })} className="input-premium !py-1.5 text-xs">
                        <option value="phone">Phone Call</option>
                        <option value="whatsapp">WhatsApp</option>
                        <option value="email">Email</option>
                        <option value="in_person">In-Person Meeting</option>
                      </select>
                      <input required placeholder="Follow-up notes *" value={newFollowup.notes} onChange={(e) => setNewFollowup({ ...newFollowup, notes: e.target.value })} className="input-premium !py-1.5 text-xs" />
                    </div>
                    <button type="submit" className="rounded-xl bg-blue-600 px-3.5 py-1.5 text-xs font-bold text-white">Add Follow-up</button>
                  </form>
                )}
                <div className="space-y-2.5">
                  {followups.map((f) => (
                    <div key={f.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm flex flex-wrap items-center justify-between gap-3 text-xs">
                      <div>
                        <p className="font-extrabold">{f.followup_code} — {f.customer_name} ({f.contact_method})</p>
                        <p className="text-slate-500">{f.notes} • Scheduled: {new Date(f.scheduled_at).toLocaleString("en-IN")}</p>
                        {f.outcome && <p className="text-emerald-700 font-semibold">Outcome: {f.outcome}</p>}
                      </div>
                      <div className="flex items-center gap-2">
                        <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-extrabold uppercase ${f.status === "overdue" ? "bg-rose-100 text-rose-700" : f.status === "completed" ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-800"}`}>{f.status}</span>
                        {f.status !== "completed" && (
                          <button type="button" onClick={() => completeFollowup(f.id)} className="rounded-lg bg-emerald-600 px-2.5 py-1 text-[11px] font-bold text-white inline-flex items-center gap-1">
                            <CheckCircle2 className="h-3 w-3" /> Complete
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* PROPERTY VISITS */}
            {section === "visits" && (
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-2.5 text-xs">
                <h2 className="font-extrabold text-sm">Scheduled Property Visits &amp; Appointments</h2>
                {visits.map((v) => (
                  <div key={v.id} className="border-t pt-2.5 flex flex-wrap justify-between gap-2">
                    <div><p className="font-extrabold">{v.visitor_name} — {v.property_title}</p><p className="text-slate-500">{v.visit_date} ({v.time_slot}) • Agent: {v.agent_name || "Unassigned"}</p></div>
                    <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-indigo-700 h-fit">{v.status}</span>
                  </div>
                ))}
                {visits.length === 0 && <p className="text-slate-500">No property visits scheduled yet.</p>}
              </div>
            )}

            {/* ACTIVITIES */}
            {section === "activities" && (
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-2.5 text-xs">
                <h2 className="font-extrabold text-sm">CRM Activity Stream</h2>
                {leads.flatMap((l) => (l.activities || []).map((a: any) => ({ ...a, lead_code: l.lead_code, customer_name: l.customer_name }))).slice(0, 30).map((a: any) => (
                  <div key={a.id} className="border-l-2 border-blue-600 pl-3 py-1">
                    <p className="font-bold">{a.lead_code} ({a.customer_name}): {a.content}</p>
                    <p className="text-[11px] text-slate-500">{a.activity_type} • {a.created_at ? new Date(a.created_at).toLocaleString("en-IN") : ""}</p>
                  </div>
                ))}
              </div>
            )}

            {/* REPORTS & CSV / PDF EXPORTS */}
            {section === "reports" && (
              <div className="grid gap-3 sm:grid-cols-2">
                {[
                  { key: "lead_generation", title: "Lead Generation Report" },
                  { key: "lead_conversion", title: "Lead Conversion Report" },
                  { key: "agent_performance", title: "Agent Performance Report" },
                  { key: "customer_acquisition", title: "Customer Acquisition Report" },
                  { key: "property_enquiries", title: "Property Enquiry Report" },
                  { key: "followups", title: "Follow-up Activity Report" },
                  { key: "appointments", title: "Appointments & Visits Report" },
                  { key: "location_performance", title: "Bengaluru Location Performance" },
                ].map((r) => (
                  <div key={r.key} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm flex items-center justify-between gap-2">
                    <p className="text-xs font-extrabold text-slate-900">{r.title}</p>
                    <div className="flex gap-1.5">
                      <a href={`${API_V1}/crm/reports/${r.key}/export?format=csv&include_demo=${includeDemo}`} className="rounded-lg border border-slate-200 px-2.5 py-1 text-[11px] font-bold text-slate-700 hover:bg-slate-50 inline-flex items-center gap-1">
                        <Download className="h-3 w-3" /> CSV
                      </a>
                      <a href={`${API_V1}/crm/reports/${r.key}/export?format=pdf&include_demo=${includeDemo}`} target="_blank" rel="noopener noreferrer" className="rounded-lg bg-blue-600 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-blue-700 inline-flex items-center gap-1">
                        <Download className="h-3 w-3" /> PDF
                      </a>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </main>
        </div>
      </div>
    </div>
  );
}

export default function CrmWorkspacePage() {
  return (
    <Suspense fallback={<div className="p-16 text-center text-sm text-slate-500">Loading CRM Suite...</div>}>
      <CrmWorkspaceInner />
    </Suspense>
  );
}
