"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Globe2, ShieldAlert, RefreshCw, Database, Trash2, FileText, Download,
  CheckCircle2, MessageCircle, Wallet, ExternalLink, Wrench, ClipboardCheck,
} from "lucide-react";
import { apiFetch, API_V1 } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

export default function NriDemoModePage() {
  const { user, loading: authLoading } = useAuth();
  const [data, setData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const isStaff = ["super_admin", "admin", "property_manager", "sales_manager"].includes(user?.role || "");
  const isAdmin = ["super_admin", "admin"].includes(user?.role || "");

  const load = async () => {
    setLoading(true);
    setErr("");
    try {
      const res = await apiFetch("/nri-demo/overview", { auth: true });
      setData(res);
    } catch (e: any) {
      setErr(e?.message || "Failed to load NRI Demo Mode.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user && isStaff) load();
    else if (!authLoading) setLoading(false);
  }, [user, authLoading, isStaff]);

  const seed = async () => {
    setMsg("");
    setErr("");
    try {
      const res = await apiFetch("/nri-demo/seed", { method: "POST", auth: true });
      setMsg(`Seeded all ${res.count} realistic NRI test datasets (London, Dubai, USA, Singapore, Australia) safely with TEST DATA labels.`);
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to seed 5 NRI test datasets.");
    }
  };

  const clear = async () => {
    setMsg("");
    setErr("");
    try {
      await apiFetch("/nri-demo/clear", { method: "DELETE", auth: true });
      setMsg("Cleared ONLY the 5 NRI test datasets. Real owner & property records remain untouched.");
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to clear demo datasets.");
    }
  };

  const simulate = async (caseCode: string, action: string) => {
    setMsg("");
    setErr("");
    try {
      const res = await apiFetch("/nri-demo/simulate", {
        method: "POST",
        auth: true,
        body: JSON.stringify({ case_code: caseCode, action }),
      });
      setMsg(`[${caseCode}] ${res.watermark}`);
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Demo simulation failed.");
    }
  };

  if (authLoading) return <div className="p-16 text-center text-sm text-slate-500">Loading NRI Demo Mode...</div>;

  if (!user || !isStaff) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-4">
        <span className="rounded-full bg-amber-100 px-3 py-1 text-xs font-extrabold uppercase text-amber-900">NRI Demo Mode — Authorized Staff Only</span>
        <h1 className="text-2xl font-extrabold text-slate-900">NRI Property Management Testing Sandbox</h1>
        <p className="text-sm text-slate-600">Sign in with an authorized Admin or Property Manager account to seed and safely test all 5 NRI owner scenarios (London, Dubai, USA, Singapore, Australia) without triggering real messages or payments.</p>
        <Link href="/login?next=/nri-demo" className="btn-gradient-primary">Sign In to Continue</Link>
      </div>
    );
  }

  const datasets = data?.datasets || [];

  return (
    <div className="min-h-screen bg-slate-50 py-8 pb-16">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 space-y-6">
        {/* Safety Watermark Banner */}
        <div className="rounded-2xl border-2 border-amber-400 bg-amber-50 p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-start gap-3 text-amber-950">
            <ShieldAlert className="h-5 w-5 shrink-0 text-amber-600 mt-0.5" />
            <div className="text-xs space-y-1">
              <p className="font-extrabold uppercase tracking-wide">NRI DEMO MODE — ISOLATED TEST SANDBOX (TEST DATA ONLY)</p>
              <p>All simulated actions in this sandbox are strictly isolated from live customers and carry mandatory watermarks: <strong>DEMO SIGNATURE – NOT LEGALLY VALID</strong> • <strong>DEMO TRANSACTION – NOT A REAL PAYMENT</strong> • <strong>DEMO NOTIFICATION – NOT SENT</strong>.</p>
            </div>
          </div>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={seed} className="rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-extrabold text-white hover:bg-emerald-700 inline-flex items-center gap-1.5">
              <Database className="h-3.5 w-3.5" /> Seed 5 NRI Test Datasets
            </button>
            {isAdmin && (
              <button type="button" onClick={clear} className="rounded-xl border border-rose-300 bg-rose-50 px-3.5 py-2 text-xs font-bold text-rose-700 hover:bg-rose-100 inline-flex items-center gap-1.5">
                <Trash2 className="h-3.5 w-3.5" /> Clear Test Data
              </button>
            )}
            <button type="button" onClick={load} className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-bold text-slate-700 inline-flex items-center gap-1">
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-extrabold text-slate-900 flex items-center gap-2">
              <Globe2 className="h-6 w-6 text-blue-600" /> 5 Realistic NRI Owner Test Datasets
            </h1>
            <p className="text-xs text-slate-500">London (UK) • Dubai (UAE) • United States • Singapore • Australia — all managing Bengaluru properties.</p>
          </div>
          <div className="flex gap-2">
            <Link href="/admin/property-management" className="btn-outline-light !py-2 text-xs">Admin NRI Console</Link>
            <Link href="/my-property-services" className="btn-gradient-primary !py-2 text-xs">Owner Control Center</Link>
          </div>
        </div>

        {err && <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs font-bold text-rose-700">{err}</div>}
        {msg && <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs font-bold text-emerald-800">{msg}</div>}

        {datasets.length === 0 ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-10 text-center space-y-3">
            <p className="text-sm font-extrabold text-slate-800">No NRI test datasets seeded yet.</p>
            <p className="text-xs text-slate-500">Click <strong>Seed 5 NRI Test Datasets</strong> above to create Rahul Kumar (London), Priya Sharma (Dubai), Arjun Rao (USA), Neha Patil (Singapore), and Sanjay Kulkarni (Australia).</p>
          </div>
        ) : (
          <div className="grid gap-5 lg:grid-cols-2">
            {datasets.map((d: any) => (
              <div key={d.case_code} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[10px] font-extrabold text-amber-900">TEST DATA</span>
                    <span className="font-mono font-bold text-blue-700">{d.case_code}</span>
                  </div>
                  <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-blue-800">{d.country}</span>
                </div>

                <div>
                  <h2 className="text-base font-extrabold text-slate-900">{d.owner_name} — {d.property_title.replace("[TEST DATA] ", "")}</h2>
                  <p className="text-slate-500">{d.address}</p>
                  <p className="mt-1 font-bold text-emerald-700">
                    Expected Rent: ₹{Math.round(d.expected_rent_inr).toLocaleString("en-IN")}/mo • Deposit: ₹{Math.round(d.tenant?.security_deposit_inr || 0).toLocaleString("en-IN")}
                  </p>
                </div>

                {d.tenant && (
                  <div className="rounded-xl bg-slate-50 p-3 space-y-1">
                    <p>Tenant: <strong>{d.tenant.full_name}</strong> • KYC: <strong className="uppercase">{d.tenant.verification_status}</strong> • Owner Approval: <strong className="uppercase">{d.tenant.owner_approval_status}</strong></p>
                    {d.agreement && (
                      <p>Agreement: <strong className="font-mono">{d.agreement.agreement_number}</strong> • Status: <strong className="uppercase text-indigo-700">{d.agreement.status.replace(/_/g, " ")}</strong></p>
                    )}
                    {d.maintenance?.length > 0 && (
                      <p className="flex items-center gap-1"><Wrench className="h-3.5 w-3.5 text-amber-600" /> {d.maintenance[0].title} — ₹{Math.round(d.maintenance[0].estimated_cost_inr).toLocaleString("en-IN")} ({d.maintenance[0].status.replace(/_/g, " ")})</p>
                    )}
                    {d.inspections?.length > 0 && (
                      <p className="flex items-center gap-1"><ClipboardCheck className="h-3.5 w-3.5 text-blue-600" /> Inspection {d.inspections[0].inspection_code} ({d.inspections[0].scheduled_date} • {d.inspections[0].status})</p>
                    )}
                  </div>
                )}

                <div className="flex flex-wrap gap-2 pt-1">
                  {d.agreement && (
                    <>
                      <a href={`${API_V1}/rental-agreements/${d.agreement.id}/pdf`} target="_blank" rel="noopener noreferrer" className="btn-outline-light !py-1.5 text-[11px]">
                        <FileText className="h-3.5 w-3.5" /> Agreement PDF
                      </a>
                      {d.agreement.owner_signing_path && (
                        <Link href={d.agreement.owner_signing_path} className="btn-gradient-primary !py-1.5 text-[11px]">
                          Open Signing Canvas <ExternalLink className="h-3 w-3" />
                        </Link>
                      )}
                      <button type="button" onClick={() => simulate(d.case_code, "simulate_signature")} className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1.5 text-[11px] font-bold text-amber-900">
                        Simulate Signature
                      </button>
                      <button type="button" onClick={() => simulate(d.case_code, "simulate_whatsapp")} className="rounded-lg border border-emerald-300 bg-emerald-50 px-2.5 py-1.5 text-[11px] font-bold text-emerald-900 inline-flex items-center gap-1">
                        <MessageCircle className="h-3 w-3" /> Sim WhatsApp
                      </button>
                    </>
                  )}
                  {d.tenant?.owner_approval_status === "pending" && (
                    <button type="button" onClick={() => simulate(d.case_code, "approve_demo_tenant")} className="rounded-lg bg-emerald-600 px-2.5 py-1.5 text-[11px] font-bold text-white inline-flex items-center gap-1">
                      <CheckCircle2 className="h-3 w-3" /> Approve Demo Tenant
                    </button>
                  )}
                  {d.maintenance?.length > 0 && !d.maintenance[0].owner_expense_approved && (
                    <button type="button" onClick={() => simulate(d.case_code, "approve_demo_maintenance")} className="rounded-lg bg-emerald-600 px-2.5 py-1.5 text-[11px] font-bold text-white">
                      Approve Painting Quote
                    </button>
                  )}
                  {d.inspections?.length > 0 && (
                    <a href={`${API_V1}/property-management/inspections/${d.inspections[0].id}/pdf`} target="_blank" rel="noopener noreferrer" className="btn-outline-light !py-1.5 text-[11px]">
                      <Download className="h-3.5 w-3.5" /> Inspection PDF
                    </a>
                  )}
                  <button type="button" onClick={() => simulate(d.case_code, "simulate_payment")} className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-[11px] font-bold text-slate-700 inline-flex items-center gap-1">
                    <Wallet className="h-3 w-3" /> Sim Rent Payment
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
