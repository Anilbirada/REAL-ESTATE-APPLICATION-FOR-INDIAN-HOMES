"use client";

import React, { useEffect, useState, useCallback } from "react";
import Link from "next/link";
import {
  Building2,
  Users,
  UserCheck,
  Search,
  Phone,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  ExternalLink,
  Eye,
  X,
  RefreshCw,
  ShieldAlert,
  Clock,
  Tag,
  KeyRound,
  Calendar,
} from "lucide-react";
import { apiFetch, resolveImageUrl } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";

export default function PropertyPostingManagementTab() {
  const { t } = useLanguage();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionMsg, setActionMsg] = useState("");

  const [activeSubTab, setActiveSubTab] = useState<"posters" | "agents" | "submissions">("posters");
  const [roleFilter, setRoleFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [search, setSearch] = useState("");

  // Poster / Agent detail modal
  const [selectedPoster, setSelectedPoster] = useState<any>(null);
  const [posterLoading, setPosterLoading] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const qs = new URLSearchParams();
      if (roleFilter !== "all") qs.set("role", roleFilter);
      if (statusFilter !== "all") qs.set("status", statusFilter);
      if (search.trim()) qs.set("search", search.trim());
      const suffix = qs.toString() ? `?${qs.toString()}` : "";
      const res = await apiFetch(`/admin/property-posting-management${suffix}`, { auth: true });
      setData(res);
    } catch (err: any) {
      setError(err?.message || "Failed to load Property Posting Management data.");
    } finally {
      setLoading(false);
    }
  }, [roleFilter, statusFilter, search]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openPosterHistory = async (userId: number) => {
    setPosterLoading(true);
    setSelectedPoster({ loading: true });
    try {
      const res = await apiFetch(`/admin/posters/${userId}/properties`, { auth: true });
      setSelectedPoster(res);
    } catch (err: any) {
      setSelectedPoster(null);
      setActionMsg(`Error: ${err?.message || "Could not load poster history"}`);
    } finally {
      setPosterLoading(false);
    }
  };

  const handleModerate = async (propertyId: number, action: string) => {
    let reason: string | undefined;
    if (action === "reject" || action === "request_corrections") {
      const input = window.prompt(
        action === "reject" ? "Enter rejection reason:" : "Enter requested corrections:"
      );
      if (input === null) return;
      reason = input.trim() || undefined;
    }
    setActionMsg("");
    try {
      await apiFetch(`/properties/${propertyId}/moderate`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({ action, reason }),
      });
      setActionMsg(`Property #${propertyId} updated (${action.replace(/_/g, " ")}).`);
      await loadData();
    } catch (err: any) {
      setActionMsg(`Error: ${err?.message || "Moderation failed"}`);
    }
  };

  const handleAssignAgent = async (propertyId: number, agentIdStr: string) => {
    setActionMsg("");
    try {
      const agent_id = agentIdStr ? Number(agentIdStr) : null;
      await apiFetch(`/admin/properties/${propertyId}/assign-agent`, {
        method: "POST",
        auth: true,
        body: JSON.stringify({ agent_id }),
      });
      setActionMsg(
        agent_id
          ? `Assigned Agent #${agent_id} to Property #${propertyId}. Public contact updated.`
          : `Unassigned agent from Property #${propertyId}.`
      );
      await loadData();
    } catch (err: any) {
      setActionMsg(`Error: ${err?.message || "Agent assignment failed"}`);
    }
  };

  const stats = data?.stats;
  const posters: any[] = data?.posters || [];
  const agents: any[] = data?.agent_performance || [];
  const submissions: any[] = data?.recent_submissions || [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <span className="inline-flex items-center gap-1 rounded-full bg-indigo-100 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-indigo-800">
            {t("admin.rbacAuditBadge")}
          </span>
          <h2 className="mt-1 text-xl font-extrabold text-slate-900">
            {t("admin.propertyPostingMgmt")}
          </h2>
          <p className="text-xs text-slate-500">
            {t("admin.propertyPostingSubtitle")}
          </p>
        </div>
        <button type="button" onClick={loadData} className="btn-outline-light !py-2 text-xs">
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} /> {t("common.actions.refresh")}
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs font-bold text-rose-700">
          {error}
        </div>
      )}

      {actionMsg && (
        <div
          className={`rounded-xl px-4 py-2.5 text-xs font-bold ${
            actionMsg.startsWith("Error") ? "bg-rose-50 text-rose-700" : "bg-emerald-50 text-emerald-700"
          }`}
        >
          {actionMsg}
        </div>
      )}

      {stats?.non_bengaluru_flagged_count > 0 && (
        <div className="flex items-center gap-2.5 rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs font-bold text-amber-900">
          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />
          {stats.non_bengaluru_flagged_count} historical non-Bengaluru property record(s) flagged for administrator review.
        </div>
      )}

      {/* 12 Required Real Database Statistics */}
      {stats && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          {[
            { label: t("admin.kpis.totalPropertiesPosted"), val: stats.total_properties_posted, icon: Building2, tone: "text-blue-700 bg-blue-50" },
            { label: t("admin.kpis.uniquePosters"), val: stats.unique_property_posters, icon: Users, tone: "text-purple-700 bg-purple-50" },
            { label: t("admin.kpis.activeAgents"), val: stats.total_active_agents, icon: UserCheck, tone: "text-indigo-700 bg-indigo-50" },
            { label: t("admin.kpis.agentPosted"), val: stats.agent_posted_properties, icon: UserCheck, tone: "text-cyan-700 bg-cyan-50" },
            { label: t("admin.kpis.ownerPosted"), val: stats.owner_posted_properties, icon: Users, tone: "text-emerald-700 bg-emerald-50" },
            { label: t("admin.kpis.pendingApproval"), val: stats.pending_approval_properties, icon: Clock, tone: "text-amber-700 bg-amber-50" },
            { label: t("admin.kpis.approvedProperties"), val: stats.approved_properties, icon: CheckCircle2, tone: "text-emerald-700 bg-emerald-50" },
            { label: t("admin.kpis.rejectedProperties"), val: stats.rejected_properties, icon: XCircle, tone: "text-rose-700 bg-rose-50" },
            { label: t("admin.kpis.soldProperties"), val: stats.sold_properties, icon: Tag, tone: "text-slate-700 bg-slate-100" },
            { label: t("admin.kpis.rentedProperties"), val: stats.rented_properties, icon: KeyRound, tone: "text-violet-700 bg-violet-50" },
            { label: t("admin.kpis.postedToday"), val: stats.properties_posted_today, icon: Calendar, tone: "text-blue-700 bg-blue-50" },
            { label: t("admin.kpis.postedThisMonth"), val: stats.properties_posted_this_month, icon: Calendar, tone: "text-indigo-700 bg-indigo-50" },
          ].map((kpi) => (
            <div key={kpi.label} className="card-premium p-4">
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold text-slate-500">{kpi.label}</span>
                <span className={`rounded-lg p-1.5 ${kpi.tone}`}>
                  <kpi.icon className="h-3.5 w-3.5" />
                </span>
              </div>
              <p className="mt-2 text-2xl font-extrabold text-slate-900">{kpi.val}</p>
            </div>
          ))}
        </div>
      )}

      {/* Search & Filter Bar */}
      <div className="card-premium p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          {[
            { id: "posters", label: `Property Posters (${posters.length})` },
            { id: "agents", label: `Agent Performance (${agents.length})` },
            { id: "submissions", label: `Submissions & Controls (${submissions.length})` },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setActiveSubTab(t.id as any)}
              className={`rounded-xl px-3.5 py-2 text-xs font-extrabold transition ${
                activeSubTab === t.id
                  ? "btn-gradient-primary !py-2"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name, mobile, Agent ID..."
              className="input-premium !py-1.5 pl-8 text-xs w-56"
            />
          </div>
          {activeSubTab === "posters" && (
            <select
              value={roleFilter}
              onChange={(e) => setRoleFilter(e.target.value)}
              className="input-premium !py-1.5 text-xs w-32"
            >
              <option value="all">All Roles</option>
              <option value="agent">Agents</option>
              <option value="owner">Owners</option>
              <option value="builder">Builders</option>
            </select>
          )}
          {activeSubTab === "submissions" && (
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="input-premium !py-1.5 text-xs w-36"
            >
              <option value="all">All Statuses</option>
              <option value="pending_approval">Pending Approval</option>
              <option value="published">Published</option>
              <option value="verified">Verified</option>
              <option value="rejected">Rejected</option>
              <option value="sold">Sold</option>
              <option value="rented">Rented</option>
            </select>
          )}
        </div>
      </div>

      {/* SUB-TAB 1: PROPERTY POSTER MANAGEMENT TABLE */}
      {activeSubTab === "posters" && (
        <div className="card-premium overflow-x-auto">
          <table className="w-full min-w-[920px] text-left text-xs">
            <thead className="border-b border-slate-100 bg-slate-50 uppercase text-slate-600">
              <tr>
                <th className="p-3.5">Poster ID</th>
                <th className="p-3.5">Name</th>
                <th className="p-3.5">Mobile Number</th>
                <th className="p-3.5">Account Role</th>
                <th className="p-3.5">Agent ID</th>
                <th className="p-3.5">Total</th>
                <th className="p-3.5">Approved</th>
                <th className="p-3.5">Pending</th>
                <th className="p-3.5">Rejected</th>
                <th className="p-3.5">Last Posting</th>
                <th className="p-3.5">Status</th>
                <th className="p-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {posters.length === 0 ? (
                <tr>
                  <td colSpan={12} className="p-8 text-center text-slate-500">
                    {loading ? "Loading posters..." : "No matching property posters found."}
                  </td>
                </tr>
              ) : (
                posters.map((p) => (
                  <tr key={p.poster_id} className="hover:bg-slate-50/70">
                    <td className="p-3.5 font-mono font-bold text-slate-700">#{p.poster_id}</td>
                    <td className="p-3.5 font-bold text-slate-900">{p.name}</td>
                    <td className="p-3.5 font-mono font-bold text-blue-700">
                      {p.mobile_number ? (
                        <a href={`tel:${p.mobile_number}`} className="inline-flex items-center gap-1 hover:underline">
                          <Phone className="h-3 w-3" /> {p.mobile_number}
                        </a>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>
                    <td className="p-3.5">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[10px] font-extrabold ${
                          p.account_role === "Agent"
                            ? "bg-indigo-100 text-indigo-800"
                            : "bg-emerald-100 text-emerald-800"
                        }`}
                      >
                        {p.account_role}
                      </span>
                    </td>
                    <td className="p-3.5 font-mono text-slate-600">{p.agent_code || "—"}</td>
                    <td className="p-3.5 font-extrabold text-slate-900">{p.total_properties_posted}</td>
                    <td className="p-3.5 font-bold text-emerald-700">{p.approved_properties}</td>
                    <td className="p-3.5 font-bold text-amber-700">{p.pending_properties}</td>
                    <td className="p-3.5 font-bold text-rose-700">{p.rejected_properties}</td>
                    <td className="p-3.5 text-slate-500">
                      {p.last_posting_date ? new Date(p.last_posting_date).toLocaleDateString("en-IN") : "—"}
                    </td>
                    <td className="p-3.5">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                          p.account_status === "Active"
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-rose-50 text-rose-700"
                        }`}
                      >
                        {p.account_status}
                      </span>
                    </td>
                    <td className="p-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => openPosterHistory(p.poster_id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-blue-50 px-2.5 py-1 font-bold text-blue-700 hover:bg-blue-100"
                      >
                        <Eye className="h-3.5 w-3.5" /> View Properties
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* SUB-TAB 2: AGENT-WISE PERFORMANCE REPORT */}
      {activeSubTab === "agents" && (
        <div className="card-premium overflow-x-auto">
          <table className="w-full min-w-[900px] text-left text-xs">
            <thead className="border-b border-slate-100 bg-slate-50 uppercase text-slate-600">
              <tr>
                <th className="p-3.5">Agent ID</th>
                <th className="p-3.5">Agent Name</th>
                <th className="p-3.5">Agent Mobile</th>
                <th className="p-3.5">Posted</th>
                <th className="p-3.5">Pending</th>
                <th className="p-3.5">Approved</th>
                <th className="p-3.5">Rejected</th>
                <th className="p-3.5">Sold</th>
                <th className="p-3.5">Rented</th>
                <th className="p-3.5">Latest Activity</th>
                <th className="p-3.5 text-right">Listings</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {agents.length === 0 ? (
                <tr>
                  <td colSpan={11} className="p-8 text-center text-slate-500">
                    No agents found.
                  </td>
                </tr>
              ) : (
                agents.map((ag) => (
                  <tr key={ag.agent_id} className="hover:bg-slate-50/70">
                    <td className="p-3.5 font-mono font-bold text-indigo-700">{ag.agent_code}</td>
                    <td className="p-3.5">
                      <p className="font-bold text-slate-900">{ag.agent_name}</p>
                      <p className="text-[10px] text-slate-500">{ag.agency_name}</p>
                    </td>
                    <td className="p-3.5 font-mono font-bold text-blue-700">{ag.agent_mobile || "—"}</td>
                    <td className="p-3.5 font-extrabold text-slate-900">{ag.total_posted}</td>
                    <td className="p-3.5 font-bold text-amber-700">{ag.pending_approval}</td>
                    <td className="p-3.5 font-bold text-emerald-700">{ag.approved}</td>
                    <td className="p-3.5 font-bold text-rose-700">{ag.rejected}</td>
                    <td className="p-3.5 font-bold text-slate-700">{ag.sold}</td>
                    <td className="p-3.5 font-bold text-purple-700">{ag.rented}</td>
                    <td className="p-3.5 text-slate-500">
                      {ag.latest_activity ? new Date(ag.latest_activity).toLocaleDateString("en-IN") : "No activity"}
                    </td>
                    <td className="p-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => openPosterHistory(ag.user_id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-indigo-50 px-2.5 py-1 font-bold text-indigo-700 hover:bg-indigo-100"
                      >
                        <Eye className="h-3.5 w-3.5" /> View Listings
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {/* SUB-TAB 3: SUBMISSIONS, MODERATION & AGENT ASSIGNMENT */}
      {activeSubTab === "submissions" && (
        <div className="card-premium overflow-x-auto">
          <table className="w-full min-w-[980px] text-left text-xs">
            <thead className="border-b border-slate-100 bg-slate-50 uppercase text-slate-600">
              <tr>
                <th className="p-3.5">Property</th>
                <th className="p-3.5">Location</th>
                <th className="p-3.5">Public Contact</th>
                <th className="p-3.5">Internal Owner (Admin)</th>
                <th className="p-3.5">Status</th>
                <th className="p-3.5">Assign Agent</th>
                <th className="p-3.5 text-right">Admin Controls</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {submissions.map((p) => (
                <tr key={p.id} className="hover:bg-slate-50/70">
                  <td className="p-3.5">
                    <div className="flex items-center gap-2.5">
                      <img
                        src={resolveImageUrl(p.primary_image)}
                        alt={p.title}
                        className="h-11 w-14 rounded-lg object-cover border shrink-0"
                      />
                      <div className="min-w-0">
                        <Link href={`/property/${p.slug}`} className="inline-flex items-center gap-1 font-bold text-slate-900 hover:text-blue-600">
                          {p.title} <ExternalLink className="h-3 w-3" />
                        </Link>
                        <p className="font-mono text-[10px] text-slate-500">
                          {p.property_code} • {p.price_display} • {p.images?.length || 0} photos
                        </p>
                      </div>
                    </div>
                  </td>
                  <td className="p-3.5">
                    <p className="font-semibold text-slate-800">{p.locality}</p>
                    <p className="text-[10px] text-slate-500">{p.region_name}</p>
                  </td>
                  <td className="p-3.5">
                    <p className="font-bold text-slate-900">{p.public_contact?.name || "—"}</p>
                    <p className="font-mono text-[11px] text-blue-700">{p.public_contact?.phone || "—"}</p>
                    <span className="text-[10px] font-bold uppercase text-indigo-600">{p.public_contact?.type}</span>
                  </td>
                  <td className="p-3.5">
                    <p className="font-semibold text-slate-800">{p.internal_owner?.name || "—"}</p>
                    <p className="font-mono text-[11px] text-slate-600">{p.internal_owner?.phone || "—"}</p>
                  </td>
                  <td className="p-3.5">
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-bold capitalize text-slate-800">
                      {p.status?.replace(/_/g, " ")}
                    </span>
                    {p.rejection_reason && (
                      <p className="mt-1 max-w-[160px] truncate text-[10px] text-rose-600" title={p.rejection_reason}>
                        {p.rejection_reason}
                      </p>
                    )}
                  </td>
                  <td className="p-3.5">
                    <select
                      value={p.agent_id || ""}
                      onChange={(e) => handleAssignAgent(p.id, e.target.value)}
                      className="input-premium !py-1 text-[11px] w-40"
                    >
                      <option value="">Direct Owner (No Agent)</option>
                      {agents.map((ag) => (
                        <option key={ag.agent_id} value={ag.agent_id}>
                          {ag.agent_name} ({ag.agent_code})
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="p-3.5 text-right">
                    <div className="inline-flex flex-wrap justify-end gap-1">
                      {p.status !== "published" && p.status !== "verified" && (
                        <button
                          type="button"
                          onClick={() => handleModerate(p.id, "approve")}
                          className="rounded-lg bg-emerald-50 px-2 py-1 font-bold text-emerald-700 hover:bg-emerald-100"
                        >
                          Approve
                        </button>
                      )}
                      {p.status !== "rejected" && (
                        <button
                          type="button"
                          onClick={() => handleModerate(p.id, "reject")}
                          className="rounded-lg bg-rose-50 px-2 py-1 font-bold text-rose-700 hover:bg-rose-100"
                        >
                          Reject
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleModerate(p.id, "request_corrections")}
                        className="rounded-lg bg-amber-50 px-2 py-1 font-bold text-amber-700 hover:bg-amber-100"
                      >
                        Corrections
                      </button>
                      <button
                        type="button"
                        onClick={() => handleModerate(p.id, "suspend")}
                        className="rounded-lg bg-slate-100 px-2 py-1 font-bold text-slate-700 hover:bg-slate-200"
                        title="Suspend Listing"
                      >
                        <ShieldAlert className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* POSTER / AGENT PROFILE & PROPERTY HISTORY MODAL */}
      {selectedPoster && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-sm">
          <div className="max-h-[85vh] w-full max-w-3xl overflow-y-auto rounded-2xl bg-white p-6 shadow-2xl">
            <div className="flex items-start justify-between gap-4 border-b pb-4">
              {posterLoading || selectedPoster.loading ? (
                <p className="text-sm font-bold text-slate-500">Loading poster profile...</p>
              ) : (
                <div>
                  <div className="flex items-center gap-2">
                    <h3 className="text-lg font-extrabold text-slate-900">{selectedPoster.poster?.name}</h3>
                    <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-[10px] font-extrabold uppercase text-indigo-800">
                      {selectedPoster.poster?.role_display}
                    </span>
                  </div>
                  <p className="mt-1 font-mono text-xs font-bold text-blue-700">
                    Mobile: {selectedPoster.poster?.mobile_number || "Not set"}
                    {selectedPoster.poster?.agent_code ? ` • Agent ID: ${selectedPoster.poster.agent_code}` : ""}
                  </p>
                </div>
              )}
              <button
                type="button"
                onClick={() => setSelectedPoster(null)}
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {!posterLoading && !selectedPoster.loading && (
              <div className="mt-4 space-y-3">
                <p className="text-xs font-extrabold uppercase text-slate-500">
                  Property Posting History ({selectedPoster.properties?.length || 0})
                </p>
                {selectedPoster.properties?.length === 0 ? (
                  <p className="text-xs text-slate-500">No properties posted yet.</p>
                ) : (
                  selectedPoster.properties.map((p: any) => (
                    <div
                      key={p.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-3 text-xs"
                    >
                      <div className="flex items-center gap-3">
                        <img
                          src={resolveImageUrl(p.primary_image)}
                          alt={p.title}
                          className="h-12 w-16 rounded-lg object-cover border"
                        />
                        <div>
                          <Link href={`/property/${p.slug}`} className="font-bold text-slate-900 hover:text-blue-600">
                            {p.title}
                          </Link>
                          <p className="font-mono text-[10px] text-slate-500">
                            {p.property_code} • {p.locality}, Bengaluru • {p.price_display}
                          </p>
                        </div>
                      </div>
                      <span className="rounded-full bg-blue-50 px-2.5 py-0.5 font-bold capitalize text-blue-700">
                        {p.status?.replace(/_/g, " ")}
                      </span>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
