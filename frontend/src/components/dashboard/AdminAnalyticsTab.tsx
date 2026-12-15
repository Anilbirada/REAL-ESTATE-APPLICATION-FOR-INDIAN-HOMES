"use client";

import React, { useEffect, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, AreaChart, Area, CartesianGrid,
} from "recharts";
import { Building2, Users, IndianRupee, Compass, FileCheck, TrendingUp, AlertTriangle } from "lucide-react";
import { apiFetch, formatINR } from "@/lib/api";

const COLORS = ["#2563EB", "#10B981", "#7C3AED", "#F97316", "#EC4899", "#06B6D4"];

export default function AdminAnalyticsTab() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch("/admin/dashboard", { auth: true })
      .then(setData)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="h-72 animate-pulse rounded-2xl bg-slate-100" />;
  if (!data) return <div className="card-premium p-8 text-sm text-slate-600">Unable to load Bengaluru analytics.</div>;

  const k = data.kpis;
  const c = data.charts;

  const kpiCards = [
    { label: "Total Bengaluru Properties", value: k.total_properties, sub: `${k.demo_properties} DEMO • ${k.live_properties} Live (${k.verified_properties} Verified)`, icon: Building2, color: "text-blue-600 bg-blue-50" },
    { label: "Buy vs Rent Split", value: `${k.for_sale_properties} / ${k.for_rent_properties}`, sub: `${k.residential_properties} Residential • ${k.commercial_properties} Commercial`, icon: TrendingUp, color: "text-purple-600 bg-purple-50" },
    { label: "Active Bengaluru Localities", value: k.active_localities, sub: `5 Regions • Pending Approval: ${k.pending_properties}`, icon: Compass, color: "text-cyan-600 bg-cyan-50" },
    { label: "Total Revenue (INR)", value: formatINR(k.total_revenue_inr), sub: `Pending: ${formatINR(k.pending_payments_inr)}`, icon: IndianRupee, color: "text-emerald-600 bg-emerald-50" },
    { label: "Customers & Agents", value: k.total_customers, sub: `${k.total_buyers} Buyers • ${k.total_sellers} Owners • ${k.total_agents} Agents`, icon: Users, color: "text-orange-600 bg-orange-50" },
    { label: "Sold / Rented / Visits", value: `${k.sold_properties} / ${k.rented_properties} / ${k.total_site_visits}`, sub: `${k.completed_site_visits} Completed Visits • ${k.active_rentals} Active Rentals`, icon: FileCheck, color: "text-indigo-600 bg-indigo-50" },
  ];

  const regionBadges = [
    { name: "North Bengaluru", count: k.north_bengaluru, cls: "border-blue-200 bg-blue-50 text-blue-800" },
    { name: "South Bengaluru", count: k.south_bengaluru, cls: "border-emerald-200 bg-emerald-50 text-emerald-800" },
    { name: "East Bengaluru", count: k.east_bengaluru, cls: "border-purple-200 bg-purple-50 text-purple-800" },
    { name: "West Bengaluru", count: k.west_bengaluru, cls: "border-orange-200 bg-orange-50 text-orange-800" },
    { name: "Central Bengaluru", count: k.central_bengaluru, cls: "border-rose-200 bg-rose-50 text-rose-800" },
  ];

  return (
    <div className="space-y-6">
      {/* DEMO vs Live Separation Banner */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-amber-200 bg-amber-50/90 px-4 py-3 text-xs font-semibold text-amber-900">
        <span className="inline-flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 text-amber-600" />
          Analytics Transparency: Currently tracking <strong>{k.demo_properties} DEMO listings</strong> and <strong>{k.live_properties} Live listings</strong> ({k.verified_properties} verified) in Bengaluru, Karnataka.
        </span>
      </div>

      {/* 5 Bengaluru Regions Quick Strip */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {regionBadges.map((rb) => (
          <div key={rb.name} className={`rounded-2xl border p-4 ${rb.cls}`}>
            <p className="text-[11px] font-bold uppercase tracking-wide">{rb.name}</p>
            <p className="mt-1 text-2xl font-extrabold">{rb.count}</p>
          </div>
        ))}
      </div>

      {/* KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {kpiCards.map((card) => (
          <div key={card.label} className="card-premium p-5 flex items-start justify-between">
            <div>
              <p className="text-xs font-bold uppercase tracking-wider text-slate-500">{card.label}</p>
              <p className="mt-2 text-2xl font-extrabold text-slate-900">{card.value}</p>
              <p className="mt-1 text-xs font-medium text-slate-500">{card.sub}</p>
            </div>
            <div className={`flex h-11 w-11 items-center justify-center rounded-xl ${card.color}`}>
              <card.icon className="h-5 w-5" />
            </div>
          </div>
        ))}
      </div>

      {/* Charts Row 1: Properties by Region & Buy vs Rent */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card-premium p-5">
          <h3 className="text-base font-bold text-slate-900">1. Properties by Bengaluru Region</h3>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={c.properties_by_region}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="region" tick={{ fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#2563EB" radius={[6, 6, 0, 0]} name="Properties" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-premium p-5">
          <h3 className="text-base font-bold text-slate-900">2. Properties by Locality (Top 15)</h3>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={c.properties_by_locality}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="locality" tick={{ fontSize: 9 }} angle={-25} textAnchor="end" height={55} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#7C3AED" radius={[6, 6, 0, 0]} name="Listings" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 2: Monthly Registrations & Average Price by Locality */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card-premium p-5">
          <h3 className="text-base font-bold text-slate-900">3. Monthly Property Registrations</h3>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={c.monthly_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Area type="monotone" dataKey="properties" stroke="#2563EB" fill="#DBEAFE" name="Properties" />
                <Area type="monotone" dataKey="enquiries" stroke="#10B981" fill="#D1FAE5" name="Enquiries" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-premium p-5">
          <h3 className="text-base font-bold text-slate-900">4. Average Listed Buy Price by Locality (₹ Lakhs)</h3>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={c.avg_price_by_locality}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="locality" tick={{ fontSize: 9 }} angle={-25} textAnchor="end" height={55} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="avg_price_lakhs" fill="#06B6D4" radius={[6, 6, 0, 0]} name="Avg Price (₹ Lakhs)" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Charts Row 3: Buy vs Rent & Property Category */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card-premium p-5">
          <h3 className="text-base font-bold text-slate-900">5. Buy vs Rent Distribution</h3>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={c.buy_vs_rent} dataKey="count" nameKey="type" cx="50%" cy="50%" outerRadius={85} label>
                  {c.buy_vs_rent.map((_: any, i: number) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-premium p-5">
          <h3 className="text-base font-bold text-slate-900">6. Property Category Distribution</h3>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={c.properties_by_category} dataKey="count" nameKey="category" cx="50%" cy="50%" outerRadius={85} label>
                  {c.properties_by_category.map((_: any, i: number) => (
                    <Cell key={i} fill={COLORS[(i + 2) % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
