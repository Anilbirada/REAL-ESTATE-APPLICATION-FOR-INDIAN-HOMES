"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  BarChart3, Building2, Users, CalendarCheck, CreditCard, KeyRound, FileText, Heart, Bell, Shield, MapPin, Megaphone, Palette, Settings, Sparkles, BedDouble, Bookmark, ShieldCheck,
} from "lucide-react";
import dynamic from "next/dynamic";
import { useAuth } from "@/context/AuthContext";

const TabLoader = () => <div className="h-64 animate-pulse rounded-2xl bg-slate-200/70" />;

const ThemeSwitcher = dynamic(() => import("@/components/ThemeSwitcher"), { loading: TabLoader });
const SiteSettingsTab = dynamic(() => import("@/components/dashboard/SiteSettingsTab"), { loading: TabLoader });
const ProfileSecurityTab = dynamic(() => import("@/components/dashboard/ProfileSecurityTab"), { loading: TabLoader });
const AdminAnalyticsTab = dynamic(() => import("@/components/dashboard/AdminAnalyticsTab"), { loading: TabLoader });
const CrmTab = dynamic(() => import("@/components/dashboard/CrmTab"), { loading: TabLoader });
const PropertyManagementTab = dynamic(() => import("@/components/dashboard/PropertyManagementTab"), { loading: TabLoader });
const PropertyPostingManagementTab = dynamic(() => import("@/components/dashboard/PropertyPostingManagementTab"), { loading: TabLoader });
const LocationManagementTab = dynamic(() => import("@/components/dashboard/LocationManagementTab"), { loading: TabLoader });
const AdvertisementsTab = dynamic(() => import("@/components/dashboard/AdvertisementsTab"), { loading: TabLoader });
const ShortTermStayAdminTab = dynamic(() => import("@/components/dashboard/ShortTermStayAdminTab"), { loading: TabLoader });
const PromoCampaignsTab = dynamic(() => import("@/components/dashboard/PromoCampaignsTab"), { loading: TabLoader });
const SavedSearchesTab = dynamic(() => import("@/components/dashboard/EnterpriseUserTabs").then((m) => m.SavedSearchesTab), { loading: TabLoader });
const VerificationTab = dynamic(() => import("@/components/dashboard/EnterpriseUserTabs").then((m) => m.VerificationTab), { loading: TabLoader });
const SiteVisitsTab = dynamic(() => import("@/components/dashboard/OperationsTabs").then((m) => m.SiteVisitsTab), { loading: TabLoader });
const BookingsFinanceTab = dynamic(() => import("@/components/dashboard/OperationsTabs").then((m) => m.BookingsFinanceTab), { loading: TabLoader });
const RentalsTab = dynamic(() => import("@/components/dashboard/OperationsTabs").then((m) => m.RentalsTab), { loading: TabLoader });
const DocumentsTab = dynamic(() => import("@/components/dashboard/OperationsTabs").then((m) => m.DocumentsTab), { loading: TabLoader });
const WishlistTab = dynamic(() => import("@/components/dashboard/OperationsTabs").then((m) => m.WishlistTab), { loading: TabLoader });
const NotificationsTab = dynamic(() => import("@/components/dashboard/OperationsTabs").then((m) => m.NotificationsTab), { loading: TabLoader });
const AdminUsersTab = dynamic(() => import("@/components/dashboard/OperationsTabs").then((m) => m.AdminUsersTab), { loading: TabLoader });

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
        ...(isAdmin ? [{ id: "posting_mgmt", label: "Property Posting Mgmt", icon: Building2 }] : []),
        ...(isAdmin ? [{ id: "short_term_stays", label: "Short-Term Stays Mgmt", icon: BedDouble }] : []),
        ...(isAdmin ? [{ id: "promo_popups", label: "Promotional Popups", icon: Sparkles }] : []),
        { id: "properties", label: "My Properties", icon: Building2 },
        { id: "saved_searches", label: "Saved Searches", icon: Bookmark },
        { id: "verifications", label: "Verifications", icon: ShieldCheck },
        ...(hasCrm ? [{ id: "crm", label: "Real Estate CRM", icon: Users }] : []),
        { id: "visits", label: "Site Visits", icon: CalendarCheck },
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
        { id: "saved_searches", label: "Saved Searches", icon: Bookmark },
        { id: "verifications", label: "Verifications", icon: ShieldCheck },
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
          <p className="text-xs font-medium text-slate-500">{user.phone || user.email || ""}</p>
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
            {activeTab === "posting_mgmt" && isAdmin && <PropertyPostingManagementTab />}
            {activeTab === "short_term_stays" && isAdmin && <ShortTermStayAdminTab />}
            {activeTab === "promo_popups" && isAdmin && <PromoCampaignsTab />}
            {activeTab === "properties" && <PropertyManagementTab />}
            {activeTab === "saved_searches" && <SavedSearchesTab />}
            {activeTab === "verifications" && <VerificationTab isAdmin={isAdmin} />}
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
            {activeTab === "profile" && <ProfileSecurityTab />}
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
