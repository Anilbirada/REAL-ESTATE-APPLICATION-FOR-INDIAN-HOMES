"use client";

import React from "react";
import Link from "next/link";
import { ShieldCheck, Building2, CheckCircle2, Sparkles } from "lucide-react";
import { useSiteConfig } from "@/context/SiteConfigContext";

interface AuthShellProps {
  badge?: string;
  children: React.ReactNode;
}

export default function AuthShell({ badge = "OTP Secured", children }: AuthShellProps) {
  const { config } = useSiteConfig();

  return (
    <div className="min-h-screen bg-white text-slate-900">
      <div className="mx-auto flex min-h-screen max-w-6xl flex-col justify-center px-4 py-10 sm:px-6 lg:px-8">
        <div className="grid overflow-hidden rounded-3xl border border-slate-200/90 bg-white shadow-[0_24px_70px_-20px_rgba(30,58,138,0.18)] lg:grid-cols-12">
          {/* Left Premium Brand Panel */}
          <div className="relative flex flex-col justify-between bg-gradient-to-br from-[#0f256e] via-[#1d4ed8] to-[#1e3a8a] p-8 text-white sm:p-10 lg:col-span-5">
            <div
              className="pointer-events-none absolute inset-0 opacity-20"
              style={{
                backgroundImage:
                  "radial-gradient(circle at 20% 20%, #f59e0b 0%, transparent 45%), radial-gradient(circle at 85% 80%, #60a5fa 0%, transparent 45%)",
              }}
            />
            <div className="relative z-10">
              <Link
                href="/"
                className="inline-flex items-center rounded-2xl bg-white px-4 py-2 shadow-md transition hover:scale-[1.01]"
              >
                <img src="/logo.png" alt={config.brand_name} className="h-10 w-auto" />
              </Link>

              <div className="mt-8 inline-flex items-center gap-1.5 rounded-full border border-amber-300/40 bg-amber-400/15 px-3 py-1 text-xs font-bold tracking-wide text-amber-200">
                <Sparkles className="h-3.5 w-3.5" /> Passwordless Mobile Authentication
              </div>

              <h2 className="mt-4 text-3xl font-extrabold leading-tight tracking-tight text-white">
                Bengaluru&apos;s Trusted Real Estate Marketplace
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-blue-100">
                Sign in effortlessly with your Indian mobile number and a 6-digit SMS OTP. Zero passwords to remember, bank-grade session security.
              </p>

              <ul className="mt-7 space-y-3 text-sm text-blue-50">
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
                  <span>Post properties for free &amp; manage listings in real time</span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
                  <span>Save favourites, compare homes &amp; schedule site visits</span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" />
                  <span>RERA-ready verified listings across 100+ Bengaluru localities</span>
                </li>
              </ul>
            </div>

            <div className="relative z-10 mt-8 flex items-center justify-between border-t border-white/15 pt-5 text-xs text-blue-100/90">
              <span className="inline-flex items-center gap-1.5 font-semibold">
                <Building2 className="h-4 w-4 text-amber-300" /> {config.brand_name}
              </span>
              <span className="inline-flex items-center gap-1 font-semibold text-amber-200">
                <ShieldCheck className="h-4 w-4" /> RSR OTP Engine
              </span>
            </div>
          </div>

          {/* Right Form Panel */}
          <div className="flex flex-col justify-center bg-white p-6 sm:p-10 lg:col-span-7">
            <div className="mx-auto w-full max-w-md">
              <div className="mb-6 flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-bold text-blue-800">
                  <ShieldCheck className="h-3.5 w-3.5 text-amber-600" /> {badge}
                </span>
                <Link
                  href="/"
                  className="text-xs font-semibold text-slate-500 transition hover:text-blue-700"
                >
                  Back to Home
                </Link>
              </div>
              {children}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
