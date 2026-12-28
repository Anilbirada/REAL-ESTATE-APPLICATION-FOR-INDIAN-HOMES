"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, XCircle, ShieldCheck, ArrowRight, Globe2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";

const WORKFLOW_STEPS = [
  "Property owners register free, subject to published terms.",
  "Owners add their Bengaluru properties with photos & details.",
  "Indian Homes verifies ownership & property documents securely.",
  "Verified tenants discover & apply with 0% brokerage.",
  "Property owners directly review and approve their tenants.",
  "Rental agreements are drafted with versioned owner review.",
  "Owners & tenants complete remote signing & Karnataka legal formalities.",
  "Indian Homes manages local operations under the accepted service plan.",
  "All service fees & taxes are disclosed upfront — zero hidden charges.",
  "Owners monitor rent, inspections & maintenance remotely from anywhere.",
];

export default function HowItWorksPricingPage() {
  const { t } = useLanguage();
  const [plans, setPlans] = useState<any[]>([]);
  const [pledge, setPledge] = useState("0% Property Brokerage – Transparent Property Management.");

  useEffect(() => {
    apiFetch("/property-management/plans")
      .then((res) => {
        setPlans(res?.plans || []);
        if (res?.zero_brokerage_pledge) setPledge(res.zero_brokerage_pledge);
      })
      .catch(() => {});
  }, []);

  return (
    <div className="min-h-screen bg-slate-50 pb-20">
      <section className="bg-gradient-to-br from-[#0B2245] via-[#133A6E] to-[#0D6E5B] py-14 text-white">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 text-center space-y-4">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-400/20 px-4 py-1 text-xs font-extrabold uppercase tracking-wider text-amber-300">
            <ShieldCheck className="h-4 w-4" /> {t("pages.howItWorks.badge")}
          </span>
          <h1 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold tracking-tight">
            {t("pages.howItWorks.title")}
          </h1>
          <p className="mx-auto max-w-2xl text-sm sm:text-base text-slate-100">
            {t("pages.howItWorks.subtitle")}
          </p>
          <div className="flex flex-wrap justify-center gap-3 pt-2">
            <Link href="/my-property-services" className="btn-gradient-emerald !px-5 !py-3 text-xs sm:text-sm font-extrabold">
              {t("pages.nri.dashboardTitle")} <ArrowRight className="h-4 w-4" />
            </Link>
            <Link href="/tenant-portal" className="rounded-xl border border-white/30 bg-white/10 px-5 py-3 text-xs sm:text-sm font-bold text-white hover:bg-white/20">
              {t("pages.tenantPortal.badge")}
            </Link>
          </div>
        </div>
      </section>

      <div className="mx-auto max-w-6xl px-4 sm:px-6 -mt-6 space-y-12">
        {/* 10 Transparent Steps */}
        <div className="rounded-3xl border border-slate-200 bg-white p-6 sm:p-8 shadow-lg">
          <h2 className="text-lg font-extrabold text-slate-900 mb-5 flex items-center gap-2">
            <Globe2 className="h-5 w-5 text-blue-600" /> 10-Step Transparent Zero-Brokerage Journey
          </h2>
          <div className="grid gap-3 sm:grid-cols-2">
            {WORKFLOW_STEPS.map((step, i) => (
              <div key={i} className="flex items-start gap-3 rounded-2xl border border-slate-100 bg-slate-50 p-3.5 text-xs">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blue-600 text-[11px] font-extrabold text-white">
                  {i + 1}
                </span>
                <p className="font-semibold text-slate-800 pt-0.5">{step}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Live Admin-Configurable Management Service Plans */}
        <div className="space-y-4">
          <div className="text-center space-y-1">
            <h2 className="text-2xl font-extrabold text-slate-900">Transparent Property Management Plans</h2>
            <p className="text-xs text-slate-600">No hidden brokerage. No undisclosed tenant commission. Every fee and tax is disclosed upfront before owner acceptance.</p>
          </div>

          <div className="grid gap-5 lg:grid-cols-3">
            {plans.map((p) => (
              <div key={p.id} className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm flex flex-col justify-between space-y-5">
                <div className="space-y-3">
                  <span className="rounded-full bg-blue-50 px-3 py-0.5 text-[10px] font-extrabold uppercase text-blue-700">0% Brokerage</span>
                  <h3 className="text-lg font-extrabold text-slate-900">{p.name}</h3>
                  <p className="text-xs text-slate-500">{p.tagline}</p>
                  <div className="rounded-2xl bg-slate-50 p-4 border border-slate-100">
                    <p className="text-2xl font-extrabold text-slate-900">
                      ₹{Math.round(p.monthly_fee_inr).toLocaleString("en-IN")}
                      <span className="text-xs font-semibold text-slate-500"> /month + {p.gst_pct}% GST</span>
                    </p>
                    <p className="text-[11px] font-bold text-blue-700 mt-1">
                      Total incl. GST: ₹{Math.round(p.monthly_total_with_gst_inr).toLocaleString("en-IN")}/mo
                      {p.onboarding_fee_inr > 0 ? ` • One-time Onboarding: ₹${Math.round(p.onboarding_fee_inr).toLocaleString("en-IN")}` : " • ₹0 Onboarding Fee"}
                    </p>
                  </div>

                  <div className="space-y-1.5 text-xs">
                    <p className="font-extrabold text-emerald-700">What&apos;s Included:</p>
                    {(p.inclusions || []).map((inc: string, i: number) => (
                      <p key={i} className="flex items-start gap-1.5 text-slate-700">
                        <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600 mt-0.5" /> {inc}
                      </p>
                    ))}
                  </div>

                  {(p.exclusions || []).length > 0 && (
                    <div className="space-y-1 text-[11px] text-slate-500 pt-2 border-t border-slate-100">
                      <p className="font-bold text-slate-600">Exclusions / At Actuals:</p>
                      {(p.exclusions || []).map((exc: string, i: number) => (
                        <p key={i} className="flex items-start gap-1.5">
                          <XCircle className="h-3.5 w-3.5 shrink-0 text-slate-400 mt-0.5" /> {exc}
                        </p>
                      ))}
                    </div>
                  )}
                </div>

                <Link href="/my-property-services" className="w-full text-center rounded-xl bg-blue-600 py-2.5 text-xs font-extrabold text-white hover:bg-blue-700">
                  Review &amp; Activate in Owner Dashboard
                </Link>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
