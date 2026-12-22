"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  Bell, Heart, Menu, X, PlusCircle, LayoutDashboard, LogOut, UserCircle2, ChevronDown, Megaphone,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useTheme } from "@/context/ThemeContext";
import { useSiteConfig } from "@/context/SiteConfigContext";
import { useLanguage, AppLang } from "@/context/LanguageContext";

const NAV_LINKS = [
  { href: "/", label: "Home" },
  { href: "/nri-property-management", label: "NRI Property Mgmt" },
  { href: "/short-term-stays", label: "Short-Term Stays" },
  { href: "/properties?company_managed=true", label: "Maintained by Us" },
  { href: "/properties?listing_type=buy", label: "Buy" },
  { href: "/properties?listing_type=rent", label: "Rent" },
  { href: "/properties?is_resale=true", label: "Resale" },
  { href: "/properties?property_group=commercial", label: "Commercial" },
  { href: "/projects", label: "Projects" },
  { href: "/about", label: "About Us" },
  { href: "/contact", label: "Contact Us" },
];

function DesktopNavLinks() {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const activeListing = searchParams.get("listing_type") || "";
  const activeGroup = searchParams.get("property_group") || "";
  const activeCompanyManaged = searchParams.get("company_managed") === "true";
  const activeResale = searchParams.get("is_resale") === "true";

  const isLinkActive = (href: string) => {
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
    if (targetListing) return activeListing === targetListing && activeGroup !== "commercial" && !activeCompanyManaged && !activeResale;
    return false;
  };

  return (
    <nav className="hidden min-w-0 flex-1 items-center justify-center gap-0.5 overflow-x-auto xl:flex" style={{ scrollbarWidth: "none" }} aria-label="Main Navigation">
      {NAV_LINKS.map((link) => {
        const active = isLinkActive(link.href);
        return (
          <Link
            key={link.label}
            href={link.href}
            aria-current={active ? "page" : undefined}
            className={`relative rounded-lg px-1.5 py-1.5 text-xs font-bold whitespace-nowrap transition-all duration-150 2xl:px-2.5 2xl:text-[13px] ${
              active ? "shadow-sm ring-1 ring-[var(--color-accent)]" : "hover:opacity-85"
            }`}
            style={{
              backgroundColor: active ? "var(--color-nav-chip-bg)" : "transparent",
              color: active ? "var(--color-accent)" : "var(--color-nav-text)",
            }}
          >
            {link.label}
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

export default function Navbar() {
  const { user, wishlistIds, unreadNotifications, logout } = useAuth();
  const { theme } = useTheme();
  const { config } = useSiteConfig();
  const { lang, setLang } = useLanguage();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const router = useRouter();

  const isDarkNav = theme === "luxury-blue-gold" || theme === "dark-luxury";

  const handleLogout = async () => {
    await logout();
    setMenuOpen(false);
    router.push("/");
  };

  return (
    <header
      className="sticky top-0 z-50 backdrop-blur-md transition-colors duration-300"
      style={{
        backgroundColor: "var(--color-nav-bg)",
        borderBottom: "1px solid var(--color-nav-border)",
        color: "var(--color-nav-text)",
      }}
    >
      <div className="mx-auto flex w-full max-w-[1600px] items-center justify-between gap-2 px-4 py-2.5 sm:px-6 lg:px-8">
        <Link href="/" className="flex items-center gap-2.5 group shrink-0">
          <span
            className={`inline-flex items-center rounded-xl transition-all duration-200 ${
              isDarkNav ? "bg-white/95 px-2.5 py-1 shadow-sm" : ""
            }`}
          >
            <img
              src="/logo.png"
              alt={config.brand_name}
              className="h-10 sm:h-12 w-auto object-contain transition-transform duration-200 group-hover:scale-[1.02]"
            />
          </span>
        </Link>

        <Suspense fallback={<div className="hidden xl:flex h-9 w-96" />}>
          <DesktopNavLinks />
        </Suspense>

        <div className="hidden shrink-0 items-center gap-1.5 xl:flex">
          {/* Compact Multilingual Selector (EN / KN / HI) */}
          <select
            aria-label="Select Language"
            value={lang}
            onChange={(e) => setLang(e.target.value as AppLang)}
            className="rounded-xl border px-2 py-1.5 text-[11px] font-bold"
            style={{
              borderColor: "var(--color-nav-border)",
              backgroundColor: "var(--color-nav-chip-bg)",
              color: "var(--color-nav-text)",
            }}
          >
            <option value="en" className="text-slate-900">EN</option>
            <option value="kn" className="text-slate-900">ಕನ್ನಡ</option>
            <option value="hi" className="text-slate-900">हिन्दी</option>
          </select>

          <Link
            href="/dashboard?tab=wishlist"
            title="Wishlist"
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

          {/* Prominent FREE Property Posting CTA */}
          <Link href="/post-property" className="btn-gradient-emerald !px-2.5 !py-2 text-xs font-extrabold tracking-wide whitespace-nowrap 2xl:!px-3">
            <PlusCircle className="h-4 w-4 shrink-0" />
            POST PROPERTY FREE
          </Link>

          {user ? (
            <div className="relative">
              <button
                onClick={() => setMenuOpen((o) => !o)}
                title={user.full_name}
                data-testid="navbar-user-btn"
                className="flex items-center gap-2 rounded-xl border px-3 py-2 text-sm font-semibold transition hover:opacity-90"
                style={{
                  borderColor: "var(--color-nav-border)",
                  backgroundColor: "var(--color-nav-chip-bg)",
                  color: "var(--color-nav-text)",
                }}
              >
                <UserCircle2 className="h-5 w-5 shrink-0" style={{ color: "var(--color-accent)" }} />
                <span className="max-w-[160px] truncate">{user.full_name}</span>
                <ChevronDown className="h-4 w-4 shrink-0 opacity-75" />
              </button>
              {menuOpen && (
                <div
                  className="absolute right-0 mt-2 w-56 rounded-2xl border p-2 shadow-2xl"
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
                    <LayoutDashboard className="h-4 w-4" style={{ color: "var(--color-accent)" }} /> My Dashboard
                  </Link>
                  <button
                    onClick={handleLogout}
                    className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-rose-500 hover:bg-rose-500/10"
                  >
                    <LogOut className="h-4 w-4" /> Sign Out
                  </button>
                </div>
              )}
            </div>
          ) : (
            <div className="flex shrink-0 items-center gap-1.5">
              <Link
                href="/login"
                data-testid="navbar-login-btn"
                className="rounded-xl border px-3 py-2 text-xs font-bold whitespace-nowrap transition hover:opacity-85"
                style={{
                  borderColor: "var(--color-nav-border)",
                  backgroundColor: "var(--color-nav-chip-bg)",
                  color: "var(--color-nav-text)",
                }}
              >
                Login
              </Link>
              <Link
                href="/register"
                data-testid="navbar-register-btn"
                className="btn-gradient-primary !px-3.5 !py-2 text-xs whitespace-nowrap"
              >
                Register
              </Link>
            </div>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-2 xl:hidden">
          <button
            onClick={() => setMobileOpen((o) => !o)}
            className="rounded-xl border p-2"
            style={{
              borderColor: "var(--color-nav-border)",
              backgroundColor: "var(--color-nav-chip-bg)",
              color: "var(--color-nav-text)",
            }}
            aria-label="Toggle Menu"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div
          className="border-t px-4 py-4 shadow-xl xl:hidden"
          style={{
            borderColor: "var(--color-border)",
            backgroundColor: "var(--color-card)",
            color: "var(--color-text)",
          }}
        >
          <div className="flex flex-col gap-1">
            {NAV_LINKS.map((link) => (
              <Link
                key={link.label}
                href={link.href}
                onClick={() => setMobileOpen(false)}
                className="rounded-xl px-3 py-2.5 text-sm font-semibold hover:bg-[var(--color-surface)]"
              >
                {link.label}
              </Link>
            ))}

            <div className="mt-2 flex flex-col gap-2 border-t pt-3" style={{ borderColor: "var(--color-border)" }}>
              <Link href="/post-property" onClick={() => setMobileOpen(false)} className="btn-gradient-emerald w-full">
                <PlusCircle className="h-4 w-4" /> POST YOUR PROPERTY FREE
              </Link>
              <Link href="/advertise" onClick={() => setMobileOpen(false)} className="btn-outline-light w-full">
                <Megaphone className="h-4 w-4" /> Advertise With Us
              </Link>
              {user ? (
                <>
                  <Link href="/dashboard" onClick={() => setMobileOpen(false)} className="btn-gradient-primary w-full">
                    <LayoutDashboard className="h-4 w-4" /> Dashboard ({user.role_display})
                  </Link>
                  <button onClick={handleLogout} className="btn-outline-light w-full text-rose-500">Sign Out</button>
                </>
              ) : (
                <div className="grid grid-cols-2 gap-2">
                  <Link href="/login" onClick={() => setMobileOpen(false)} className="btn-outline-light">Login</Link>
                  <Link href="/register" onClick={() => setMobileOpen(false)} className="btn-gradient-primary">Register</Link>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
