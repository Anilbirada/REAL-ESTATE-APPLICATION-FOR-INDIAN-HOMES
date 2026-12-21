"use client";

import React from "react";
import Link from "next/link";
import { LifeBuoy, ShieldCheck, Smartphone } from "lucide-react";
import AuthShell from "@/components/auth/AuthShell";

export default function AccountAccessHelpPage() {
  return (
    <AuthShell badge="Passwordless Access">
      <div className="space-y-6">
        <div>
          <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">
            No Password Needed
          </h1>
          <p className="mt-2 text-base text-slate-600">
            Indian Homes Properties now uses secure mobile OTP-only login. You no longer need a password to access your account.
          </p>
        </div>

        <div className="rounded-2xl border border-blue-100 bg-blue-50/70 p-5 space-y-3">
          <div className="flex items-center gap-2 text-sm font-bold text-blue-900">
            <ShieldCheck className="h-5 w-5 text-amber-600" /> Sign in with your mobile number
          </div>
          <p className="text-sm text-slate-700">
            Enter your registered +91 mobile number and verify the 6-digit SMS OTP to access your dashboard, properties, and saved homes.
          </p>
          <Link
            href="/login"
            className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#1e3a8a] via-[#1d4ed8] to-[#b45309] px-5 text-sm font-extrabold text-white shadow-md transition hover:brightness-110"
          >
            <Smartphone className="h-4 w-4" /> Go to Mobile OTP Login
          </Link>
        </div>

        <div className="rounded-2xl border border-amber-200 bg-amber-50/60 p-5 space-y-2.5">
          <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
            <LifeBuoy className="h-5 w-5 text-amber-600" /> Lost access to your registered mobile number?
          </div>
          <p className="text-sm text-slate-700">
            If your account was created previously without a verified mobile number, or you no longer have access to your old SIM, our support team can verify your identity and bind your new mobile number securely.
          </p>
          <Link
            href="/contact"
            className="inline-flex text-sm font-extrabold text-blue-700 underline hover:text-blue-900"
          >
            Contact Support for Verified Recovery →
          </Link>
        </div>
      </div>
    </AuthShell>
  );
}
