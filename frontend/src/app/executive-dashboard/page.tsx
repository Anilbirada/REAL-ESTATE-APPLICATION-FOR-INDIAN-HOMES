"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell,
  AreaChart, Area, CartesianGrid, Legend,
} from "recharts";
import {
  Building2, Users, IndianRupee, TrendingUp, TrendingDown, AlertTriangle, RefreshCw,
  CalendarCheck, PhoneCall, CheckCircle2, Sparkles, Trash2, Filter, Activity, ArrowUpRight,
  Briefcase, ShieldCheck,
} from "lucide-react";
import { apiFetch, formatINR } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

const CHART_COLORS = ["#1D4ED8", "#059669", "#D97706", "#7C3AED", "#0284C7", "#E11D48", "#0D9488"];

const KPI_ICONS: Record<string, any> = {
  total_properties: Building2,
  active_listings: ShieldCheck,
  sold_properties: CheckCircle2,
  rented_properties: Building2,
  total_customers: Users,
  total_leads: TrendingUp,
  new_enquiries: PhoneCall,
  qualified_leads: Sparkles,
  converted_customers: CheckCircle2,
  pending_followups: CalendarCheck,
  scheduled_visits: CalendarCheck,
  total_agents: Briefcase,
  revenue_inr: IndianRupee,
  commission_revenue_inr: IndianRupee,
};

const KPI_ACCENTS = [
  "border-t-blue-600 text-blue-700 bg-blue-50",
  "border-t-emerald-600 text-emerald-700 bg-emerald-50",
  "border-t-amber-500 text-amber-700 bg-amber-50",
  "border-t-indigo-600 text-indigo-700 bg-indigo-50",
];

export default function ExecutiveDashboardPage() {
  const { user, loading: authLoading } = useAuth();
  const [data, setData] = useState<any | null>(null);
  const [agents, setAgents] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const [filters, setFilters] = useState({
    date_range: "all",
    listing_type: "",
    property_type: "",
    location: "",
    agent_id: "",
    lead_status: "",
    lead_source: "",
    include_demo: false,
  });

  const isAuthorized = ["super_admin", "admin", "sales_manager", "property_manager", "agent"].includes(user?.role || "");
  const isAdmin = ["super_admin", "admin"].includes(user?.role || "");

  const load = async (f = filters) => {
    setLoading(true);
    setErr("");
    try {
      const qs = new URLSearchParams();
      qs.set("date_range", f.date_range);
      qs.set("include_demo", String(f.include_demo));
      if (f.listing_type) qs.set("listing_type", f.listing_type);
      if (f.property_type) qs.set("property_type", f.property_type);
      if (f.location) qs.set("location", f.location);
      if (f.agent_id) qs.set("agent_id", f.agent_id);
      if (f.lead_status) qs.set("lead_status", f.lead_status);
      if (f.lead_source) qs.set("lead_source", f.lead_source);

      const [dashRes, agRes] = await Promise.all([
        apiFetch(`/executive/dashboard?${qs.toString()}`, { auth: true }),
        apiFetch(`/crm/agents?include_demo=${f.include_demo}`, { auth: true }).catch(() => []),
      ]);
      setData(dashRes);
      setAgents(Array.isArray(agRes) ? agRes : []);
    } catch (e: any) {
      setErr(e?.message || "Failed to load Executive Dashboard.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user && isAuthorized) load(filters);
    else if (!authLoading) setLoading(false);
  }, [user, authLoading, isAuthorized, filters]);

  const seedDemo = async () => {
    setMsg("");
    setErr("");
    try {
      const res = await apiFetch("/crm/demo-data/seed", { method: "POST", auth: true });
      setMsg(`Demo dataset ready (${res.totals_demo.customers} customers, ${res.totals_demo.leads} leads, ${res.totals_demo.followups} follow-ups, ${res.totals_demo.visits} visits). Enable Demo Mode to explore.`);
      setFilters((f) => ({ ...f, include_demo: true }));
    } catch (ex: any) {
      setErr(ex?.message || "Failed to seed demo data.");
    }
  };

  const clearDemo = async () => {
    setMsg("");
    setErr("");
    try {
      await apiFetch("/crm/demo-data/clear", { method: "DELETE", auth: true });
      setMsg("All is_demo CRM records safely cleared without touching live business data.");
      setFilters((f) => ({ ...f, include_demo: false }));
    } catch (ex: any) {
      setErr(ex?.message || "Failed to clear demo data.");
    }
  };

  if (authLoading) return <div className="p-16 text-center text-sm text-slate-500">Loading Executive Dashboard...</div>;

  if (!user || !isAuthorized) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-4">
        <h1 className="text-2xl font-extrabold text-slate-900">Executive Business Intelligence Dashboard</h1>
        <p className="text-sm text-slate-600">Sign in with an authorized Admin, Sales Manager, or Agent account to access live KPIs, analytics, and CRM insights.</p>
        <Link href="/login?next=/executive-dashboard" className="btn-gradient-primary">Sign In to Continue</Link>
      </div>
    );
  }

  const kpis = data?.kpis || [];
  const pa = data?.property_analytics || {};
  const ca = data?.crm_analytics || {};
  const ba = data?.business_analytics || {};
  const alerts = data?.alerts || [];
  const activities = data?.recent_activities || [];

  return (
    <div className="min-h-screen bg-slate-50 py-6 pb-16">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 space-y-6">
        {/* Header */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-blue-600 px-3 py-0.5 text-[10px] font-extrabold uppercase tracking-wider text-white">
                Executive BI • Bengaluru
              </span>
              {filters.include_demo && (
                <span className="rounded-full bg-amber-100 px-3 py-0.5 text-[10px] font-extrabold uppercase text-amber-800">
                  Demo Mode Active
                </span>
              )}
            </div>
            <h1 className="mt-1.5 text-2xl font-extrabold text-slate-900">Indian Homes Executive Dashboard</h1>
            <p className="text-xs text-slate-500">Real-time database KPIs, property analytics, CRM conversion funnels, and management alerts.</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Link href="/crm" className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-extrabold text-white shadow-sm hover:bg-blue-700 inline-flex items-center gap-1.5">
              Open CRM Suite <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
            <button type="button" onClick={() => load(filters)} className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50 inline-flex items-center gap-1.5">
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
            </button>
          </div>
        </div>

        {/* Filter & Demo Data Bar */}
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-extrabold text-slate-700">
              <Filter className="h-3.5 w-3.5 text-blue-600" /> Live Filters
            </span>
            <div className="flex flex-wrap items-center gap-2">
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs font-bold text-amber-900">
                <input
                  type="checkbox"
                  checked={filters.include_demo}
                  onChange={(e) => setFilters({ ...filters, include_demo: e.target.checked })}
                />
                Include Demo Data ({data?.demo_available?.leads ?? 0} demo leads)
              </label>
              {isAdmin && (
                <>
                  <button type="button" onClick={seedDemo} className="rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-emerald-700">
                    Seed Demo Data
                  </button>
                  <button type="button" onClick={clearDemo} className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-bold text-rose-700 hover:bg-rose-100 inline-flex items-center gap-1">
                    <Trash2 className="h-3.5 w-3.5" /> Clear Demo
                  </button>
                </>
              )}
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-7">
            <select value={filters.date_range} onChange={(e) => setFilters({ ...filters, date_range: e.target.value })} className="input-premium !py-1.5 text-xs">
              <option value="all">All Time</option>
              <option value="today">Today</option>
              <option value="this_week">This Week</option>
              <option value="this_month">This Month</option>
              <option value="prev_month">Previous Month</option>
              <option value="current_year">Current Year</option>
            </select>
            <select value={filters.listing_type} onChange={(e) => setFilters({ ...filters, listing_type: e.target.value })} className="input-premium !py-1.5 text-xs">
              <option value="">Buy / Rent / Comm</option>
              <option value="buy">Buy</option>
              <option value="rent">Rent</option>
              <option value="commercial">Commercial</option>
            </select>
            <select value={filters.property_type} onChange={(e) => setFilters({ ...filters, property_type: e.target.value })} className="input-premium !py-1.5 text-xs">
              <option value="">All Property Types</option>
              <option value="apartment">Apartment</option>
              <option value="villa">Villa</option>
              <option value="independent_house">Independent House</option>
              <option value="plot">Plot / Land</option>
              <option value="office">Office Space</option>
              <option value="shop">Shop</option>
            </select>
            <input
              placeholder="Bengaluru Locality..."
              value={filters.location}
              onChange={(e) => setFilters({ ...filters, location: e.target.value })}
              className="input-premium !py-1.5 text-xs"
            />
            <select value={filters.agent_id} onChange={(e) => setFilters({ ...filters, agent_id: e.target.value })} className="input-premium !py-1.5 text-xs">
              <option value="">All Agents</option>
              {agents.map((a) => <option key={a.id} value={a.id}>{a.full_name}</option>)}
            </select>
            <select value={filters.lead_status} onChange={(e) => setFilters({ ...filters, lead_status: e.target.value })} className="input-premium !py-1.5 text-xs">
              <option value="">All Lead Statuses</option>
              {["new", "contacted", "qualified", "property_shortlisted", "visit_scheduled", "negotiation", "converted", "lost", "on_hold"].map((st) => (
                <option key={st} value={st}>{st.replace(/_/g, " ")}</option>
              ))}
            </select>
            <select value={filters.lead_source} onChange={(e) => setFilters({ ...filters, lead_source: e.target.value })} className="input-premium !py-1.5 text-xs">
              <option value="">All Sources</option>
              {["website", "property_enquiry", "whatsapp", "phone", "referral", "social_media", "walk_in", "agent_referral"].map((src) => (
                <option key={src} value={src}>{src.replace(/_/g, " ")}</option>
              ))}
            </select>
          </div>
        </div>

        {err && <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs font-bold text-rose-700">{err}</div>}
        {msg && <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs font-bold text-emerald-700">{msg}</div>}

        {/* 14 Executive KPI Cards */}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-7">
          {kpis.map((kpi: any, idx: number) => {
            const Icon = KPI_ICONS[kpi.key] || Building2;
            const accent = KPI_ACCENTS[idx % KPI_ACCENTS.length];
            const delta = kpi.change_pct;
            return (
              <Link
                key={kpi.key}
                href={kpi.href || "/crm"}
                className={`group rounded-2xl border border-slate-200 border-t-4 ${accent.split(" ")[0]} bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:shadow-md`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className={`flex h-8 w-8 items-center justify-center rounded-xl ${accent.split(" ").slice(1).join(" ")}`}>
                    <Icon className="h-4 w-4" />
                  </span>
                  {delta !== null && delta !== undefined && (
                    <span className={`inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 text-[10px] font-extrabold ${delta >= 0 ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`}>
                      {delta >= 0 ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
                      {delta > 0 ? `+${delta}%` : `${delta}%`}
                    </span>
                  )}
                </div>
                <p className="mt-3 text-[11px] font-bold text-slate-500 line-clamp-1">{kpi.label}</p>
                <p className="mt-0.5 text-lg font-extrabold text-slate-900">
                  {kpi.is_currency ? formatINR(kpi.value) : Number(kpi.value || 0).toLocaleString("en-IN")}
                </p>
              </Link>
            );
          })}
        </div>

        {/* Management Alerts + Recent Activities */}
        <div className="grid gap-5 lg:grid-cols-12">
          <div className="lg:col-span-5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <h2 className="text-sm font-extrabold text-slate-900 flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-amber-500" /> Management Alerts
            </h2>
            <div className="space-y-2">
              {alerts.map((al: any, idx: number) => (
                <Link
                  key={idx}
                  href={al.href}
                  className={`flex items-center justify-between rounded-xl border px-3.5 py-2.5 text-xs font-bold transition hover:opacity-90 ${
                    al.severity === "high"
                      ? "border-rose-200 bg-rose-50 text-rose-800"
                      : al.severity === "medium"
                        ? "border-amber-200 bg-amber-50 text-amber-900"
                        : "border-blue-200 bg-blue-50 text-blue-800"
                  }`}
                >
                  <span>{al.title}</span>
                  <ArrowUpRight className="h-3.5 w-3.5 shrink-0" />
                </Link>
              ))}
              {alerts.length === 0 && (
                <p className="text-xs text-slate-500">All clear — no overdue alerts or pending escalations.</p>
              )}
            </div>
          </div>

          <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <h2 className="text-sm font-extrabold text-slate-900 flex items-center gap-2">
              <Activity className="h-4 w-4 text-blue-600" /> Live Recent Activities
            </h2>
            <div className="divide-y divide-slate-100 max-h-64 overflow-y-auto">
              {activities.map((ac: any, idx: number) => (
                <Link key={idx} href={ac.href} className="flex items-center justify-between gap-3 py-2.5 text-xs hover:bg-slate-50 rounded-lg px-2">
                  <div>
                    <p className="font-bold text-slate-900">{ac.title}</p>
                    <p className="text-[11px] text-slate-500">{ac.subtitle}</p>
                  </div>
                  <span className="text-[10px] font-semibold text-slate-400 whitespace-nowrap">
                    {ac.timestamp ? new Date(ac.timestamp).toLocaleDateString("en-IN") : ""}
                  </span>
                </Link>
              ))}
              {activities.length === 0 && (
                <p className="py-4 text-xs text-slate-500">No recent activities in the selected filter range.</p>
              )}
            </div>
          </div>
        </div>

        {/* Interactive Charts Row 1: Property & CRM Pipeline */}
        <div className="grid gap-5 lg:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-extrabold text-slate-900 mb-3">CRM Sales Pipeline by Stage</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={ca.leads_by_status || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="name" tick={{ fontSize: 10 }} interval={0} angle={-20} textAnchor="end" height={55} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="value" name="Leads" fill="#1D4ED8" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-extrabold text-slate-900 mb-3">Leads &amp; Enquiries Over Time</h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={ca.leads_over_time || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Area type="monotone" dataKey="leads" name="Leads" stroke="#1D4ED8" fill="#DBEAFE" strokeWidth={2} />
                  <Area type="monotone" dataKey="enquiries" name="Enquiries" stroke="#059669" fill="#D1FAE5" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        {/* Interactive Charts Row 2: Buy/Rent/Commercial, Lead Sources, Agent Performance */}
        <div className="grid gap-5 lg:grid-cols-3">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-extrabold text-slate-900 mb-3">Buy vs Rent vs Commercial</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={pa.by_purpose || []} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={75} label>
                    {(pa.by_purpose || []).map((_: any, i: number) => (
                      <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-extrabold text-slate-900 mb-3">Leads by Source</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={ca.leads_by_source || []} dataKey="value" nameKey="name" cx="50%" cy="50%" innerRadius={40} outerRadius={72} label>
                    {(ca.leads_by_source || []).map((_: any, i: number) => (
                      <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-extrabold text-slate-900 mb-3">Top Bengaluru Locations</h2>
            <div className="h-56">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={ba.top_locations || []} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 10 }} />
                  <YAxis dataKey="name" type="category" width={95} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Properties" fill="#D97706" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        {/* Agent Performance Leaderboard */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm overflow-x-auto">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h2 className="text-sm font-extrabold text-slate-900">Agent Performance &amp; Conversion Rates</h2>
            <span className="text-xs font-bold text-slate-500">
              Overall Lead Conversion: <strong className="text-emerald-700">{data?.summary_rates?.lead_conversion_rate_pct ?? 0}%</strong> • Follow-up Completion: <strong className="text-blue-700">{data?.summary_rates?.followup_completion_rate_pct ?? 0}%</strong>
            </span>
          </div>
          <table className="w-full min-w-[640px] text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600 uppercase">
              <tr>
                <th className="p-3">Agent</th>
                <th className="p-3">Assigned Leads</th>
                <th className="p-3">Converted</th>
                <th className="p-3">Conversion %</th>
                <th className="p-3">Pending Follow-ups</th>
                <th className="p-3">Completed Visits</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(ba.agent_performance || []).map((ag: any) => (
                <tr key={ag.agent_id} className="hover:bg-slate-50">
                  <td className="p-3 font-bold text-slate-900">{ag.name}</td>
                  <td className="p-3">{ag.total_leads}</td>
                  <td className="p-3 font-bold text-emerald-700">{ag.converted}</td>
                  <td className="p-3 font-extrabold text-blue-700">{ag.conversion_pct}%</td>
                  <td className="p-3">{ag.pending_followups}</td>
                  <td className="p-3">{ag.completed_visits}</td>
                </tr>
              ))}
              {(ba.agent_performance || []).length === 0 && (
                <tr><td colSpan={6} className="p-6 text-center text-slate-500">No agent performance metrics available yet.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
