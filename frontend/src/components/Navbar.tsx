"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  Bell, Heart, Menu, X, PlusCircle, LayoutDashboard, LogOut, UserCircle2, ChevronDown,
  Globe2, Sparkles, TrendingUp, Building2,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/context/ThemeContext";
import { useSiteConfig } from "@/context/SiteConfigContext";
import { useLanguage, AppLang } from "@/context/LanguageContext";
import LanguageSwitcher from "@/components/LanguageSwitcher";

const PRIMARY_NAV_LINKS = [
  { href: "/", i18nKey: "common.nav.home", key: "home" },
  { href: "/properties?listing_type=buy", i18nKey: "common.nav.buy", key: "buy" },
  { href: "/properties?is_resale=true", i18nKey: "common.nav.sale", key: "sale" },
  { href: "/properties?listing_type=rent", i18nKey: "common.nav.rent", key: "rent" },
  { href: "/properties?property_group=commercial", i18nKey: "common.nav.commercial", key: "commercial" },
  { href: "/nri-property-management", i18nKey: "common.nav.nriMgmt", key: "nri" },
  { href: "/short-term-stays", i18nKey: "common.nav.shortTermStay", key: "sts" },
  { href: "/properties?company_managed=true", i18nKey: "common.nav.managedByUs", key: "managed" },
];

const UTILITY_LINKS = [
  { href: "/nri-property-management", i18nKey: "common.nav.nriMgmt" },
  { href: "/projects", i18nKey: "common.nav.projects" },
  { href: "/insights", i18nKey: "common.nav.priceInsights" },
  { href: "/about", i18nKey: "common.nav.aboutUs" },
  { href: "/contact", i18nKey: "common.nav.contactUs" },
];

function useActiveNavChecker() {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const activeListing = searchParams.get("listing_type") || "";
  const activeGroup = searchParams.get("property_group") || "";
  const activeCompanyManaged = searchParams.get("company_managed") === "true";
  const activeResale = searchParams.get("is_resale") === "true";

  return (href: string) => {
    const [basePath, queryStr] = href.split("?");
    if (basePath === "/") return pathname === "/";
    if (pathname !== basePath) return false;
    if (!queryStr) return true;
    const targetParams = new URLSearchParams(queryStr);
    const targetListing = targetParams.get("listing_type");
    const targetGroup = targetParams.get("property_group");
    const targetCompanyManaged = targetParams.get("company_managed") === "true";
    const targetResale = targetParams.get("is_resale") === "true";
    if (targetCompanyManaged) return activeCompanyManaged;
    if (targetResale) return activeResale;
    if (targetGroup === "commercial") return activeGroup === "commercial";
    if (targetListing) {
      return (
        activeListing === targetListing &&
        activeGroup !== "commercial" &&
        !activeCompanyManaged &&
        !activeResale
      );
    }
    return false;
  };
}

function DesktopPrimaryNav() {
  const isLinkActive = useActiveNavChecker();
  const { t } = useLanguage();
  return (
    <nav
      className="hidden lg:flex min-w-0 flex-1 items-center gap-0.5 xl:gap-1 overflow-x-auto px-1"
      style={{ scrollbarWidth: "none" }}
      aria-label="Main Navigation"
    >
      {PRIMARY_NAV_LINKS.map((link) => {
        const active = isLinkActive(link.href);
        return (
          <Link
            key={link.key}
            href={link.href}
            aria-current={active ? "page" : undefined}
            className={`relative shrink-0 rounded-xl px-2 py-2 text-xs font-extrabold whitespace-nowrap transition-all duration-150 ${
              active
                ? "shadow-sm ring-1 ring-[var(--color-accent)]"
                : "hover:opacity-85"
            }`}
            style={{
              backgroundColor: active ? "var(--color-nav-chip-bg)" : "transparent",
              color: active ? "var(--color-accent)" : "var(--color-nav-text)",
            }}
          >
            {t(link.i18nKey)}
            {active && (
              <span
                className="absolute bottom-0.5 left-2.5 right-2.5 h-0.5 rounded-full"
                style={{ backgroundColor: "var(--color-accent)" }}
              />
            )}
          </Link>
        );
      })}
    </nav>
  );
}

function MobileQuickNavStrip() {
  const isLinkActive = useActiveNavChecker();
  const { t } = useLanguage();
  return (
    <div
      className="flex lg:hidden items-center justify-start gap-1.5 overflow-x-auto border-t px-3 py-2"
      style={{
        scrollbarWidth: "none",
        borderColor: "var(--color-nav-border)",
        backgroundColor: "var(--color-nav-bg)",
      }}
      aria-label="Quick Mobile Navigation"
    >
      {PRIMARY_NAV_LINKS.map((link) => {
        const active = isLinkActive(link.href);
        return (
          <Link
            key={link.key}
            href={link.href}
            aria-current={active ? "page" : undefined}
            className={`shrink-0 rounded-full px-3 py-1.5 text-xs font-extrabold whitespace-nowrap transition ${
              active ? "ring-1 ring-[var(--color-accent)] shadow-sm" : "opacity-90"
            }`}
            style={{
              backgroundColor: active ? "var(--color-accent)" : "var(--color-nav-chip-bg)",
              color: active ? "#ffffff" : "var(--color-nav-text)",
            }}
          >
            {t(link.i18nKey)}
          </Link>
        );
      })}
    </div>
  );
}

export default function Navbar() {
  const { user, wishlistIds, unreadNotifications, logout } = useAuth();
  const { theme } = useTheme();
  const { config } = useSiteConfig();
  const { lang, setLang, t } = useLanguage();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const router = useRouter();

  const isDarkNav = theme === "luxury-blue-gold" || theme === "dark-luxury";

  const handleLogout = async () => {
    await logout();
    setMenuOpen(false);
    setMobileOpen(false);
    router.push("/");
  };

  return (
    <header
      className="sticky top-0 z-50 w-full shadow-sm transition-colors duration-300"
      style={{
        backgroundColor: "var(--color-nav-bg)",
        borderBottom: "1px solid var(--color-nav-border)",
        color: "var(--color-nav-text)",
      }}
    >
      {/* TIER 1: Slim Enterprise Utility Bar (Desktop & Tablet) */}
      <div className="hidden md:block bg-gradient-to-r from-[#0B2245] via-[#153B75] to-[#0D5C8A] text-white text-[11px]">
        <div className="mx-auto flex w-full max-w-[1680px] items-center justify-between gap-4 px-4 py-1.5 sm:px-6 lg:px-8">
          <div className="flex items-center gap-2 font-semibold tracking-wide truncate">
            <Sparkles className="h-3.5 w-3.5 shrink-0 text-amber-300" />
            <span className="truncate">
              {t("common.brandTagline")}
            </span>
          </div>
          <div className="flex shrink-0 items-center gap-4">
            {UTILITY_LINKS.map((u) => (
              <Link
                key={u.href}
                href={u.href}
                className="font-bold text-slate-100/90 hover:text-amber-300 transition whitespace-nowrap"
              >
                {t(u.i18nKey)}
              </Link>
            ))}
            <div className="border-l border-white/20 pl-3">
              <LanguageSwitcher variant="dropdown" />
            </div>
          </div>
        </div>
      </div>

      {/* TIER 2: Main Primary Navigation Bar (Zero Clipping) */}
      <div className="mx-auto flex w-full max-w-[1680px] items-center justify-between gap-3 px-3 py-2.5 sm:px-6 lg:px-8">
        {/* Brand Logo — Prominent, Crisp, Proportions Preserved */}
        <Link href="/" className="flex items-center gap-2.5 group shrink-0 pr-1 sm:pr-2" aria-label="Indian Homes Properties Home">
          <span
            className={`inline-flex items-center rounded-xl transition-all duration-200 ${
              isDarkNav ? "bg-white/95 px-3 py-1.5 shadow-sm" : ""
            }`}
          >
            <picture>
              <source srcSet="/logo-header.webp" type="image/webp" />
              <img
                src="/logo.png"
                alt={config.brand_name || "INDIAN HOMES PROPERTIES"}
                width={240}
                height={101}
                fetchPriority="high"
                decoding="async"
                className="h-10 sm:h-14 w-auto object-contain transition-transform duration-200 group-hover:scale-[1.02]"
              />
            </picture>
          </span>
        </Link>

        {/* Core Primary Nav Links (Desktop/Laptop/TV — Never Clipped) */}
        <Suspense fallback={<div className="hidden lg:flex h-9 w-96" />}>
          <DesktopPrimaryNav />
        </Suspense>

        {/* Right Primary Actions (Desktop) */}
        <div className="hidden shrink-0 items-center gap-2 lg:flex">
          <Link
            href="/dashboard?tab=wishlist"
            title="Wishlist"
            aria-label="Wishlist"
            className="relative rounded-xl border p-2 transition hover:opacity-80"
            style={{
              borderColor: "var(--color-nav-border)",
              backgroundColor: "var(--color-nav-chip-bg)",
              color: "var(--color-nav-text)",
            }}
          >
            <Heart className="h-4 w-4" />
            {wishlistIds.length > 0 && (
              <span className="absolute -right-1.5 -top-1.5 flex h-4 w-4 items-center justify-center rounded-full bg-rose-500 text-[10px] font-bold text-white">
                {wishlistIds.length}
              </span>
            )}
          </Link>

          {user && (
            <Link
              href="/dashboard?tab=notifications"
              title="Notifications"
              aria-label="Notifications"
              className="relative rounded-xl border p-2 transition hover:opacity-80"
              style={{
                borderColor: "var(--color-nav-border)",
                backgroundColor: "var(--color-nav-chip-bg)",
                color: "var(--color-nav-text)",
              }}
            >
              <Bell className="h-4 w-4" />
              {unreadNotifications > 0 && (
                <span className="absolute -right-1.5 -top-1.5 flex h-4 w-4 items-center justify-center rounded-full bg-orange-500 text-[10px] font-bold text-white">
                  {unreadNotifications}
                </span>
              )}
            </Link>
          )}

          <Link
            href="/post-property"
            className="btn-gradient-emerald !px-3 !py-2 text-xs font-extrabold tracking-wide whitespace-nowrap shadow-sm"
          >
            <PlusCircle className="h-4 w-4 shrink-0" />
            {t("common.nav.postPropertyFree")}
          </Link>

          {user ? (
            <div className="relative">
              <button
                type="button"
                onClick={() => setMenuOpen((o) => !o)}
                title={user.full_name}
                data-testid="navbar-user-btn"
                className="flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-bold transition hover:opacity-90"
                style={{
                  borderColor: "var(--color-nav-border)",
                  backgroundColor: "var(--color-nav-chip-bg)",
                  color: "var(--color-nav-text)",
                }}
              >
                <UserCircle2 className="h-4 w-4 shrink-0" style={{ color: "var(--color-accent)" }} />
                <span className="max-w-[120px] truncate">{user.full_name}</span>
                <ChevronDown className="h-3.5 w-3.5 shrink-0 opacity-75" />
              </button>
              {menuOpen && (
                <div
                  className="absolute right-0 mt-2 w-60 rounded-2xl border p-2 shadow-2xl z-50"
                  style={{
                    borderColor: "var(--color-border)",
                    backgroundColor: "var(--color-card)",
                    color: "var(--color-text)",
                  }}
                >
                  <div className="border-b px-3 py-2" style={{ borderColor: "var(--color-border)" }}>
                    <p className="text-sm font-bold truncate">{user.full_name}</p>
                    <p className="text-xs font-semibold" style={{ color: "var(--color-accent)" }}>
                      {user.role_display}
                    </p>
                  </div>
                  <Link
                    href="/dashboard"
                    onClick={() => setMenuOpen(false)}
                    className="mt-1 flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium hover:bg-[var(--color-surface)]"
                  >
                    <LayoutDashboard className="h-4 w-4" style={{ color: "var(--color-accent)" }} /> {t("common.nav.dashboard")}
                  </Link>
                  {["super_admin", "admin", "sales_manager", "property_manager", "agent"].includes(user.role || "") && (
                    <>
                      <Link
                        href="/executive-dashboard"
                        onClick={() => setMenuOpen(false)}
                        className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium hover:bg-[var(--color-surface)]"
                      >
                        <TrendingUp className="h-4 w-4" style={{ color: "var(--color-accent)" }} /> Executive Dashboard
                      </Link>
                      <Link
                        href="/crm"
                        onClick={() => setMenuOpen(false)}
                        className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium hover:bg-[var(--color-surface)]"
                      >
                        <Sparkles className="h-4 w-4" style={{ color: "var(--color-accent)" }} /> Enterprise CRM
                      </Link>
                    </>
                  )}
                  <Link
                    href="/my-property-services"
                    onClick={() => setMenuOpen(false)}
                    className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium hover:bg-[var(--color-surface)]"
                  >
                    <Building2 className="h-4 w-4" style={{ color: "var(--color-accent)" }} /> {t("common.nav.nriMgmt")}
                  </Link>
                  <Link
                    href="/tenant-portal"
                    onClick={() => setMenuOpen(false)}
                    className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium hover:bg-[var(--color-surface)]"
                  >
                    <Globe2 className="h-4 w-4" style={{ color: "var(--color-accent)" }} /> Tenant Portal (0% Brokerage)
                  </Link>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-rose-500 hover:bg-rose-500/10"
                  >
                    <LogOut className="h-4 w-4" /> {t("common.nav.logout")}
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="flex shrink-0 items-center gap-1.5">
              <Link
                href="/login"
                data-testid="navbar-login-btn"
                className="rounded-xl border px-3 py-2 text-xs font-extrabold whitespace-nowrap transition hover:opacity-85"
                style={{
                  borderColor: "var(--color-nav-border)",
                  backgroundColor: "var(--color-nav-chip-bg)",
                  color: "var(--color-nav-text)",
                }}
              >
                {t("common.nav.login")}
              </Link>
              <Link
                href="/register"
                data-testid="navbar-register-btn"
                className="btn-gradient-primary !px-3.5 !py-2 text-xs font-extrabold whitespace-nowrap"
              >
                {t("common.nav.register")}
              </Link>
            </div>
          )}
        </div>

        {/* Mobile / Tablet Compact Controls */}
        <div className="flex shrink-0 items-center gap-1.5 lg:hidden">
          <div className="md:hidden">
            <LanguageSwitcher variant="dropdown" surface={isDarkNav ? "dark" : "light"} />
          </div>
          <Link
            href="/post-property"
            className="btn-gradient-emerald !px-2 !py-1.5 text-[11px] font-extrabold whitespace-nowrap"
          >
            <PlusCircle className="h-3.5 w-3.5 shrink-0" />
            {t("common.nav.postFree")}
          </Link>
          <button
            type="button"
            onClick={() => setMobileOpen((o) => !o)}
            className="flex h-9 w-9 items-center justify-center rounded-xl border"
            style={{
              borderColor: "var(--color-nav-border)",
              backgroundColor: "var(--color-nav-chip-bg)",
              color: "var(--color-nav-text)",
            }}
            aria-label="Toggle Navigation Menu"
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Always-Visible Touch-Friendly Primary Category Strip on Mobile & Tablet */}
      <Suspense fallback={null}>
        <MobileQuickNavStrip />
      </Suspense>

      {/* Mobile / Tablet Slide-Down Drawer */}
      {mobileOpen && (
        <div
          className="border-t px-4 py-4 shadow-2xl lg:hidden max-h-[80vh] overflow-y-auto"
          style={{
            borderColor: "var(--color-border)",
            backgroundColor: "var(--color-card)",
            color: "var(--color-text)",
          }}
        >
          <div className="flex flex-col gap-1">
            <p className="px-3 pb-1 text-[10px] font-extrabold uppercase tracking-wider text-[var(--color-text-muted)]">
              Explore Properties
            </p>
            {PRIMARY_NAV_LINKS.map((link) => (
              <Link
                key={link.key}
                href={link.href}
                onClick={() => setMobileOpen(false)}
                className="rounded-xl px-3 py-2.5 text-sm font-bold hover:bg-[var(--color-surface)]"
              >
                {t(link.i18nKey)}
              </Link>
            ))}

            <p className="mt-2 border-t px-3 pt-3 pb-1 text-[10px] font-extrabold uppercase tracking-wider text-[var(--color-text-muted)]" style={{ borderColor: "var(--color-border)" }}>
              {t("common.footer.explore")}
            </p>
            {UTILITY_LINKS.map((u) => (
              <Link
                key={u.href}
                href={u.href}
                onClick={() => setMobileOpen(false)}
                className="rounded-xl px-3 py-2 text-sm font-semibold hover:bg-[var(--color-surface)]"
              >
                {t(u.i18nKey)}
              </Link>
            ))}

            {/* Language Selector on Mobile */}
            <div className="mt-2 flex items-center justify-between rounded-xl border px-3 py-2" style={{ borderColor: "var(--color-border)" }}>
              <span className="flex items-center gap-2 text-xs font-bold">
                <Globe2 className="h-4 w-4 text-indigo-600" /> {t("common.language")}
              </span>
              <select
                aria-label="Mobile Language Selector"
                value={lang}
                onChange={(e) => setLang(e.target.value as AppLang)}
                className="rounded-lg border px-2 py-1 text-xs font-bold bg-transparent"
                style={{ borderColor: "var(--color-border)" }}
              >
                <option value="en" className="text-slate-900">🇬🇧 English</option>
                <option value="kn" className="text-slate-900">🇮🇳 ಕನ್ನಡ</option>
                <option value="hi" className="text-slate-900">🇮🇳 हिन्दी</option>
              </select>
            </div>

            <div className="mt-3 flex flex-col gap-2 border-t pt-3" style={{ borderColor: "var(--color-border)" }}>
              <Link href="/post-property" onClick={() => setMobileOpen(false)} className="btn-gradient-emerald w-full !py-3">
                <PlusCircle className="h-4 w-4" /> {t("common.nav.postPropertyFree")}
              </Link>
              {user ? (
                <>
                  <Link href="/dashboard" onClick={() => setMobileOpen(false)} className="btn-gradient-primary w-full !py-3">
                    <LayoutDashboard className="h-4 w-4" /> {t("common.nav.dashboard")} ({user.role_display})
                  </Link>
                  <Link href="/my-property-services" onClick={() => setMobileOpen(false)} className="btn-outline-light w-full !py-2.5">
                    <TrendingUp className="h-4 w-4" /> {t("common.nav.nriMgmt")}
                  </Link>
                  <button type="button" onClick={handleLogout} className="btn-outline-light w-full text-rose-500 !py-2.5">
                    {t("common.nav.logout")}
                  </button>
                </>
              ) : (
                <div className="grid grid-cols-2 gap-2">
                  <Link href="/login" onClick={() => setMobileOpen(false)} className="btn-outline-light !py-2.5">
                    {t("common.nav.login")}
                  </Link>
                  <Link href="/register" onClick={() => setMobileOpen(false)} className="btn-gradient-primary !py-2.5">
                    {t("common.nav.register")}
                  </Link>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
