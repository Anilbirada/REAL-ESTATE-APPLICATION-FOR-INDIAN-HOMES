"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Bell, Heart, GitCompareArrows, Menu, X, PlusCircle, LayoutDashboard, LogOut, UserCircle2, ChevronDown, Megaphone,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";

const NAV_LINKS = [
  { href: "/properties/bengaluru", label: "Bengaluru Regions" },
  { href: "/properties?listing_type=buy", label: "Buy" },
  { href: "/properties?listing_type=rent", label: "Rent" },
  { href: "/properties?property_group=commercial", label: "Commercial" },
  { href: "/properties?listing_type=pg", label: "PG / Co-Living" },
  { href: "/advertise", label: "Advertise" },
];

export default function Navbar() {
  const { user, wishlistIds, compareIds, unreadNotifications, logout } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const pathname = usePathname();
  const router = useRouter();

  const handleLogout = async () => {
    await logout();
    setMenuOpen(false);
    router.push("/");
  };

  return (
    <header className="sticky top-0 z-50 border-b border-slate-100 bg-white/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6 lg:px-8">
        <Link href="/" className="flex items-center gap-2.5 group">
          <img
            src="/logo.png"
            alt="INDIAN HOMES Real Estate"
            className="h-11 w-auto object-contain transition-transform duration-200 group-hover:scale-[1.02]"
          />
        </Link>

        <nav className="hidden items-center gap-0.5 xl:flex">
          {NAV_LINKS.map((link) => {
            const active = pathname === link.href.split("?")[0] && !link.href.includes("?");
            return (
              <Link
                key={link.label}
                href={link.href}
                className={`rounded-lg px-3 py-2 text-sm font-semibold transition-colors ${
                  active ? "bg-blue-50 text-blue-700" : "text-slate-700 hover:bg-slate-50 hover:text-blue-600"
                }`}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>

        <div className="hidden items-center gap-2 lg:flex">
          <Link
            href="/compare"
            title="Compare Properties"
            className="relative rounded-xl border border-slate-200 p-2 text-slate-600 transition hover:border-blue-300 hover:text-blue-600"
          >
            <GitCompareArrows className="h-4 w-4" />
            {compareIds.length > 0 && (
              <span className="absolute -right-1.5 -top-1.5 flex h-4 w-4 items-center justify-center rounded-full bg-purple-600 text-[10px] font-bold text-white">
                {compareIds.length}
              </span>
            )}
          </Link>

          <Link
            href="/dashboard?tab=wishlist"
            title="Wishlist"
            className="relative rounded-xl border border-slate-200 p-2 text-slate-600 transition hover:border-rose-300 hover:text-rose-600"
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
              className="relative rounded-xl border border-slate-200 p-2 text-slate-600 transition hover:border-blue-300 hover:text-blue-600"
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
          <Link href="/post-property" className="btn-gradient-emerald !px-4 !py-2 text-xs font-extrabold tracking-wide">
            <PlusCircle className="h-4 w-4" />
            POST PROPERTY FREE
          </Link>

          {user ? (
            <div className="relative">
              <button
                onClick={() => setMenuOpen((o) => !o)}
                className="flex items-center gap-2 rounded-xl border border-blue-100 bg-blue-50/70 px-3 py-2 text-sm font-semibold text-blue-900 transition hover:bg-blue-100/70"
              >
                <UserCircle2 className="h-5 w-5 text-blue-600" />
                <span className="max-w-[96px] truncate">{user.full_name.split(" ")[0]}</span>
                <ChevronDown className="h-4 w-4 text-blue-500" />
              </button>
              {menuOpen && (
                <div className="absolute right-0 mt-2 w-56 rounded-2xl border border-slate-100 bg-white p-2 shadow-xl">
                  <div className="border-b border-slate-100 px-3 py-2">
                    <p className="text-sm font-bold text-slate-900 truncate">{user.full_name}</p>
                    <p className="text-xs font-medium text-blue-600">{user.role_display}</p>
                  </div>
                  <Link
                    href="/dashboard"
                    onClick={() => setMenuOpen(false)}
                    className="mt-1 flex items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <LayoutDashboard className="h-4 w-4 text-blue-600" /> My Dashboard
                  </Link>
                  <button
                    onClick={handleLogout}
                    className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-rose-600 hover:bg-rose-50"
                  >
                    <LogOut className="h-4 w-4" /> Sign Out
                  </button>
                </div>
              )}
            </div>
          ) : (
            <Link href="/login" className="btn-gradient-primary !px-4 !py-2 text-sm">
              Sign In
            </Link>
          )}
        </div>

        <button
          onClick={() => setMobileOpen((o) => !o)}
          className="rounded-xl border border-slate-200 p-2 text-slate-700 lg:hidden"
          aria-label="Toggle Menu"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {mobileOpen && (
        <div className="border-t border-slate-100 bg-white px-4 py-4 shadow-lg lg:hidden">
          <div className="flex flex-col gap-1">
            {NAV_LINKS.map((link) => (
              <Link
                key={link.label}
                href={link.href}
                onClick={() => setMobileOpen(false)}
                className="rounded-xl px-3 py-2.5 text-sm font-semibold text-slate-700 hover:bg-blue-50 hover:text-blue-700"
              >
                {link.label}
              </Link>
            ))}
            <div className="mt-3 flex flex-col gap-2 border-t border-slate-100 pt-3">
              <Link href="/post-property" onClick={() => setMobileOpen(false)} className="btn-gradient-emerald w-full">
                <PlusCircle className="h-4 w-4" /> POST YOUR PROPERTY FREE
              </Link>
              <Link href="/advertise" onClick={() => setMobileOpen(false)} className="btn-outline-light w-full">
                <Megaphone className="h-4 w-4 text-purple-600" /> Advertise With Us
              </Link>
              {user ? (
                <>
                  <Link href="/dashboard" onClick={() => setMobileOpen(false)} className="btn-gradient-primary w-full">
                    <LayoutDashboard className="h-4 w-4" /> Dashboard ({user.role_display})
                  </Link>
                  <button onClick={handleLogout} className="btn-outline-light w-full text-rose-600">Sign Out</button>
                </>
              ) : (
                <div className="grid grid-cols-2 gap-2">
                  <Link href="/login" onClick={() => setMobileOpen(false)} className="btn-outline-light">Sign In</Link>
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
