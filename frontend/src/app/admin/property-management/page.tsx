"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  RefreshCw, FileText, Users, Wrench, ClipboardCheck, Handshake, Download,
  CheckCircle2, Copy, Plus, ShieldCheck, MessageCircle, Send,
} from "lucide-react";
import { apiFetch, API_V1 } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

const ENQUIRY_STATUSES = [
  "new", "contacted", "qualified", "inspection_scheduled", "proposal_sent", "converted", "in_progress", "completed", "rejected",
];

export default function AdminPropertyManagementPage() {
  const { user, loading: authLoading } = useAuth();
  const [data, setData] = useState<any | null>(null);
  const [plans, setPlans] = useState<any[]>([]);
  const [tickets, setTickets] = useState<any[]>([]);
  const [tab, setTab] = useState("enquiries");
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [waResult, setWaResult] = useState<{ url?: string; message: string } | null>(null);

  const [agForm, setAgForm] = useState({
    owner_user_id: "",
    owner_name: "",
    owner_phone: "",
    owner_email: "",
    tenant_name: "",
    tenant_phone: "",
    tenant_email: "",
    property_address: "",
    monthly_rent_inr: "35000",
    security_deposit_inr: "150000",
    start_date: new Date().toISOString().slice(0, 10),
    end_date: new Date(Date.now() + 330 * 86400000).toISOString().slice(0, 10),
    custom_clauses: "",
  });

  const isStaff = ["super_admin", "admin", "property_manager", "sales_manager"].includes(user?.role || "");
  const isAdmin = ["super_admin", "admin"].includes(user?.role || "");

  const load = async () => {
    setLoading(true);
    setErr("");
    try {
      const [res, plansRes, tktRes] = await Promise.all([
        apiFetch("/admin/property-management/overview", { auth: true }),
        apiFetch("/property-management/plans?include_inactive=true").catch(() => ({ plans: [] })),
        apiFetch("/admin/property-management/support-tickets", { auth: true }).catch(() => []),
      ]);
      setData(res);
      setPlans(plansRes?.plans || []);
      setTickets(Array.isArray(tktRes) ? tktRes : []);
    } catch (e: any) {
      setErr(e?.message || "Failed to load Admin Property Management console.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user && isStaff) load();
    else if (!authLoading) setLoading(false);
  }, [user, authLoading, isStaff]);

  const updateEnquiryStatus = async (id: number, status: string) => {
    await apiFetch(`/admin/property-management/enquiries/${id}`, {
      method: "PATCH",
      auth: true,
      body: JSON.stringify({ status }),
    });
    setMsg(`Enquiry #${id} updated to ${status}.`);
    await load();
  };

  const updatePartnerStatus = async (id: number, status: string) => {
    await apiFetch(`/admin/property-management/partners/${id}`, {
      method: "PATCH",
      auth: true,
      body: JSON.stringify({ status }),
    });
    setMsg(`Partner #${id} marked as ${status}.`);
    await load();
  };

  const verifyOwnership = async (caseId: number) => {
    setMsg("");
    setErr("");
    try {
      await apiFetch(`/admin/property-management/cases/${caseId}/verify`, { method: "POST", auth: true });
      setMsg(`Managed property case #${caseId} ownership verified.`);
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to verify ownership.");
    }
  };

  const createAgreement = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      const res = await apiFetch("/admin/rental-agreements", {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          ...agForm,
          owner_user_id: Number(agForm.owner_user_id) || user?.id,
          monthly_rent_inr: Number(agForm.monthly_rent_inr),
          security_deposit_inr: Number(agForm.security_deposit_inr),
        }),
      });
      setMsg(`Rental Agreement ${res.agreement_number} created and sent for Owner Approval.`);
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to create agreement.");
    }
  };

  const sendWhatsAppInvite = async (agreementId: number, signerRole: string) => {
    setMsg("");
    setErr("");
    setWaResult(null);
    try {
      const res = await apiFetch(`/admin/rental-agreements/${agreementId}/send-whatsapp`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({ signer_role: signerRole, base_url: window.location.origin }),
      });
      if (res.sent_via_api) {
        setMsg(`WhatsApp Cloud API delivered signing link to ${signerRole.toUpperCase()}.`);
      } else {
        setWaResult({
          url: res.whatsapp_deep_link,
          message: `WhatsApp Business Cloud API credentials are not configured yet. Use the secure WhatsApp deep link below to send the ${signerRole.toUpperCase()} invitation directly.`,
        });
      }
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to send WhatsApp signing invitation.");
    }
  };

  const assignMaintenanceProvider = async (reqId: number) => {
    const providerIdRaw = prompt("Enter Service Provider User ID:");
    if (!providerIdRaw) return;
    const costRaw = prompt("Enter Quotation / Estimated Cost (INR):");
    setMsg("");
    setErr("");
    try {
      const res = await apiFetch(`/admin/property-management/maintenance/${reqId}/assign-provider`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          provider_user_id: Number(providerIdRaw),
          estimated_cost_inr: costRaw ? Number(costRaw) : undefined,
        }),
      });
      if (res.owner_approval_required) {
        setMsg(res.message || "Quotation exceeds owner threshold — held for Owner Approval.");
      } else {
        setMsg(`Service Provider #${providerIdRaw} assigned to maintenance ticket.`);
      }
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to assign service provider.");
    }
  };

  const editPlanMonthlyFee = async (plan: any) => {
    const raw = prompt(`Enter new Monthly Fee (INR) for ${plan.name}:`, String(plan.monthly_fee_inr));
    if (!raw) return;
    await apiFetch(`/admin/property-management/plans/${plan.id}`, {
      method: "PUT",
      auth: true,
      body: JSON.stringify({
        name: plan.name,
        tagline: plan.tagline,
        monthly_fee_inr: Number(raw),
        percentage_fee_pct: plan.percentage_fee_pct,
        onboarding_fee_inr: plan.onboarding_fee_inr,
        inspection_fee_inr: plan.inspection_fee_inr,
        maintenance_coord_fee_pct: plan.maintenance_coord_fee_pct,
        gst_pct: plan.gst_pct,
        inclusions: plan.inclusions || [],
        exclusions: plan.exclusions || [],
        terms_summary: plan.terms_summary,
        is_active: plan.is_active,
      }),
    });
    setMsg(`Updated ${plan.name} monthly fee to ₹${Number(raw).toLocaleString("en-IN")} (existing owner subscriptions keep their agreed fees).`);
    await load();
  };

  const resolveTicket = async (ticketId: number) => {
    const resp = prompt("Enter Admin response for this support ticket:");
    if (!resp) return;
    await apiFetch(`/admin/property-management/support-tickets/${ticketId}`, {
      method: "PATCH",
      auth: true,
      body: JSON.stringify({ status: "resolved", admin_response: resp }),
    });
    setMsg(`Support ticket #${ticketId} resolved and user notified.`);
    await load();
  };

  const finaliseAgreement = async (id: number) => {
    setMsg("");
    setErr("");
    try {
      await apiFetch(`/admin/rental-agreements/${id}/finalise`, { method: "POST", auth: true });
      setMsg("Rental Agreement finalised and immutable PDF locked.");
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Cannot finalise agreement yet.");
    }
  };

  const copySigningUrl = (path: string, role: string) => {
    const full = `${window.location.origin}${path}`;
    navigator.clipboard?.writeText(full);
    setMsg(`Copied secure ${role.toUpperCase()} signing link to clipboard.`);
  };

  if (authLoading) return <div className="p-16 text-center text-sm text-slate-500">Loading Admin Property Management...</div>;

  if (!user || !isStaff) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-4">
        <h1 className="text-2xl font-extrabold text-rose-700">Staff / Admin Authorization Required</h1>
        <Link href="/login?next=/admin/property-management" className="btn-gradient-primary">Sign In</Link>
      </div>
    );
  }

  const stats = data?.stats || {};

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-8 pb-16">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="rounded-full bg-indigo-100 px-3 py-0.5 text-[10px] font-extrabold uppercase text-indigo-800">
              {data?.role_scope === "admin" ? "Admin Full Control" : "Property Manager Assigned Scope"}
            </span>
            <h1 className="mt-1 text-2xl font-extrabold">NRI Property Management &amp; Rental Agreements</h1>
          </div>
          <div className="flex gap-2">
            <Link href="/provider/jobs" className="btn-outline-light !py-2 text-xs">Provider Portal</Link>
            <button type="button" onClick={load} className="btn-outline-light !py-2 text-xs">
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
            </button>
          </div>
        </div>

        {err && <div className="rounded-xl bg-rose-50 p-3 text-xs font-bold text-rose-700">{err}</div>}
        {msg && <div className="rounded-xl bg-emerald-50 p-3 text-xs font-bold text-emerald-700">{msg}</div>}
        {waResult && (
          <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-3.5 text-xs flex flex-wrap items-center justify-between gap-2">
            <span className="font-bold text-emerald-900">{waResult.message}</span>
            {waResult.url && (
              <a href={waResult.url} target="_blank" rel="noopener noreferrer" className="rounded-lg bg-emerald-600 px-3 py-1.5 font-bold text-white inline-flex items-center gap-1">
                <MessageCircle className="h-3.5 w-3.5" /> Open WhatsApp Invite
              </a>
            )}
          </div>
        )}

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
          {[
            { label: "Total Enquiries", val: stats.total_enquiries ?? 0 },
            { label: "Managed Properties", val: stats.total_managed_properties ?? 0 },
            { label: "Active Tenants", val: stats.active_tenants ?? 0 },
            { label: "Agreements Pending Sign", val: stats.agreements_waiting_signature ?? 0 },
            { label: "Approved Partners", val: stats.approved_partners ?? 0 },
          ].map((k) => (
            <div key={k.label} className="card-premium p-4">
              <p className="text-[10px] font-bold uppercase text-[var(--color-text-muted)]">{k.label}</p>
              <p className="mt-1 text-xl font-extrabold">{k.val}</p>
            </div>
          ))}
        </div>

        <div className="flex flex-wrap gap-1.5 border-b pb-3" style={{ borderColor: "var(--color-border)" }}>
          {[
            { id: "enquiries", label: "Enquiries", icon: Users },
            ...(isAdmin ? [{ id: "agreements", label: "Rental Agreements & WhatsApp", icon: FileText }] : []),
            { id: "cases", label: "Managed Properties", icon: ClipboardCheck },
            { id: "maintenance", label: "Maintenance & Providers", icon: Wrench },
            ...(isAdmin ? [{ id: "plans", label: "Pricing & Plans", icon: FileText }] : []),
            { id: "tickets", label: `Support & Complaints (${tickets.length})`, icon: MessageCircle },
            ...(isAdmin ? [{ id: "partners", label: "Partners", icon: Handshake }] : []),
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-bold ${
                tab === t.id ? "btn-gradient-primary" : "bg-[var(--color-card)] border text-[var(--color-text-muted)]"
              }`}
            >
              <t.icon className="h-3.5 w-3.5" /> {t.label}
            </button>
          ))}
        </div>

        {tab === "enquiries" && (
          <div className="card-premium overflow-x-auto">
            <table className="w-full min-w-[780px] text-left text-xs">
              <thead className="border-b bg-[var(--color-surface)] uppercase text-[var(--color-text-muted)]">
                <tr>
                  <th className="p-3">Enquiry ID / Client</th>
                  <th className="p-3">Service &amp; Location</th>
                  <th className="p-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {(data?.enquiries || []).map((e: any) => (
                  <tr key={e.id}>
                    <td className="p-3">
                      <p className="font-mono font-bold text-indigo-700">{e.enquiry_code}</p>
                      <p className="font-bold">{e.full_name}</p>
                      <p className="text-[11px] text-[var(--color-text-muted)]">{e.country_code} {e.mobile_number} • {e.email}</p>
                    </td>
                    <td className="p-3">
                      <p className="font-bold">{e.required_service}</p>
                      <p className="text-[11px]">{e.property_type} — {e.property_location}</p>
                    </td>
                    <td className="p-3">
                      <select
                        value={e.status}
                        disabled={!isAdmin}
                        onChange={(ev) => updateEnquiryStatus(e.id, ev.target.value)}
                        className="input-premium !py-1 text-xs"
                      >
                        {ENQUIRY_STATUSES.map((st) => <option key={st} value={st}>{st.replace(/_/g, " ")}</option>)}
                      </select>
                    </td>
                  </tr>
                ))}
                {(data?.enquiries || []).length === 0 && (
                  <tr><td colSpan={3} className="p-6 text-center text-[var(--color-text-muted)]">No enquiries yet.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        )}

        {tab === "agreements" && isAdmin && (
          <div className="space-y-5">
            <form onSubmit={createAgreement} className="card-premium p-5 space-y-3">
              <h2 className="text-sm font-extrabold flex items-center gap-1.5"><Plus className="h-4 w-4" /> Create NRI Rental Agreement</h2>
              <div className="grid gap-3 sm:grid-cols-3">
                <input required placeholder="Owner Name *" value={agForm.owner_name} onChange={(e) => setAgForm({ ...agForm, owner_name: e.target.value })} className="input-premium text-xs" />
                <input required placeholder="Owner Phone (Intl) *" value={agForm.owner_phone} onChange={(e) => setAgForm({ ...agForm, owner_phone: e.target.value })} className="input-premium text-xs" />
                <input placeholder="Owner User ID (defaults to you)" value={agForm.owner_user_id} onChange={(e) => setAgForm({ ...agForm, owner_user_id: e.target.value })} className="input-premium text-xs" />
                <input required placeholder="Tenant Name *" value={agForm.tenant_name} onChange={(e) => setAgForm({ ...agForm, tenant_name: e.target.value })} className="input-premium text-xs" />
                <input required placeholder="Tenant Phone *" value={agForm.tenant_phone} onChange={(e) => setAgForm({ ...agForm, tenant_phone: e.target.value })} className="input-premium text-xs" />
                <input required placeholder="Bengaluru Property Address *" value={agForm.property_address} onChange={(e) => setAgForm({ ...agForm, property_address: e.target.value })} className="input-premium text-xs" />
                <input required type="number" placeholder="Monthly Rent (₹) *" value={agForm.monthly_rent_inr} onChange={(e) => setAgForm({ ...agForm, monthly_rent_inr: e.target.value })} className="input-premium text-xs" />
                <input required type="number" placeholder="Security Deposit (₹)" value={agForm.security_deposit_inr} onChange={(e) => setAgForm({ ...agForm, security_deposit_inr: e.target.value })} className="input-premium text-xs" />
                <div className="grid grid-cols-2 gap-1.5">
                  <input type="date" value={agForm.start_date} onChange={(e) => setAgForm({ ...agForm, start_date: e.target.value })} className="input-premium text-xs" />
                  <input type="date" value={agForm.end_date} onChange={(e) => setAgForm({ ...agForm, end_date: e.target.value })} className="input-premium text-xs" />
                </div>
              </div>
              <button type="submit" className="btn-gradient-primary !py-2 text-xs">Generate Draft Agreement &amp; Send for Owner Approval</button>
            </form>

            {(data?.agreements || []).map((a: any) => (
              <div key={a.id} className="card-premium p-5 space-y-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-mono font-extrabold text-indigo-700">{a.agreement_number} (v{a.version})</span>
                    <p className="font-bold">{a.owner_name} ↔ {a.tenant_name} — {a.property_address}</p>
                  </div>
                  <span className="rounded-full bg-indigo-100 px-3 py-1 text-[10px] font-extrabold uppercase text-indigo-800">{a.status.replace(/_/g, " ")}</span>
                </div>
                <div className="flex flex-wrap gap-2">
                  <a href={`${API_V1}/rental-agreements/${a.id}/pdf`} target="_blank" rel="noopener noreferrer" className="btn-outline-light !py-1.5 text-xs">
                    <Download className="h-3.5 w-3.5" /> Preview / Download PDF
                  </a>
                  {(a.signers || []).map((s: any) => (
                    s.signing_path && (
                      <React.Fragment key={s.id}>
                        <button
                          type="button"
                          onClick={() => copySigningUrl(s.signing_path, s.role)}
                          className="btn-outline-light !py-1.5 text-xs"
                        >
                          <Copy className="h-3.5 w-3.5" /> Copy {s.role.toUpperCase()} Link ({s.status})
                        </button>
                        <button
                          type="button"
                          onClick={() => sendWhatsAppInvite(a.id, s.role)}
                          className="rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white inline-flex items-center gap-1"
                        >
                          <MessageCircle className="h-3.5 w-3.5" /> WhatsApp {s.role.toUpperCase()}
                        </button>
                      </React.Fragment>
                    )
                  ))}
                  {a.status !== "completed" && (
                    <button type="button" onClick={() => finaliseAgreement(a.id)} className="btn-gradient-emerald !py-1.5 text-xs">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Finalise Immutable PDF
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}

        {tab === "cases" && (
          <div className="grid gap-4 sm:grid-cols-2">
            {(data?.cases || []).map((c: any) => (
              <div key={c.id} className="card-premium p-4 text-xs space-y-2">
                <div className="flex items-center justify-between">
                  <p className="font-mono font-bold text-indigo-700">{c.case_code} • {c.status.toUpperCase()}</p>
                  {c.ownership_verified ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[10px] font-extrabold text-emerald-800">
                      <ShieldCheck className="h-3 w-3" /> Verified
                    </span>
                  ) : (
                    <button type="button" onClick={() => verifyOwnership(c.id)} className="rounded-lg bg-indigo-600 px-2.5 py-1 text-[11px] font-bold text-white">
                      Verify Ownership
                    </button>
                  )}
                </div>
                <p className="font-extrabold text-sm">{c.property_title}</p>
                <p className="text-[var(--color-text-muted)]">Owner: {c.owner_name} ({c.country_of_residence || "India"}) • {c.locality}</p>
              </div>
            ))}
          </div>
        )}

        {tab === "maintenance" && (
          <div className="space-y-3">
            {(data?.maintenance || []).map((m: any) => (
              <div key={m.id} className="card-premium p-4 text-xs flex flex-wrap justify-between items-center gap-3">
                <div>
                  <p className="font-extrabold">{m.request_code} — {m.title} ({m.category})</p>
                  <p className="text-[var(--color-text-muted)]">
                    Quotation: ₹{Math.round(m.estimated_cost_inr || 0).toLocaleString("en-IN")} • Status: <strong className="uppercase">{m.status.replace(/_/g, " ")}</strong> • Owner Approved: {m.owner_expense_approved ? "Yes" : "No"}
                  </p>
                </div>
                <button type="button" onClick={() => assignMaintenanceProvider(m.id)} className="btn-outline-light !py-1.5 text-xs">
                  <Send className="h-3.5 w-3.5" /> Assign Provider / Quote
                </button>
              </div>
            ))}
            {(data?.maintenance || []).length === 0 && (
              <div className="card-premium p-6 text-center text-xs text-[var(--color-text-muted)]">No maintenance tickets yet.</div>
            )}
          </div>
        )}

        {tab === "plans" && isAdmin && (
          <div className="grid gap-4 sm:grid-cols-3">
            {plans.map((pl: any) => (
              <div key={pl.id} className="card-premium p-4 text-xs space-y-2">
                <p className="font-extrabold text-sm">{pl.name}</p>
                <p className="text-slate-500">{pl.tagline}</p>
                <p className="font-extrabold text-blue-700">₹{Math.round(pl.monthly_fee_inr).toLocaleString("en-IN")}/mo + {pl.gst_pct}% GST</p>
                <button type="button" onClick={() => editPlanMonthlyFee(pl)} className="btn-outline-light !py-1.5 text-xs">
                  Configure Monthly Fee
                </button>
              </div>
            ))}
          </div>
        )}

        {tab === "tickets" && (
          <div className="space-y-3">
            {tickets.map((t: any) => (
              <div key={t.id} className="card-premium p-4 text-xs flex flex-wrap justify-between items-center gap-3">
                <div>
                  <p className="font-extrabold">{t.ticket_code} — {t.subject} ({t.category.replace(/_/g, " ")})</p>
                  <p className="text-slate-500">By {t.user_name} ({t.user_phone}) • Status: <strong className="uppercase">{t.status}</strong></p>
                  <p className="mt-1">{t.description}</p>
                </div>
                {t.status !== "resolved" && (
                  <button type="button" onClick={() => resolveTicket(t.id)} className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white">
                    Respond &amp; Resolve
                  </button>
                )}
              </div>
            ))}
            {tickets.length === 0 && <div className="card-premium p-6 text-center text-xs text-slate-500">No open support tickets or complaints.</div>}
          </div>
        )}

        {tab === "partners" && isAdmin && (
          <div className="card-premium overflow-x-auto">
            <table className="w-full min-w-[700px] text-left text-xs">
              <thead className="border-b bg-[var(--color-surface)] uppercase text-[var(--color-text-muted)]">
                <tr>
                  <th className="p-3">Partner</th>
                  <th className="p-3">Category &amp; Exp</th>
                  <th className="p-3">Status</th>
                  <th className="p-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y">
                {(data?.partners || []).map((p: any) => (
                  <tr key={p.id}>
                    <td className="p-3"><p className="font-bold">{p.full_name} ({p.partner_code})</p><p className="text-[11px]">{p.mobile_number} • {p.email}</p></td>
                    <td className="p-3">{p.service_category} ({p.experience_years} yrs, {p.city})</td>
                    <td className="p-3 uppercase font-bold text-[10px]">{p.status}</td>
                    <td className="p-3 text-right space-x-1">
                      <button type="button" onClick={() => updatePartnerStatus(p.id, "approved")} className="rounded-lg bg-emerald-600 px-2.5 py-1 text-[11px] font-bold text-white">Approve</button>
                      <button type="button" onClick={() => updatePartnerStatus(p.id, "rejected")} className="rounded-lg bg-rose-600 px-2.5 py-1 text-[11px] font-bold text-white">Reject</button>
                    </td>
                  </tr>
                ))}
                {(data?.partners || []).length === 0 && (
                  <tr><td colSpan={4} className="p-6 text-center text-[var(--color-text-muted)]">No partner applications yet.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
