"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Building2, Users, FileText, Wallet, Wrench, ClipboardCheck, FolderLock,
  Plus, Download, CheckCircle2, RefreshCw, Upload, ExternalLink, Activity,
  AlertTriangle, Globe, ShieldCheck, XCircle, Sliders, HelpCircle, Sparkles, Send,
} from "lucide-react";
import { apiFetch, API_V1 } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

const FX_CURRENCIES = ["INR", "GBP", "USD", "AED", "SGD"] as const;

export default function OwnerPropertyServicesPage() {
  const { user, loading: authLoading } = useAuth();
  const [data, setData] = useState<any | null>(null);
  const [timeline, setTimeline] = useState<any[]>([]);
  const [statement, setStatement] = useState<any | null>(null);
  const [guidance, setGuidance] = useState<any | null>(null);
  const [plans, setPlans] = useState<any[]>([]);
  const [subscriptions, setSubscriptions] = useState<any[]>([]);
  const [tickets, setTickets] = useState<any[]>([]);
  const [ticketForm, setTicketForm] = useState({ category: "general_support", subject: "", description: "" });
  const [fxCurrency, setFxCurrency] = useState<(typeof FX_CURRENCIES)[number]>("GBP");
  const [tab, setTab] = useState("overview");
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [editingControlsId, setEditingControlsId] = useState<number | null>(null);
  const [controlsForm, setControlsForm] = useState({
    auto_approve_budget_inr: "2500",
    approval_threshold_inr: "5000",
    emergency_maintenance_allowed: true,
    overseas_address: "",
    overseas_phone: "",
  });

  // New Property Case form
  const [propForm, setPropForm] = useState({
    property_title: "",
    property_type: "apartment",
    locality: "",
    address: "",
    country_of_residence: "United Kingdom",
    monthly_expected_rent_inr: "35000",
  });

  // New Maintenance form
  const [maintForm, setMaintForm] = useState({
    case_id: "",
    category: "Plumbing",
    title: "",
    description: "",
  });

  const load = async (currency: string = fxCurrency) => {
    setLoading(true);
    setErr("");
    try {
      const fxQuery = currency === "INR" ? "" : `?display_currency=${currency}`;
      const [overviewRes, timelineRes, stmtRes, guidRes, plansRes, subsRes, tktRes] = await Promise.all([
        apiFetch("/property-management/owner/overview", { auth: true }),
        apiFetch("/property-management/timeline?limit=100", { auth: true }).catch(() => []),
        apiFetch(`/property-management/owner/financial-statement${fxQuery}`, { auth: true }).catch(() => null),
        apiFetch("/property-management/owner/guidance", { auth: true }).catch(() => null),
        apiFetch("/property-management/plans").catch(() => ({ plans: [] })),
        apiFetch("/property-management/owner/subscriptions", { auth: true }).catch(() => []),
        apiFetch("/property-management/support-tickets", { auth: true }).catch(() => []),
      ]);
      setData(overviewRes);
      setTimeline(Array.isArray(timelineRes) ? timelineRes : []);
      setStatement(stmtRes);
      setGuidance(guidRes);
      setPlans(plansRes?.plans || []);
      setSubscriptions(Array.isArray(subsRes) ? subsRes : []);
      setTickets(Array.isArray(tktRes) ? tktRes : []);
      if (overviewRes?.properties?.length && !maintForm.case_id) {
        setMaintForm((f) => ({ ...f, case_id: String(overviewRes.properties[0].id) }));
      }
    } catch (e: any) {
      setErr(e?.message || "Failed to load Property Management dashboard.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user) load(fxCurrency);
    else if (!authLoading) setLoading(false);
  }, [user, authLoading, fxCurrency]);

  const registerProperty = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      await apiFetch("/property-management/owner/properties", {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          ...propForm,
          monthly_expected_rent_inr: Number(propForm.monthly_expected_rent_inr) || 0,
        }),
      });
      setMsg("Property registered for NRI Property Management.");
      setPropForm({
        property_title: "",
        property_type: "apartment",
        locality: "",
        address: "",
        country_of_residence: "United Kingdom",
        monthly_expected_rent_inr: "35000",
      });
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to register property.");
    }
  };

  const openControls = (p: any) => {
    setEditingControlsId(p.id);
    setControlsForm({
      auto_approve_budget_inr: String(p.auto_approve_budget_inr ?? 2500),
      approval_threshold_inr: String(p.approval_threshold_inr ?? 5000),
      emergency_maintenance_allowed: Boolean(p.emergency_maintenance_allowed ?? true),
      overseas_address: p.overseas_address || "",
      overseas_phone: p.overseas_phone || "",
    });
  };

  const saveControls = async (caseId: number) => {
    setMsg("");
    setErr("");
    try {
      await apiFetch(`/property-management/owner/properties/${caseId}/controls`, {
        method: "PUT",
        auth: true,
        body: JSON.stringify({
          auto_approve_budget_inr: Number(controlsForm.auto_approve_budget_inr) || 0,
          approval_threshold_inr: Number(controlsForm.approval_threshold_inr) || 0,
          emergency_maintenance_allowed: controlsForm.emergency_maintenance_allowed,
          overseas_address: controlsForm.overseas_address || undefined,
          overseas_phone: controlsForm.overseas_phone || undefined,
        }),
      });
      setEditingControlsId(null);
      setMsg("Owner expense authority & overseas contact controls updated.");
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to update property controls.");
    }
  };

  const createMaintenance = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      await apiFetch("/property-management/owner/maintenance", {
        method: "POST",
        auth: true,
        body: JSON.stringify({ ...maintForm, case_id: Number(maintForm.case_id) }),
      });
      setMsg("Maintenance request submitted to our Bengaluru operations team.");
      setMaintForm((f) => ({ ...f, title: "", description: "" }));
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to submit maintenance request.");
    }
  };

  const approveExpense = async (id: number) => {
    setMsg("");
    setErr("");
    try {
      await apiFetch(`/property-management/owner/maintenance/${id}/approve-expense`, { method: "POST", auth: true });
      setMsg("Maintenance quotation approved. Bengaluru team can now assign the service provider.");
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to approve expense.");
    }
  };

  const reviewMaintenanceCompletion = async (id: number, decision: "approve_close" | "request_rework") => {
    setMsg("");
    setErr("");
    const notes = decision === "request_rework" ? prompt("Describe rework required:") || "Please re-check work" : "Work verified and accepted remotely.";
    try {
      await apiFetch(`/property-management/owner/maintenance/${id}/review-completion`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({ decision, notes }),
      });
      setMsg(decision === "approve_close" ? "Maintenance completion approved and ticket closed." : "Rework requested from Bengaluru operations.");
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to submit maintenance completion review.");
    }
  };

  const decideTenant = async (id: number, decision: "approve" | "reject") => {
    setMsg("");
    setErr("");
    const notes = decision === "reject" ? prompt("Reason for rejecting tenant:") || "Owner declined" : "Approved remotely by owner";
    try {
      await apiFetch(`/property-management/owner/tenants/${id}/decision`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({ decision, notes }),
      });
      setMsg(`Tenant application ${decision === "approve" ? "approved" : "rejected"}.`);
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to record tenant decision.");
    }
  };

  const handleAgreementDecision = async (id: number, decision: "approve" | "request_changes") => {
    const notes = decision === "request_changes" ? prompt("Describe requested agreement changes:") || "Please revise terms" : undefined;
    await apiFetch(`/rental-agreements/${id}/owner-approval`, {
      method: "POST",
      auth: true,
      body: JSON.stringify({ decision, notes }),
    });
    setMsg(decision === "approve" ? "Agreement approved! You may now proceed to remote signing." : "Change request sent to admin.");
    await load();
  };

  const subscribePlan = async (planId: number, planName: string) => {
    const firstCaseId = data?.properties?.[0]?.id;
    if (!firstCaseId) {
      setErr("Please enroll a Bengaluru property under My Properties before activating a management plan.");
      setTab("properties");
      return;
    }
    if (!confirm(`Confirm activating ${planName}? You agree to the disclosed monthly fee & GST with 0% property brokerage.`)) return;
    setMsg("");
    setErr("");
    try {
      const res = await apiFetch("/property-management/owner/plans/subscribe", {
        method: "POST",
        auth: true,
        body: JSON.stringify({ case_id: firstCaseId, plan_id: planId, terms_accepted: true }),
      });
      setMsg(`Management Plan requested (${res.subscription_code}). Disclosed fees locked at ₹${Math.round(res.agreed_monthly_fee_inr).toLocaleString("en-IN")}/mo + ${res.agreed_gst_pct}% GST.`);
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to activate management plan.");
    }
  };

  const createSupportTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      const res = await apiFetch("/property-management/support-tickets", {
        method: "POST",
        auth: true,
        body: JSON.stringify({ ...ticketForm, case_id: data?.properties?.[0]?.id || undefined }),
      });
      setMsg(`Support ticket ${res.ticket_code} submitted to your Bengaluru Property Manager.`);
      setTicketForm({ category: "general_support", subject: "", description: "" });
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to submit support ticket.");
    }
  };

  const uploadDoc = async (caseId: number, e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    await apiFetch(`/property-management/documents/upload?case_id=${caseId}&category=ownership_document&title=${encodeURIComponent(file.name)}`, {
      method: "POST",
      auth: true,
      body: fd,
    });
    setMsg("Private document uploaded securely.");
    await load();
  };

  if (authLoading) return <div className="p-16 text-center text-sm text-slate-500">Loading your NRI Property Control Center...</div>;

  if (!user) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-4">
        <h1 className="text-2xl font-extrabold">NRI &amp; Property Owner Control Center</h1>
        <p className="text-sm text-[var(--color-text-muted)]">Sign in to manage your Bengaluru properties, approve tenants and rental agreements, sign remotely, track your live activity timeline, and review INR/overseas financial statements.</p>
        <Link href="/login?next=/my-property-services" className="btn-gradient-primary">Sign In to Continue</Link>
      </div>
    );
  }

  const s = data?.summary || {};
  const tabs = [
    { id: "overview", label: "Overview", icon: Building2 },
    { id: "timeline", label: "Activity Timeline", icon: Activity },
    { id: "properties", label: "My Properties", icon: Building2 },
    { id: "plans", label: "Management Plans", icon: Sparkles },
    { id: "agreements", label: "Rental Agreements", icon: FileText },
    { id: "tenants", label: "Tenants", icon: Users },
    { id: "rent", label: "Financials & Rent", icon: Wallet },
    { id: "maintenance", label: "Maintenance", icon: Wrench },
    { id: "inspections", label: "Inspections", icon: ClipboardCheck },
    { id: "documents", label: "Private Vault", icon: FolderLock },
    { id: "help", label: "Help Centre & Support", icon: HelpCircle },
  ];

  const pendingApprovals = Number(s.pending_owner_approvals || 0);

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-8 pb-16">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="rounded-full bg-indigo-600 px-3 py-0.5 text-[10px] font-extrabold uppercase text-white">
              NRI Owner Control Center • Bengaluru
            </span>
            <h1 className="mt-1.5 text-2xl font-extrabold">Your Property in India. Our Responsibility. Your Control From Anywhere.</h1>
          </div>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={() => setTab("help")} className="rounded-xl bg-amber-500 px-3.5 py-2 text-xs font-extrabold text-white hover:bg-amber-600 inline-flex items-center gap-1.5">
              <HelpCircle className="h-3.5 w-3.5" /> Help Centre
            </button>
            <button type="button" onClick={() => load()} className="btn-outline-light !py-2 text-xs">
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
            </button>
            <Link href="/how-it-works" className="btn-outline-light !py-2 text-xs">0% Brokerage Pricing</Link>
          </div>
        </div>

        {/* Dynamic "Next Step" Actionable Guidance Card */}
        {guidance?.next_step && (
          <div className="rounded-2xl border border-blue-200 bg-gradient-to-r from-blue-50 to-indigo-50 p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-0.5 text-xs">
              <div className="flex items-center gap-2">
                <span className="rounded-full bg-blue-600 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-white">
                  Next Step • {guidance.completed_steps}/{guidance.total_steps} Completed ({guidance.completion_pct}%)
                </span>
                {guidance.next_step.owner_action_required && (
                  <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-extrabold text-amber-900">Action Needed</span>
                )}
              </div>
              <p className="font-extrabold text-slate-900 text-sm">{guidance.next_step.title}</p>
              <p className="text-slate-600">{guidance.next_step.message}</p>
            </div>
            <button type="button" onClick={() => setTab(guidance.next_step.tab || "help")} className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-extrabold text-white hover:bg-blue-700">
              {guidance.next_step.action_label} →
            </button>
          </div>
        )}

        {/* Prominent Pending Owner Approvals Banner */}
        {pendingApprovals > 0 && (
          <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5 text-amber-900">
              <AlertTriangle className="h-5 w-5 shrink-0 text-amber-600" />
              <div className="text-xs">
                <p className="font-extrabold">{pendingApprovals} Pending Owner Approval{pendingApprovals > 1 ? "s" : ""} Require Your Decision</p>
                <p className="text-amber-800">Review pending rental agreements, tenant profiles, or maintenance quotations below — Indian Homes never executes major legal or financial actions without your approval.</p>
              </div>
            </div>
            <div className="flex gap-2">
              <button type="button" onClick={() => setTab("agreements")} className="rounded-xl bg-amber-600 px-3 py-1.5 text-xs font-bold text-white">Review Agreements</button>
              <button type="button" onClick={() => setTab("maintenance")} className="rounded-xl border border-amber-600 px-3 py-1.5 text-xs font-bold text-amber-900">Review Maintenance</button>
            </div>
          </div>
        )}

        {err && <div className="rounded-xl bg-rose-50 p-3 text-xs font-bold text-rose-700">{err}</div>}
        {msg && <div className="rounded-xl bg-emerald-50 p-3 text-xs font-bold text-emerald-700">{msg}</div>}

        {/* Tab Bar */}
        <div className="flex flex-wrap gap-1.5 border-b pb-3" style={{ borderColor: "var(--color-border)" }}>
          {tabs.map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                tab === t.id ? "btn-gradient-primary" : "bg-[var(--color-card)] border text-[var(--color-text-muted)]"
              }`}
            >
              <t.icon className="h-3.5 w-3.5" /> {t.label}
            </button>
          ))}
        </div>

        {/* OVERVIEW — 13 Enterprise NRI KPI Cards */}
        {tab === "overview" && (
          <div className="space-y-6">
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
              {[
                { label: "Total Properties", val: s.total_properties ?? 0 },
                { label: "Available Properties", val: s.available_properties ?? 0 },
                { label: "Rented Properties", val: s.rented_properties ?? 0 },
                { label: "Vacant Properties", val: s.vacant_properties ?? 0 },
                { label: "Active Tenants", val: s.total_tenants ?? 0 },
                { label: "Active Agreements", val: s.active_agreements ?? 0 },
                { label: "Agreements Awaiting Sign", val: s.agreements_awaiting_action ?? 0 },
                { label: "Monthly Expected Rent", val: `₹${Math.round(s.monthly_expected_rent_inr || 0).toLocaleString("en-IN")}` },
                { label: "Rent Received (INR)", val: `₹${Math.round(s.received_rent_inr || 0).toLocaleString("en-IN")}` },
                { label: "Pending Rent (INR)", val: `₹${Math.round(s.pending_rent_inr || 0).toLocaleString("en-IN")}` },
                { label: "Pending Maintenance", val: s.pending_maintenance ?? 0 },
                { label: "Pending Owner Approvals", val: s.pending_owner_approvals ?? 0 },
                { label: "Agreements Expiring (60d)", val: s.upcoming_agreement_expirations ?? 0 },
                { label: "Upcoming Inspections", val: s.upcoming_inspections ?? 0 },
              ].map((k) => (
                <div key={k.label} className="card-premium p-4">
                  <p className="text-[11px] font-bold text-[var(--color-text-muted)]">{k.label}</p>
                  <p className="mt-1 text-xl font-extrabold">{k.val}</p>
                </div>
              ))}
            </div>

            {/* Recent Activity Preview */}
            <div className="card-premium p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-extrabold flex items-center gap-1.5"><Activity className="h-4 w-4 text-indigo-600" /> Latest Property Activity</h2>
                <button type="button" onClick={() => setTab("timeline")} className="text-xs font-bold text-indigo-600 hover:underline">View Full Timeline →</button>
              </div>
              {timeline.slice(0, 5).map((ev: any) => (
                <div key={ev.id} className="border-l-2 border-indigo-500 pl-3 py-1 text-xs">
                  <p className="font-bold">{ev.title}</p>
                  <p className="text-[11px] text-[var(--color-text-muted)]">
                    By {ev.actor_name} ({ev.actor_role}) • {ev.created_at ? new Date(ev.created_at).toLocaleString("en-IN") : ""}
                  </p>
                </div>
              ))}
              {timeline.length === 0 && <p className="text-xs text-[var(--color-text-muted)]">No property activity recorded yet.</p>}
            </div>
          </div>
        )}

        {/* MY PROPERTY ACTIVITY TIMELINE (Immutable Chronological History) */}
        {tab === "timeline" && (
          <div className="card-premium p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-extrabold flex items-center gap-2"><Activity className="h-4 w-4 text-indigo-600" /> MY PROPERTY ACTIVITY TIMELINE</h2>
                <p className="text-xs text-[var(--color-text-muted)]">Immutable, tamper-evident chronological audit log of every action taken on your Bengaluru properties.</p>
              </div>
              <span className="rounded-full bg-emerald-100 px-3 py-1 text-[10px] font-extrabold uppercase text-emerald-800">
                Tamper-Evident Audit Log
              </span>
            </div>
            <div className="space-y-3">
              {timeline.map((ev: any) => (
                <div key={ev.id} className="flex gap-3 rounded-xl border p-3.5 text-xs" style={{ borderColor: "var(--color-border)" }}>
                  <div className="mt-0.5 h-2.5 w-2.5 shrink-0 rounded-full bg-indigo-600" />
                  <div className="space-y-0.5">
                    <p className="font-extrabold">{ev.title}</p>
                    {ev.details && <p className="text-[var(--color-text-muted)]">{ev.details}</p>}
                    <p className="text-[11px] text-[var(--color-text-muted)]">
                      Responsible: <strong>{ev.actor_name}</strong> ({ev.actor_role}) • {ev.event_type} •{" "}
                      {ev.created_at ? new Date(ev.created_at).toLocaleString("en-IN") : ""}
                    </p>
                  </div>
                </div>
              ))}
              {timeline.length === 0 && (
                <p className="text-xs text-[var(--color-text-muted)]">No activity events yet. Register a property to start tracking your live timeline.</p>
              )}
            </div>
          </div>
        )}

        {/* MY PROPERTIES + EXPENSE & OVERSEAS CONTROLS */}
        {tab === "properties" && (
          <div className="space-y-5">
            <form onSubmit={registerProperty} className="card-premium p-5 space-y-3">
              <h2 className="text-sm font-extrabold flex items-center gap-1.5"><Plus className="h-4 w-4" /> Register Bengaluru Property for Management</h2>
              <div className="grid gap-3 sm:grid-cols-3">
                <input required placeholder="Property Title *" value={propForm.property_title} onChange={(e) => setPropForm({ ...propForm, property_title: e.target.value })} className="input-premium text-xs sm:col-span-2" />
                <input required placeholder="Bengaluru Locality *" value={propForm.locality} onChange={(e) => setPropForm({ ...propForm, locality: e.target.value })} className="input-premium text-xs" />
                <input required placeholder="Full Address *" value={propForm.address} onChange={(e) => setPropForm({ ...propForm, address: e.target.value })} className="input-premium text-xs sm:col-span-2" />
                <input placeholder="Your Country of Residence" value={propForm.country_of_residence} onChange={(e) => setPropForm({ ...propForm, country_of_residence: e.target.value })} className="input-premium text-xs" />
              </div>
              <button type="submit" className="btn-gradient-primary !py-2 text-xs">Enroll Property</button>
            </form>

            <div className="grid gap-4 sm:grid-cols-2">
              {(data?.properties || []).map((p: any) => (
                <div key={p.id} className="card-premium p-5 space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] font-bold text-indigo-600">{p.case_code}</span>
                    <div className="flex items-center gap-1.5">
                      {p.ownership_verified ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[10px] font-extrabold text-emerald-800">
                          <ShieldCheck className="h-3 w-3" /> Verified
                        </span>
                      ) : (
                        <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[10px] font-extrabold text-amber-800">Verification Pending</span>
                      )}
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[10px] font-extrabold uppercase">{p.status}</span>
                    </div>
                  </div>
                  <h3 className="text-sm font-extrabold">{p.property_title}</h3>
                  <p className="text-xs text-[var(--color-text-muted)]">{p.address} ({p.locality})</p>
                  <p className="text-xs">Manager: <strong>{p.assigned_manager_name}</strong></p>
                  <p className="text-[11px] text-[var(--color-text-muted)]">
                    Auto-approve budget: <strong>₹{Math.round(p.auto_approve_budget_inr || 0).toLocaleString("en-IN")}</strong> • Approval threshold: <strong>₹{Math.round(p.approval_threshold_inr || 0).toLocaleString("en-IN")}</strong>
                  </p>

                  <div className="flex flex-wrap gap-2 pt-1">
                    <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-bold">
                      <Upload className="h-3.5 w-3.5" /> Upload Ownership Doc
                      <input type="file" accept=".pdf,image/*" className="hidden" onChange={(e) => uploadDoc(p.id, e)} />
                    </label>
                    <button type="button" onClick={() => openControls(p)} className="btn-outline-light !py-1.5 text-xs">
                      <Sliders className="h-3.5 w-3.5" /> Budget &amp; Overseas Controls
                    </button>
                  </div>

                  {editingControlsId === p.id && (
                    <div className="mt-3 rounded-xl border bg-[var(--color-surface)] p-3.5 space-y-2.5 text-xs">
                      <p className="font-extrabold">Owner Expense Authority &amp; Overseas Contact</p>
                      <div className="grid gap-2 sm:grid-cols-2">
                        <label className="space-y-1">
                          <span className="text-[11px] font-bold">Routine Auto-Approve Budget (₹)</span>
                          <input type="number" value={controlsForm.auto_approve_budget_inr} onChange={(e) => setControlsForm({ ...controlsForm, auto_approve_budget_inr: e.target.value })} className="input-premium !py-1.5 text-xs" />
                        </label>
                        <label className="space-y-1">
                          <span className="text-[11px] font-bold">Owner Approval Threshold (₹)</span>
                          <input type="number" value={controlsForm.approval_threshold_inr} onChange={(e) => setControlsForm({ ...controlsForm, approval_threshold_inr: e.target.value })} className="input-premium !py-1.5 text-xs" />
                        </label>
                        <input placeholder="Overseas Address (e.g., Canary Wharf, London)" value={controlsForm.overseas_address} onChange={(e) => setControlsForm({ ...controlsForm, overseas_address: e.target.value })} className="input-premium !py-1.5 text-xs sm:col-span-2" />
                        <input placeholder="International Phone (e.g., +44 7700 900123)" value={controlsForm.overseas_phone} onChange={(e) => setControlsForm({ ...controlsForm, overseas_phone: e.target.value })} className="input-premium !py-1.5 text-xs sm:col-span-2" />
                      </div>
                      <label className="flex items-center gap-2 font-semibold">
                        <input type="checkbox" checked={controlsForm.emergency_maintenance_allowed} onChange={(e) => setControlsForm({ ...controlsForm, emergency_maintenance_allowed: e.target.checked })} />
                        Allow emergency maintenance within safety threshold
                      </label>
                      <div className="flex gap-2">
                        <button type="button" onClick={() => saveControls(p.id)} className="btn-gradient-primary !py-1.5 text-xs">Save Controls</button>
                        <button type="button" onClick={() => setEditingControlsId(null)} className="btn-outline-light !py-1.5 text-xs">Cancel</button>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* RENTAL AGREEMENTS */}
        {tab === "agreements" && (
          <div className="space-y-4">
            {(data?.rental_agreements || []).map((a: any) => {
              const ownerSigner = (a.signers || []).find((s: any) => s.role === "owner");
              return (
                <div key={a.id} className="card-premium p-5 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-mono text-xs font-extrabold text-indigo-700">{a.agreement_number} (v{a.version})</span>
                      <h3 className="text-sm font-extrabold">{a.property_address}</h3>
                      <p className="text-xs text-[var(--color-text-muted)]">Tenant: {a.tenant_name} • Rent: ₹{Math.round(a.monthly_rent_inr).toLocaleString("en-IN")}/mo • {a.start_date} to {a.end_date}</p>
                    </div>
                    <span className="rounded-full bg-indigo-100 px-3 py-1 text-[10px] font-extrabold uppercase text-indigo-800">
                      {a.status.replace(/_/g, " ")}
                    </span>
                  </div>
                  <p className="text-[11px] text-[var(--color-text-muted)]">
                    Karnataka e-Stamp: <strong>{a.estamp_status}</strong> • Registration: <strong>{a.registration_status}</strong>
                  </p>
                  <div className="flex flex-wrap gap-2 pt-1">
                    <a href={`${API_V1}/rental-agreements/${a.id}/pdf`} target="_blank" rel="noopener noreferrer" className="btn-outline-light !py-1.5 text-xs">
                      <Download className="h-3.5 w-3.5" /> Download PDF
                    </a>
                    {a.status === "awaiting_owner_approval" && (
                      <>
                        <button type="button" onClick={() => handleAgreementDecision(a.id, "approve")} className="btn-gradient-emerald !py-1.5 text-xs">
                          <CheckCircle2 className="h-3.5 w-3.5" /> Approve Agreement (v{a.version})
                        </button>
                        <button type="button" onClick={() => handleAgreementDecision(a.id, "request_changes")} className="btn-outline-light !py-1.5 text-xs text-rose-600">
                          Request Changes
                        </button>
                      </>
                    )}
                    {a.owner_approved_at && ownerSigner?.signing_path && ownerSigner.status !== "signed" && (
                      <Link href={ownerSigner.signing_path} className="btn-gradient-primary !py-1.5 text-xs">
                        Sign Remotely Now <ExternalLink className="h-3.5 w-3.5" />
                      </Link>
                    )}
                  </div>
                </div>
              );
            })}
            {(data?.rental_agreements || []).length === 0 && (
              <div className="card-premium p-8 text-center text-xs text-[var(--color-text-muted)]">No rental agreements created yet.</div>
            )}
          </div>
        )}

        {/* TENANTS WITH OWNER APPROVAL CONTROLS */}
        {tab === "tenants" && (
          <div className="card-premium p-5 space-y-3">
            <h2 className="text-sm font-extrabold">Managed Tenants &amp; Owner Approval</h2>
            {(data?.tenants || []).map((t: any) => (
              <div key={t.id} className="border-t pt-3 flex flex-wrap items-center justify-between gap-3 text-xs">
                <div>
                  <p className="font-bold">{t.full_name}</p>
                  <p className="text-[var(--color-text-muted)]">
                    KYC: <strong>{t.verification_status}</strong> • Owner Decision: <strong className="uppercase">{t.owner_approval_status || "pending"}</strong> • Lease: {t.lease_start_date} – {t.lease_end_date}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <p className="font-extrabold">₹{Math.round(t.monthly_rent_inr).toLocaleString("en-IN")}/mo</p>
                  {(!t.owner_approval_status || t.owner_approval_status === "pending") && (
                    <>
                      <button type="button" onClick={() => decideTenant(t.id, "approve")} className="rounded-lg bg-emerald-600 px-2.5 py-1 text-[11px] font-bold text-white inline-flex items-center gap-1">
                        <CheckCircle2 className="h-3 w-3" /> Approve
                      </button>
                      <button type="button" onClick={() => decideTenant(t.id, "reject")} className="rounded-lg bg-rose-600 px-2.5 py-1 text-[11px] font-bold text-white inline-flex items-center gap-1">
                        <XCircle className="h-3 w-3" /> Reject
                      </button>
                    </>
                  )}
                </div>
              </div>
            ))}
            {(data?.tenants || []).length === 0 && <p className="text-xs text-[var(--color-text-muted)]">No active tenants yet.</p>}
          </div>
        )}

        {/* FINANCIAL TRANSPARENCY — OFFICIAL INR + OVERSEAS INDICATIVE FX + PDF */}
        {tab === "rent" && (
          <div className="space-y-4">
            <div className="card-premium p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-sm font-extrabold flex items-center gap-1.5"><Globe className="h-4 w-4 text-indigo-600" /> Financial Transparency Statement</h2>
                  <p className="text-[11px] text-[var(--color-text-muted)]">Official accounting currency is INR (₹). Overseas currency estimates are indicative only.</p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <div className="flex rounded-xl border p-0.5 text-[11px] font-bold" style={{ borderColor: "var(--color-border)" }}>
                    {FX_CURRENCIES.map((c) => (
                      <button
                        key={c}
                        type="button"
                        onClick={() => setFxCurrency(c)}
                        className={`rounded-lg px-2.5 py-1 ${fxCurrency === c ? "bg-indigo-600 text-white" : "text-[var(--color-text-muted)]"}`}
                      >
                        {c}
                      </button>
                    ))}
                  </div>
                  <a
                    href={`${API_V1}/property-management/owner/financial-statement/pdf${fxCurrency === "INR" ? "" : `?display_currency=${fxCurrency}`}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="btn-gradient-primary !py-1.5 text-xs"
                  >
                    <Download className="h-3.5 w-3.5" /> Statement PDF
                  </a>
                </div>
              </div>

              {statement?.summary_inr && (
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
                  {[
                    { label: "Expected Rent", inr: statement.summary_inr.expected_monthly_rent_inr, fx: null },
                    { label: "Rent Received", inr: statement.summary_inr.rent_received_inr, fx: statement.indicative_fx_estimates?.[fxCurrency]?.rent_received },
                    { label: "Pending / Overdue", inr: statement.summary_inr.pending_overdue_rent_inr, fx: null },
                    { label: "Security Deposits", inr: statement.summary_inr.security_deposit_held_inr, fx: null },
                    { label: "Maintenance Costs", inr: statement.summary_inr.maintenance_expenses_inr, fx: null },
                    { label: "Net Rental Income", inr: statement.summary_inr.net_rental_income_inr, fx: statement.indicative_fx_estimates?.[fxCurrency]?.net_rental_income },
                  ].map((item) => (
                    <div key={item.label} className="rounded-xl border p-3 bg-[var(--color-surface)]" style={{ borderColor: "var(--color-border)" }}>
                      <p className="text-[10px] font-bold uppercase text-[var(--color-text-muted)]">{item.label}</p>
                      <p className="mt-1 text-sm font-extrabold">₹{Math.round(item.inr || 0).toLocaleString("en-IN")}</p>
                      {fxCurrency !== "INR" && item.fx !== null && item.fx !== undefined && (
                        <p className="text-[11px] font-semibold text-indigo-600">≈ {fxCurrency} {Number(item.fx).toLocaleString("en-IN", { maximumFractionDigits: 2 })}</p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="card-premium p-5 space-y-2">
              <h3 className="text-sm font-extrabold">Rent Payment Ledger</h3>
              {(data?.rent_payments || []).map((r: any) => (
                <div key={r.id} className="border-t pt-3 flex justify-between text-xs">
                  <div><p className="font-bold">{r.billing_month} ({r.receipt_code})</p><p className="text-[var(--color-text-muted)]">Due: {r.due_date}</p></div>
                  <div className="text-right"><p className="font-extrabold">₹{Math.round(r.amount_inr).toLocaleString("en-IN")}</p><span className="uppercase text-[10px] font-bold">{r.status}</span></div>
                </div>
              ))}
              {(data?.rent_payments || []).length === 0 && <p className="text-xs text-[var(--color-text-muted)]">No rent records yet.</p>}
            </div>
          </div>
        )}

        {/* MAINTENANCE WITH QUOTATION APPROVAL & COMPLETION REVIEW */}
        {tab === "maintenance" && (
          <div className="space-y-4">
            {(data?.properties || []).length > 0 && (
              <form onSubmit={createMaintenance} className="card-premium p-5 space-y-3">
                <h2 className="text-sm font-extrabold">Request Property Maintenance / Service</h2>
                <div className="grid gap-3 sm:grid-cols-3">
                  <select value={maintForm.case_id} onChange={(e) => setMaintForm({ ...maintForm, case_id: e.target.value })} className="input-premium text-xs">
                    {(data?.properties || []).map((p: any) => <option key={p.id} value={p.id}>{p.property_title}</option>)}
                  </select>
                  <select value={maintForm.category} onChange={(e) => setMaintForm({ ...maintForm, category: e.target.value })} className="input-premium text-xs">
                    {["House Cleaning", "Deep Cleaning", "Painting", "Plumbing", "Electrical Repairs", "Water Maintenance", "Property Inspection", "Pest Control", "Appliance Repairs", "General Maintenance"].map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                  <input required placeholder="Short Title *" value={maintForm.title} onChange={(e) => setMaintForm({ ...maintForm, title: e.target.value })} className="input-premium text-xs" />
                  <textarea required rows={2} placeholder="Describe the issue..." value={maintForm.description} onChange={(e) => setMaintForm({ ...maintForm, description: e.target.value })} className="input-premium text-xs sm:col-span-3" />
                </div>
                <button type="submit" className="btn-gradient-primary !py-2 text-xs">Submit Service Request</button>
              </form>
            )}
            {(data?.maintenance_requests || []).map((m: any) => (
              <div key={m.id} className="card-premium p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
                <div className="space-y-0.5">
                  <p className="font-extrabold">{m.request_code} — {m.title} ({m.category})</p>
                  <p className="text-[var(--color-text-muted)]">
                    Quotation: ₹{Math.round(m.estimated_cost_inr).toLocaleString("en-IN")}
                    {m.final_invoice_inr ? ` • Final Invoice: ₹${Math.round(m.final_invoice_inr).toLocaleString("en-IN")}` : ""} • Status: <strong className="uppercase">{m.status.replace(/_/g, " ")}</strong>
                  </p>
                  {m.completion_notes && <p className="text-[11px] text-emerald-700">Provider Notes: {m.completion_notes}</p>}
                </div>
                <div className="flex flex-wrap gap-2">
                  {!m.owner_expense_approved && m.estimated_cost_inr > 0 && (
                    <button type="button" onClick={() => approveExpense(m.id)} className="btn-gradient-emerald !py-1.5 text-xs">
                      Approve Quotation
                    </button>
                  )}
                  {m.status === "awaiting_owner_review" && (
                    <>
                      <button type="button" onClick={() => reviewMaintenanceCompletion(m.id, "approve_close")} className="btn-gradient-primary !py-1.5 text-xs">
                        <CheckCircle2 className="h-3.5 w-3.5" /> Approve Completion &amp; Close
                      </button>
                      <button type="button" onClick={() => reviewMaintenanceCompletion(m.id, "request_rework")} className="btn-outline-light !py-1.5 text-xs text-rose-600">
                        Request Rework
                      </button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        {/* INSPECTIONS */}
        {tab === "inspections" && (
          <div className="space-y-3">
            {(data?.inspections || []).map((i: any) => (
              <div key={i.id} className="card-premium p-4 flex flex-wrap items-center justify-between gap-3 text-xs">
                <div>
                  <p className="font-extrabold">{i.inspection_code} — {i.inspection_type} ({i.scheduled_date})</p>
                  <p className="text-[var(--color-text-muted)]">Inspector: {i.inspector_name} • Status: {i.status}</p>
                </div>
                <a href={`${API_V1}/property-management/inspections/${i.id}/pdf`} target="_blank" rel="noopener noreferrer" className="btn-outline-light !py-1.5 text-xs">
                  <Download className="h-3.5 w-3.5" /> PDF Report
                </a>
              </div>
            ))}
            {(data?.inspections || []).length === 0 && <div className="card-premium p-6 text-center text-xs text-[var(--color-text-muted)]">No inspections scheduled yet.</div>}
          </div>
        )}

        {/* PRIVATE VAULT */}
        {tab === "documents" && (
          <div className="space-y-3">
            {(data?.documents || []).map((d: any) => (
              <div key={d.id} className="card-premium p-4 flex items-center justify-between text-xs">
                <div><p className="font-extrabold">{d.title}</p><p className="text-[var(--color-text-muted)]">{d.category} • Private Encrypted Vault</p></div>
                <a href={`${API_V1}/property-management/documents/${d.id}/download`} className="btn-outline-light !py-1.5 text-xs">
                  <Download className="h-3.5 w-3.5" /> Download
                </a>
              </div>
            ))}
            {(data?.documents || []).length === 0 && <div className="card-premium p-6 text-center text-xs text-[var(--color-text-muted)]">No private documents uploaded yet.</div>}
          </div>
        )}

        {/* ZERO-BROKERAGE MANAGEMENT PLANS */}
        {tab === "plans" && (
          <div className="space-y-5">
            {subscriptions.length > 0 && (
              <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-xs space-y-1">
                <p className="font-extrabold text-emerald-900">Your Active / Requested Management Plans (Agreed Fees Locked)</p>
                {subscriptions.map((sub: any) => (
                  <p key={sub.id} className="text-emerald-800">
                    <strong>{sub.subscription_code}</strong> — {sub.plan_name} • ₹{Math.round(sub.agreed_monthly_fee_inr).toLocaleString("en-IN")}/mo + {sub.agreed_gst_pct}% GST • Status: <strong className="uppercase">{sub.status}</strong>
                  </p>
                ))}
              </div>
            )}
            <div className="grid gap-4 lg:grid-cols-3">
              {plans.map((pl: any) => (
                <div key={pl.id} className="card-premium p-5 flex flex-col justify-between space-y-4 text-xs">
                  <div className="space-y-2">
                    <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-blue-700">0% Property Brokerage</span>
                    <h3 className="text-base font-extrabold">{pl.name}</h3>
                    <p className="text-[var(--color-text-muted)]">{pl.tagline}</p>
                    <p className="text-xl font-extrabold text-slate-900">
                      ₹{Math.round(pl.monthly_fee_inr).toLocaleString("en-IN")}<span className="text-xs font-semibold text-slate-500">/mo + {pl.gst_pct}% GST</span>
                    </p>
                    <div className="space-y-1 pt-2">
                      {(pl.inclusions || []).map((inc: string, idx: number) => (
                        <p key={idx} className="flex items-start gap-1.5"><CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600 mt-0.5" /> {inc}</p>
                      ))}
                    </div>
                  </div>
                  <button type="button" onClick={() => subscribePlan(pl.id, pl.name)} className="btn-gradient-primary w-full justify-center !py-2 text-xs">
                    Accept Disclosed Fees &amp; Request Plan
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* NRI OWNER HELP CENTRE & SUPPORT TICKETS */}
        {tab === "help" && (
          <div className="space-y-5">
            {guidance?.steps && (
              <div className="card-premium p-5 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-extrabold">NRI Owner 12-Step Guided Walkthrough ({guidance.completion_pct}% Complete)</h2>
                  <div className="h-2.5 w-40 rounded-full bg-slate-200 overflow-hidden">
                    <div className="h-full bg-emerald-600" style={{ width: `${guidance.completion_pct}%` }} />
                  </div>
                </div>
                <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3 text-xs">
                  {guidance.steps.map((st: any) => (
                    <button key={st.step} type="button" onClick={() => setTab(st.tab)} className={`flex items-center gap-2 rounded-xl border p-2.5 text-left transition ${st.done ? "border-emerald-200 bg-emerald-50 text-emerald-900" : "border-slate-200 bg-white text-slate-700 hover:border-blue-300"}`}>
                      <span className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] font-extrabold ${st.done ? "bg-emerald-600 text-white" : "bg-slate-200 text-slate-700"}`}>
                        {st.done ? "✓" : st.step}
                      </span>
                      <span className="font-bold">{st.title}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="grid gap-5 lg:grid-cols-2">
              <form onSubmit={createSupportTicket} className="card-premium p-5 space-y-3 text-xs">
                <h2 className="text-sm font-extrabold">Contact Property Manager / Raise Support Ticket</h2>
                <select value={ticketForm.category} onChange={(e) => setTicketForm({ ...ticketForm, category: e.target.value })} className="input-premium text-xs">
                  <option value="general_support">General Support</option>
                  <option value="complaint">Complaint / Dispute</option>
                  <option value="renewal_request">Agreement Renewal / Rent Revision</option>
                  <option value="sale_request">Request Property Sale Assistance</option>
                  <option value="termination_request">Management Termination Request</option>
                </select>
                <input required placeholder="Subject *" value={ticketForm.subject} onChange={(e) => setTicketForm({ ...ticketForm, subject: e.target.value })} className="input-premium text-xs" />
                <textarea required rows={3} placeholder="Describe how our Bengaluru team can help..." value={ticketForm.description} onChange={(e) => setTicketForm({ ...ticketForm, description: e.target.value })} className="input-premium text-xs" />
                <button type="submit" className="btn-gradient-primary !py-2 text-xs">
                  <Send className="h-3.5 w-3.5" /> Submit Ticket
                </button>
              </form>

              <div className="card-premium p-5 space-y-3 text-xs">
                <h2 className="text-sm font-extrabold">Frequently Asked Questions &amp; My Tickets</h2>
                {(guidance?.faqs || []).map((f: any, idx: number) => (
                  <div key={idx} className="rounded-xl bg-slate-50 p-3 space-y-1">
                    <p className="font-extrabold text-slate-900">{f.q}</p>
                    <p className="text-slate-600">{f.a}</p>
                  </div>
                ))}
                {tickets.map((t: any) => (
                  <div key={t.id} className="border-t pt-2 space-y-0.5">
                    <p className="font-extrabold">{t.ticket_code} — {t.subject} <span className="uppercase text-[10px] text-blue-700">({t.status})</span></p>
                    {t.admin_response && <p className="text-emerald-700 font-semibold">Response: {t.admin_response}</p>}
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
