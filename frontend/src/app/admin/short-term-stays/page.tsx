"use client";

import React from "react";
import Link from "next/link";
import { useAuth } from "@/context/AuthContext";
import ShortTermStayAdminTab from "@/components/dashboard/ShortTermStayAdminTab";

export default function AdminShortTermStaysPage() {
  const { user, loading: authLoading } = useAuth();
  const isAdmin = ["super_admin", "admin"].includes(user?.role || "");

  if (authLoading) return <div className="p-16 text-center text-sm text-slate-500">Loading admin panel...</div>;

  if (!user || !isAdmin) {
    return (
      <div className="mx-auto max-w-xl px-4 py-20 text-center space-y-4">
        <h1 className="text-2xl font-extrabold text-rose-700">Admin Authorization Required</h1>
        <p className="text-sm text-[var(--color-text-muted)]">
          Only authorized Administrators and Super Admins can access Short-Term Stay Management.
        </p>
        <Link href="/login?next=/admin/short-term-stays" className="btn-gradient-primary">
          Admin Login
        </Link>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-10">
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        <ShortTermStayAdminTab />
      </div>
    </div>
  );
}
