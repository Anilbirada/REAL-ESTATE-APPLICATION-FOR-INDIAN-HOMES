"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  BarChart3, Building2, Users, CalendarCheck, CreditCard, KeyRound, FileText, Heart, Bell, Shield, MapPin, Megaphone, Palette, Settings,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import ThemeSwitcher from "@/components/ThemeSwitcher";
import SiteSettingsTab from "@/components/dashboard/SiteSettingsTab";
import AdminAnalyticsTab from "@/components/dashboard/AdminAnalyticsTab";
import CrmTab from "@/components/dashboard/CrmTab";
import PropertyManagementTab from "@/components/dashboard/PropertyManagementTab";
import LocationManagementTab from "@/components/dashboard/LocationManagementTab";
import AdvertisementsTab from "@/components/dashboard/AdvertisementsTab";
import {
  SiteVisitsTab,
  BookingsFinanceTab,
  RentalsTab,
  DocumentsTab,
  WishlistTab,
  NotificationsTab,
  AdminUsersTab,
} from "@/components/dashboard/OperationsTabs";

function DashboardInner() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const requestedTab = searchParams.get("tab");

  const role = user?.role || "buyer";
  const isStaff = ["super_admin", "admin", "property_manager", "sales_manager"].includes(role);
  const isAdmin = ["super_admin", "admin"].includes(role);
  const hasCrm = ["super_admin", "admin", "sales_manager", "agent"].includes(role);
  const canManageListings = true; // Anyone can post & manage their own free properties
  const canManageAds = ["super_admin", "admin", "advertiser"].includes(role);

  const tabs = isStaff || hasCrm || canManageAds
    ? [
        ...(isStaff ? [{ id: "analytics", label: "Analytics Overview", icon: BarChart3 }] : []),
        { id: "properties", label: "My Properties", icon: Building2 },
        ...(hasCrm ? [{ id: "crm", label: "Real Estate CRM", icon: Users }] : []),
        { id: "visits", label: "Site Visits", icon: CalendarCheck },
        { id: "bookings", label: "Bookings & Finance", icon: CreditCard },
        { id: "rentals", label: "Rental Management", icon: KeyRound },
        { id: "documents", label: "Documents Vault", icon: FileText },
        { id: "wishlist", label: "My Wishlist", icon: Heart },
        { id: "notifications", label: "Notifications", icon: Bell },
        ...(canManageAds ? [{ id: "ads", label: "Advertisements", icon: Megaphone }] : []),
        ...(isAdmin ? [{ id: "locations", label: "Location Management", icon: MapPin }] : []),
        ...(isAdmin ? [{ id: "users", label: "Users & Audit", icon: Shield }] : []),
        ...(isAdmin ? [{ id: "site_settings", label: "Website Settings", icon: Settings }] : []),
        { id: "profile", label: "My Profile", icon: Users },
        { id: "theme", label: "Account Settings", icon: Palette },
      ]
    : [
        { id: "properties", label: "My Properties", icon: Building2 },
        { id: "wishlist", label: "My Wishlist", icon: Heart },
        { id: "visits", label: "My Enquiries", icon: CalendarCheck },
        { id: "notifications", label: "Notifications", icon: Bell },
        { id: "profile", label: "My Profile", icon: Users },
        { id: "theme", label: "Account Settings", icon: Palette },
      ];

  const [activeTab, setActiveTab] = useState<string>(requestedTab || (isStaff ? "analytics" : canManageListings ? "properties" : "wishlist"));

  useEffect(() => {
    if (!loading && !user) {
      router.push("/login");
    }
  }, [loading, user, router]);

  useEffect(() => {
    if (requestedTab && tabs.some((t) => t.id === requestedTab)) {
      setActiveTab(requestedTab);
    } else if (user && !tabs.some((t) => t.id === activeTab)) {
      setActiveTab(tabs[0]?.id || "wishlist");
    }
  }, [requestedTab, user]);

  if (loading || !user) {
    return <div className="p-16 text-center text-sm text-slate-500">Loading your INDIAN HOMES workspace...</div>;
  }

  return (
    <div className="min-h-screen bg-slate-50/70 pb-16">
      <div className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8 flex flex-wrap items-center justify-between gap-4">
          <div>
            <span className="inline-flex rounded-full bg-gradient-to-r from-blue-600 to-purple-600 px-3 py-0.5 text-[11px] font-bold uppercase text-white">
              {user.role_display} Workspace
            </span>
            <h1 className="mt-1.5 text-2xl font-extrabold text-slate-900">Welcome back, {user.full_name}</h1>
          </div>
          <p className="text-xs font-medium text-slate-500">{user.email}</p>
        </div>
      </div>

      <div className="mx-auto mt-8 max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Sidebar */}
          <aside className="lg:col-span-3">
            <div className="card-premium p-3 space-y-1">
              {tabs.map((tab) => {
                const active = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    onClick={() => setActiveTab(tab.id)}
                    className={`flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-semibold transition ${
                      active
                        ? "btn-gradient-primary !justify-start"
                        : "text-[var(--color-text-muted)] hover:bg-[var(--color-surface)] hover:text-[var(--color-text)]"
                    }`}
                  >
                    <tab.icon className="h-4 w-4" />
                    {tab.label}
                  </button>
                );
              })}
            </div>
          </aside>

          {/* Main Content */}
          <section className="lg:col-span-9">
            {activeTab === "analytics" && <AdminAnalyticsTab />}
            {activeTab === "properties" && <PropertyManagementTab />}
            {activeTab === "crm" && <CrmTab />}
            {activeTab === "visits" && <SiteVisitsTab />}
            {activeTab === "bookings" && <BookingsFinanceTab />}
            {activeTab === "rentals" && <RentalsTab />}
            {activeTab === "documents" && <DocumentsTab />}
            {activeTab === "wishlist" && <WishlistTab />}
            {activeTab === "notifications" && <NotificationsTab />}
            {activeTab === "ads" && <AdvertisementsTab />}
            {activeTab === "locations" && <LocationManagementTab />}
            {activeTab === "users" && <AdminUsersTab />}
            {activeTab === "site_settings" && isAdmin && <SiteSettingsTab />}
            {activeTab === "profile" && (
              <div className="card-premium p-6 space-y-4">
                <h2 className="text-xl font-extrabold text-[var(--color-text)]">My Profile</h2>
                <div className="grid gap-4 sm:grid-cols-2 text-sm">
                  <div className="rounded-xl border p-4" style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}>
                    <p className="text-xs font-bold uppercase text-[var(--color-text-muted)]">Full Name</p>
                    <p className="mt-1 font-bold">{user.full_name}</p>
                  </div>
                  <div className="rounded-xl border p-4" style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}>
                    <p className="text-xs font-bold uppercase text-[var(--color-text-muted)]">Account Role</p>
                    <p className="mt-1 font-bold">{user.role_display}</p>
                  </div>
                  <div className="rounded-xl border p-4" style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}>
                    <p className="text-xs font-bold uppercase text-[var(--color-text-muted)]">Email Address</p>
                    <p className="mt-1 font-bold">{user.email}</p>
                  </div>
                  <div className="rounded-xl border p-4" style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}>
                    <p className="text-xs font-bold uppercase text-[var(--color-text-muted)]">Mobile Number</p>
                    <p className="mt-1 font-bold">{user.phone || "Not provided"}</p>
                  </div>
                </div>
              </div>
            )}
            {activeTab === "theme" && (
              <div className="card-premium p-6 space-y-5">
                <div>
                  <h2 className="text-xl font-extrabold text-[var(--color-text)]">Account Settings &amp; Theme</h2>
                  <p className="mt-1 text-sm text-[var(--color-text-muted)]">
                    Switch between the four official INDIAN HOMES themes. Changes apply immediately across all public pages, property listings, forms, and dashboards.
                  </p>
                </div>
                <ThemeSwitcher variant="panel" />
              </div>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  return (
    <Suspense fallback={<div className="p-16 text-center text-sm text-slate-500">Loading dashboard...</div>}>
      <DashboardInner />
    </Suspense>
  );
}
