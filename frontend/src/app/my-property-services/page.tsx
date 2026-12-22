"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Building2, Users, FileText, Wallet, Wrench, ClipboardCheck, FolderLock,
  Plus, Download, CheckCircle2, RefreshCw, Upload, ExternalLink,
} from "lucide-react";
import { apiFetch, API_V1 } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

export default function OwnerPropertyServicesPage() {
  const { user, loading: authLoading } = useAuth();
  const [data, setData] = useState<any | null>(null);
  const [tab, setTab] = useState("overview");
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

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

  const load = async () => {
    setLoading(true);
    setErr("");
    try {
      const res = await apiFetch("/property-management/owner/overview", { auth: true });
      setData(res);
      if (res?.properties?.length && !maintForm.case_id) {
        setMaintForm((f) => ({ ...f, case_id: String(res.properties[0].id) }));
      }
    } catch (e: any) {
      setErr(e?.message || "Failed to load Property Management dashboard.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user) load();
    else if (!authLoading) setLoading(false);
  }, [user, authLoading]);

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
      setPropForm({ property_title: "", property_type: "apartment", locality: "", address: "", country_of_residence: "United Kingdom", monthly_expected_rent_inr: "35000" });
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to register property.");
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
    await apiFetch(`/property-management/owner/maintenance/${id}/approve-expense`, { method: "POST", auth: true });
    setMsg("Maintenance expense approved.");
    await load();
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

  if (authLoading) return <div className="p-16 text-center text-sm text-slate-500">Loading your NRI Property Workspace...</div>;

  if (!user) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-4">
        <h1 className="text-2xl font-extrabold">NRI &amp; Property Owner Workspace</h1>
        <p className="text-sm text-[var(--color-text-muted)]">Sign in to manage your Bengaluru properties, approve rental agreements, sign remotely, and monitor rent &amp; inspections.</p>
        <Link href="/login?next=/my-property-services" className="btn-gradient-primary">Sign In to Continue</Link>
      </div>
    );
  }

  const s = data?.summary || {};
  const tabs = [
    { id: "overview", label: "Overview", icon: Building2 },
    { id: "properties", label: "My Properties", icon: Building2 },
    { id: "agreements", label: "Rental Agreements", icon: FileText },
    { id: "tenants", label: "Tenants", icon: Users },
    { id: "rent", label: "Rent & Statements", icon: Wallet },
    { id: "maintenance", label: "Maintenance", icon: Wrench },
    { id: "inspections", label: "Inspections", icon: ClipboardCheck },
    { id: "documents", label: "Private Vault", icon: FolderLock },
  ];

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-8 pb-16">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="rounded-full bg-indigo-600 px-3 py-0.5 text-[10px] font-extrabold uppercase text-white">
              NRI / Owner Property Management
            </span>
            <h1 className="mt-1.5 text-2xl font-extrabold">Your Property in India. Your Control From Anywhere.</h1>
          </div>
          <div className="flex gap-2">
            <button type="button" onClick={load} className="btn-outline-light !py-2 text-xs">
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
            </button>
            <Link href="/nri-property-management" className="btn-outline-light !py-2 text-xs">Service Info</Link>
          </div>
        </div>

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

        {tab === "overview" && (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              { label: "Managed Properties", val: s.total_properties ?? 0 },
              { label: "Rented / Active Tenants", val: `${s.rented_properties ?? 0} / ${s.total_tenants ?? 0}` },
              { label: "Agreements Awaiting Action", val: s.agreements_awaiting_action ?? 0 },
              { label: "Monthly Expected Rent", val: `₹${Math.round(s.monthly_expected_rent_inr || 0).toLocaleString("en-IN")}` },
              { label: "Received Rent (INR)", val: `₹${Math.round(s.received_rent_inr || 0).toLocaleString("en-IN")}` },
              { label: "Pending Rent (INR)", val: `₹${Math.round(s.pending_rent_inr || 0).toLocaleString("en-IN")}` },
              { label: "Pending Maintenance", val: s.pending_maintenance ?? 0 },
              { label: "Upcoming Inspections", val: s.upcoming_inspections ?? 0 },
            ].map((k) => (
              <div key={k.label} className="card-premium p-4">
                <p className="text-[11px] font-bold text-[var(--color-text-muted)]">{k.label}</p>
                <p className="mt-1 text-xl font-extrabold">{k.val}</p>
              </div>
            ))}
          </div>
        )}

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
                <div key={p.id} className="card-premium p-5 space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-[11px] font-bold text-indigo-600">{p.case_code}</span>
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[10px] font-extrabold uppercase">{p.status}</span>
                  </div>
                  <h3 className="text-sm font-extrabold">{p.property_title}</h3>
                  <p className="text-xs text-[var(--color-text-muted)]">{p.address} ({p.locality})</p>
                  <p className="text-xs">Manager: <strong>{p.assigned_manager_name}</strong></p>
                  <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-bold mt-2">
                    <Upload className="h-3.5 w-3.5" /> Upload Ownership Document (Private)
                    <input type="file" accept=".pdf,image/*" className="hidden" onChange={(e) => uploadDoc(p.id, e)} />
                  </label>
                </div>
              ))}
            </div>
          </div>
        )}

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

        {tab === "tenants" && (
          <div className="card-premium p-5 space-y-2">
            <h2 className="text-sm font-extrabold">Managed Tenants</h2>
            {(data?.tenants || []).map((t: any) => (
              <div key={t.id} className="border-t pt-3 flex justify-between text-xs">
                <div><p className="font-bold">{t.full_name}</p><p className="text-[var(--color-text-muted)]">Verification: {t.verification_status} • Lease: {t.lease_start_date} – {t.lease_end_date}</p></div>
                <p className="font-extrabold">₹{Math.round(t.monthly_rent_inr).toLocaleString("en-IN")}/mo</p>
              </div>
            ))}
            {(data?.tenants || []).length === 0 && <p className="text-xs text-[var(--color-text-muted)]">No active tenants yet.</p>}
          </div>
        )}

        {tab === "rent" && (
          <div className="card-premium p-5 space-y-2">
            <h2 className="text-sm font-extrabold">Rent Payments &amp; INR Statements</h2>
            {(data?.rent_payments || []).map((r: any) => (
              <div key={r.id} className="border-t pt-3 flex justify-between text-xs">
                <div><p className="font-bold">{r.billing_month} ({r.receipt_code})</p><p className="text-[var(--color-text-muted)]">Due: {r.due_date}</p></div>
                <div className="text-right"><p className="font-extrabold">₹{Math.round(r.amount_inr).toLocaleString("en-IN")}</p><span className="uppercase text-[10px] font-bold">{r.status}</span></div>
              </div>
            ))}
            {(data?.rent_payments || []).length === 0 && <p className="text-xs text-[var(--color-text-muted)]">No rent records yet.</p>}
          </div>
        )}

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
                <div>
                  <p className="font-extrabold">{m.request_code} — {m.title} ({m.category})</p>
                  <p className="text-[var(--color-text-muted)]">Est. Cost: ₹{Math.round(m.estimated_cost_inr).toLocaleString("en-IN")} • Status: <strong>{m.status.replace(/_/g, " ")}</strong></p>
                </div>
                {!m.owner_expense_approved && m.estimated_cost_inr > 0 && (
                  <button type="button" onClick={() => approveExpense(m.id)} className="btn-gradient-emerald !py-1.5 text-xs">
                    Approve Expense
                  </button>
                )}
              </div>
            ))}
          </div>
        )}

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
      </div>
    </div>
  );
}
