"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Building2, FileText, Wallet, Wrench, HelpCircle, RefreshCw, ExternalLink,
  Download, CheckCircle2, Send,
} from "lucide-react";
import { apiFetch, API_V1 } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";

export default function TenantPortalPage() {
  const { user, loading: authLoading } = useAuth();
  const { t } = useLanguage();
  const [data, setData] = useState<any | null>(null);
  const [tab, setTab] = useState("properties");
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const [applyCaseId, setApplyCaseId] = useState<number | null>(null);
  const [applyForm, setApplyForm] = useState({ employer_name: "", monthly_income_inr: "85000", move_in_date: new Date(Date.now() + 14 * 86400000).toISOString().slice(0, 10), occupants_count: "2", notes: "" });
  const [ticketForm, setTicketForm] = useState({ category: "complaint", subject: "", description: "" });

  const load = async () => {
    setLoading(true);
    setErr("");
    try {
      const res = await apiFetch("/tenant-portal/overview", { auth: true });
      setData(res);
    } catch (e: any) {
      setErr(e?.message || "Failed to load Tenant Portal.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user) load();
    else if (!authLoading) setLoading(false);
  }, [user, authLoading]);

  const submitApplication = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!applyCaseId) return;
    setMsg("");
    setErr("");
    try {
      const res = await apiFetch("/tenant-portal/applications", {
        method: "POST",
        auth: true,
        body: JSON.stringify({
          case_id: applyCaseId,
          employer_name: applyForm.employer_name || undefined,
          monthly_income_inr: Number(applyForm.monthly_income_inr) || undefined,
          move_in_date: applyForm.move_in_date || undefined,
          occupants_count: Number(applyForm.occupants_count) || 1,
          notes: applyForm.notes || undefined,
        }),
      });
      setMsg(`Rental application ${res.application_code} submitted! The owner & Bengaluru admin team have been notified.`);
      setApplyCaseId(null);
      setTab("applications");
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to submit rental application.");
    }
  };

  const submitRentRef = async (rentId: number) => {
    const ref = prompt("Enter your UPI / NEFT / IMPS payment UTR reference:");
    if (!ref) return;
    setMsg("");
    setErr("");
    try {
      const res = await apiFetch(`/tenant-portal/rent/${rentId}/submit-reference`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({ payment_reference: ref }),
      });
      setMsg(res.message);
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to submit payment reference.");
    }
  };

  const submitTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    setErr("");
    try {
      const res = await apiFetch("/property-management/support-tickets", {
        method: "POST",
        auth: true,
        body: JSON.stringify(ticketForm),
      });
      setMsg(`Ticket ${res.ticket_code} submitted. Our Bengaluru support team will respond shortly.`);
      setTicketForm({ category: "complaint", subject: "", description: "" });
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to submit ticket.");
    }
  };

  if (authLoading) return <div className="p-16 text-center text-sm text-slate-500">{t("common.actions.loading")}</div>;

  if (!user) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-4">
        <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-extrabold uppercase text-emerald-800">{t("pages.tenantPortal.badge")}</span>
        <h1 className="text-2xl font-extrabold text-slate-900">{t("pages.tenantPortal.title")}</h1>
        <p className="text-sm text-slate-600">{t("pages.tenantPortal.subtitle")}</p>
        <div className="flex justify-center gap-3">
          <Link href="/login?next=/tenant-portal" className="btn-gradient-primary">{t("common.nav.login")}</Link>
          <Link href="/register?next=/tenant-portal" className="btn-outline-light">{t("common.nav.register")}</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 py-8 pb-16">
      <div className="mx-auto max-w-6xl px-4 sm:px-6 space-y-6">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="rounded-full bg-emerald-600 px-3 py-0.5 text-[10px] font-extrabold uppercase text-white">{t("pages.tenantPortal.badge")}</span>
            <h1 className="mt-1 text-2xl font-extrabold text-slate-900">{t("dashboard.welcomeBack")}, {user.full_name}</h1>
            <p className="text-xs text-slate-500">{t("pages.tenantPortal.subtitle")}</p>
          </div>
          <button type="button" onClick={load} className="btn-outline-light !py-2 text-xs">
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> {t("common.actions.refresh")}
          </button>
        </div>

        {err && <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs font-bold text-rose-700">{err}</div>}
        {msg && <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs font-bold text-emerald-800">{msg}</div>}

        <div className="flex flex-wrap gap-1.5 border-b border-slate-200 pb-3">
          {[
            { id: "properties", label: t("properties.searchHeading"), icon: Building2 },
            { id: "applications", label: `${t("pages.tenantPortal.myApplications")} (${(data?.applications || []).length})`, icon: CheckCircle2 },
            { id: "agreements", label: `${t("pages.tenantPortal.myAgreements")} (${(data?.agreements || []).length})`, icon: FileText },
            { id: "rent", label: t("pages.tenantPortal.rentPayments"), icon: Wallet },
            { id: "support", label: t("pages.tenantPortal.maintenanceRequests"), icon: HelpCircle },
          ].map((tabItem) => (
            <button
              key={tabItem.id}
              type="button"
              onClick={() => setTab(tabItem.id)}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-bold ${
                tab === tabItem.id ? "bg-blue-600 text-white shadow-sm" : "bg-white border border-slate-200 text-slate-700"
              }`}
            >
              <tabItem.icon className="h-3.5 w-3.5" /> {tabItem.label}
            </button>
          ))}
        </div>

        {tab === "properties" && (
          <div className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              {(data?.available_properties || []).map((p: any) => (
                <div key={p.case_id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-2 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-bold text-blue-700">{p.case_code}</span>
                    <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[10px] font-extrabold text-emerald-700">0% Brokerage • Verified</span>
                  </div>
                  <h2 className="text-sm font-extrabold text-slate-900">{p.property_title}</h2>
                  <p className="text-slate-500">{p.locality}, Bengaluru • {p.property_type}</p>
                  <p className="font-extrabold text-emerald-700">₹{Math.round(p.monthly_expected_rent_inr).toLocaleString("en-IN")}/month</p>
                  <button type="button" onClick={() => setApplyCaseId(p.case_id)} className="mt-2 rounded-xl bg-blue-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-blue-700">
                    Submit Rental Application
                  </button>
                </div>
              ))}
              {(data?.available_properties || []).length === 0 && (
                <div className="sm:col-span-2 rounded-2xl border border-slate-200 bg-white p-8 text-center text-xs text-slate-500">
                  No verified managed rentals listed right now. Browse all Bengaluru rentals at <Link href="/properties?listing_type=rent" className="text-blue-600 font-bold underline">Rent Properties</Link>.
                </div>
              )}
            </div>

            {applyCaseId && (
              <form onSubmit={submitApplication} className="rounded-2xl border-2 border-blue-200 bg-white p-5 shadow-sm space-y-3 text-xs">
                <h3 className="text-sm font-extrabold text-slate-900">Submit Rental Application (Property Case #{applyCaseId})</h3>
                <div className="grid gap-3 sm:grid-cols-4">
                  <input required placeholder="Employer / Company *" value={applyForm.employer_name} onChange={(e) => setApplyForm({ ...applyForm, employer_name: e.target.value })} className="input-premium text-xs sm:col-span-2" />
                  <input required type="number" placeholder="Monthly Income (₹) *" value={applyForm.monthly_income_inr} onChange={(e) => setApplyForm({ ...applyForm, monthly_income_inr: e.target.value })} className="input-premium text-xs" />
                  <input type="date" value={applyForm.move_in_date} onChange={(e) => setApplyForm({ ...applyForm, move_in_date: e.target.value })} className="input-premium text-xs" />
                  <textarea rows={2} placeholder="Intro & preferred move-in notes..." value={applyForm.notes} onChange={(e) => setApplyForm({ ...applyForm, notes: e.target.value })} className="input-premium text-xs sm:col-span-4" />
                </div>
                <div className="flex gap-2">
                  <button type="submit" className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-bold text-white">Submit Application</button>
                  <button type="button" onClick={() => setApplyCaseId(null)} className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-bold">Cancel</button>
                </div>
              </form>
            )}
          </div>
        )}

        {tab === "applications" && (
          <div className="space-y-3">
            {(data?.applications || []).map((a: any) => (
              <div key={a.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm flex flex-wrap justify-between items-center gap-3 text-xs">
                <div>
                  <p className="font-mono font-bold text-blue-700">{a.application_code}</p>
                  <p className="font-extrabold">Property Case #{a.case_id} • Employer: {a.employer_name || "—"} • Move-in: {a.move_in_date || "Flexible"}</p>
                  <p className="text-slate-500">KYC: <strong className="uppercase">{a.kyc_status}</strong> • Owner Decision: <strong className="uppercase">{a.owner_decision}</strong></p>
                </div>
                <span className="rounded-full bg-blue-50 px-3 py-1 text-[10px] font-extrabold uppercase text-blue-800">{a.status}</span>
              </div>
            ))}
            {(data?.applications || []).length === 0 && <div className="rounded-2xl border bg-white p-6 text-center text-xs text-slate-500">You have not submitted any rental applications yet.</div>}
          </div>
        )}

        {tab === "agreements" && (
          <div className="space-y-3">
            {(data?.agreements || []).map((ag: any) => (
              <div key={ag.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-2 text-xs">
                <div className="flex flex-wrap justify-between items-center gap-2">
                  <div>
                    <span className="font-mono font-bold text-blue-700">{ag.agreement_number}</span>
                    <h3 className="text-sm font-extrabold">{ag.property_address}</h3>
                    <p className="text-slate-500">Rent: ₹{Math.round(ag.monthly_rent_inr).toLocaleString("en-IN")}/mo • Deposit: ₹{Math.round(ag.security_deposit_inr).toLocaleString("en-IN")} • {ag.start_date} to {ag.end_date}</p>
                  </div>
                  <span className="rounded-full bg-indigo-100 px-3 py-1 text-[10px] font-extrabold uppercase text-indigo-800">{ag.status.replace(/_/g, " ")}</span>
                </div>
                <div className="flex flex-wrap gap-2 pt-1">
                  <a href={`${API_V1}/rental-agreements/${ag.id}/pdf`} target="_blank" rel="noopener noreferrer" className="btn-outline-light !py-1.5 text-xs">
                    <Download className="h-3.5 w-3.5" /> Download Agreement PDF
                  </a>
                  {ag.tenant_signing_path && ag.status !== "completed" && (
                    <Link href={ag.tenant_signing_path} className="btn-gradient-primary !py-1.5 text-xs">
                      Sign Agreement <ExternalLink className="h-3.5 w-3.5" />
                    </Link>
                  )}
                </div>
              </div>
            ))}
            {(data?.agreements || []).length === 0 && <div className="rounded-2xl border bg-white p-6 text-center text-xs text-slate-500">No rental agreements linked to your account yet.</div>}
          </div>
        )}

        {tab === "rent" && (
          <div className="space-y-3">
            {(data?.rent_records || []).map((r: any) => (
              <div key={r.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm flex flex-wrap justify-between items-center gap-3 text-xs">
                <div>
                  <p className="font-extrabold">{r.billing_month} ({r.receipt_code}) — ₹{Math.round(r.amount_inr).toLocaleString("en-IN")}</p>
                  <p className="text-slate-500">Due: {r.due_date} {r.payment_reference ? `• Ref: ${r.payment_reference}` : ""}</p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[10px] font-extrabold uppercase">{r.status}</span>
                  {r.status !== "paid" && (
                    <button type="button" onClick={() => submitRentRef(r.id)} className="rounded-lg bg-blue-600 px-3 py-1.5 text-[11px] font-bold text-white">
                      Submit Payment Ref
                    </button>
                  )}
                </div>
              </div>
            ))}
            {(data?.rent_records || []).length === 0 && <div className="rounded-2xl border bg-white p-6 text-center text-xs text-slate-500">No rent invoices found.</div>}
          </div>
        )}

        {tab === "support" && (
          <div className="space-y-4">
            <form onSubmit={submitTicket} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3 text-xs">
              <h2 className="text-sm font-extrabold flex items-center gap-1.5"><Wrench className="h-4 w-4 text-blue-600" /> Submit Complaint, Renewal, or Move-Out Notice</h2>
              <div className="grid gap-3 sm:grid-cols-3">
                <select value={ticketForm.category} onChange={(e) => setTicketForm({ ...ticketForm, category: e.target.value })} className="input-premium text-xs">
                  <option value="complaint">Maintenance / Complaint</option>
                  <option value="renewal_request">Lease Renewal Request</option>
                  <option value="move_out_notice">Move-Out Notice</option>
                  <option value="general_support">General Support</option>
                </select>
                <input required placeholder="Subject *" value={ticketForm.subject} onChange={(e) => setTicketForm({ ...ticketForm, subject: e.target.value })} className="input-premium text-xs sm:col-span-2" />
                <textarea required rows={3} placeholder="Describe your request clearly..." value={ticketForm.description} onChange={(e) => setTicketForm({ ...ticketForm, description: e.target.value })} className="input-premium text-xs sm:col-span-3" />
              </div>
              <button type="submit" className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-bold text-white inline-flex items-center gap-1.5">
                <Send className="h-3.5 w-3.5" /> Submit Ticket
              </button>
            </form>
            {(data?.tickets || []).map((t: any) => (
              <div key={t.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm text-xs space-y-1">
                <div className="flex justify-between">
                  <p className="font-extrabold">{t.ticket_code} — {t.subject}</p>
                  <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-blue-700">{t.status}</span>
                </div>
                {t.admin_response && <p className="text-emerald-700 font-semibold">Admin Response: {t.admin_response}</p>}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
