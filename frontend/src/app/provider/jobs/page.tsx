"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Wrench, RefreshCw, CheckCircle2, Play, ClipboardCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

export default function ServiceProviderJobsPage() {
  const { user, loading: authLoading } = useAuth();
  const [jobs, setJobs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const load = async () => {
    setLoading(true);
    setErr("");
    try {
      const res = await apiFetch("/property-management/provider/jobs", { auth: true });
      setJobs(Array.isArray(res) ? res : []);
    } catch (e: any) {
      setErr(e?.message || "Failed to load assigned service jobs.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user) load();
    else if (!authLoading) setLoading(false);
  }, [user, authLoading]);

  const updateJob = async (jobId: number, action: "accept" | "start_work" | "submit_completion") => {
    setMsg("");
    setErr("");
    let final_invoice_inr: number | undefined;
    let completion_notes: string | undefined;
    if (action === "submit_completion") {
      const inv = prompt("Enter Final Invoice Amount (INR):");
      if (inv) final_invoice_inr = Number(inv);
      completion_notes = prompt("Enter completion summary & work details:") || "Completed as per specification.";
    }
    try {
      await apiFetch(`/property-management/provider/jobs/${jobId}/update`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({ action, final_invoice_inr, completion_notes }),
      });
      setMsg(`Job updated (${action.replace("_", " ")}).`);
      await load();
    } catch (ex: any) {
      setErr(ex?.message || "Failed to update job.");
    }
  };

  if (authLoading) return <div className="p-16 text-center text-sm text-slate-500">Loading Service Provider Portal...</div>;

  if (!user) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-4">
        <h1 className="text-2xl font-extrabold">Indian Homes Service Provider Portal</h1>
        <p className="text-sm text-[var(--color-text-muted)]">Sign in with your verified Service Provider account to view and update your assigned Bengaluru maintenance jobs.</p>
        <Link href="/login?next=/provider/jobs" className="btn-gradient-primary">Sign In</Link>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-8 pb-16">
      <div className="mx-auto max-w-5xl px-4 sm:px-6 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="rounded-full bg-emerald-600 px-3 py-0.5 text-[10px] font-extrabold uppercase text-white">
              Verified Service Provider Portal
            </span>
            <h1 className="mt-1.5 text-2xl font-extrabold flex items-center gap-2">
              <Wrench className="h-6 w-6 text-indigo-600" /> My Assigned Maintenance Jobs
            </h1>
            <p className="text-xs text-[var(--color-text-muted)]">Strict RBAC: you only see jobs explicitly assigned to your account.</p>
          </div>
          <button type="button" onClick={load} className="btn-outline-light !py-2 text-xs">
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> Refresh
          </button>
        </div>

        {err && <div className="rounded-xl bg-rose-50 p-3 text-xs font-bold text-rose-700">{err}</div>}
        {msg && <div className="rounded-xl bg-emerald-50 p-3 text-xs font-bold text-emerald-700">{msg}</div>}

        <div className="space-y-4">
          {jobs.map((job) => (
            <div key={job.id} className="card-premium p-5 space-y-3 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono font-bold text-indigo-700">{job.request_code}</span>
                  <h2 className="text-sm font-extrabold">{job.title} ({job.category})</h2>
                  <p className="text-[var(--color-text-muted)]">{job.description}</p>
                </div>
                <span className="rounded-full bg-indigo-100 px-3 py-1 text-[10px] font-extrabold uppercase text-indigo-800">
                  {job.status.replace(/_/g, " ")}
                </span>
              </div>
              <p className="text-[11px] text-[var(--color-text-muted)]">
                Approved Estimate: <strong>₹{Math.round(job.estimated_cost_inr || 0).toLocaleString("en-IN")}</strong>
                {job.final_invoice_inr ? ` • Final Invoice: ₹${Math.round(job.final_invoice_inr).toLocaleString("en-IN")}` : ""}
              </p>
              <div className="flex flex-wrap gap-2 pt-1">
                {job.status === "assigned" && (
                  <>
                    <button type="button" onClick={() => updateJob(job.id, "accept")} className="btn-outline-light !py-1.5 text-xs">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Confirm Acceptance
                    </button>
                    <button type="button" onClick={() => updateJob(job.id, "start_work")} className="btn-gradient-primary !py-1.5 text-xs">
                      <Play className="h-3.5 w-3.5" /> Start Work
                    </button>
                  </>
                )}
                {job.status === "in_progress" && (
                  <button type="button" onClick={() => updateJob(job.id, "submit_completion")} className="btn-gradient-emerald !py-1.5 text-xs">
                    <ClipboardCheck className="h-3.5 w-3.5" /> Submit Completion &amp; Invoice
                  </button>
                )}
              </div>
            </div>
          ))}
          {!loading && jobs.length === 0 && (
            <div className="card-premium p-8 text-center text-xs text-[var(--color-text-muted)]">
              No maintenance jobs are currently assigned to your account.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
