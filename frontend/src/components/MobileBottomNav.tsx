"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Home, Search, PlusCircle, Heart, User } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";

export default function MobileBottomNav() {
  const pathname = usePathname();
  const { user, wishlistIds } = useAuth();
  const { t } = useLanguage();

  const items = [
    { href: "/", label: t("common.nav.home"), icon: Home, match: pathname === "/" },
    {
      href: "/properties",
      label: t("common.nav.search"),
      icon: Search,
      match: pathname.startsWith("/properties") || pathname.startsWith("/property"),
    },
    {
      href: "/post-property",
      label: t("common.nav.postFree"),
      icon: PlusCircle,
      match: pathname.startsWith("/post-property"),
      highlight: true,
    },
    {
      href: user ? "/dashboard?tab=wishlist" : "/login?next=/dashboard?tab=wishlist",
      label: t("common.nav.wishlist"),
      icon: Heart,
      match: false,
      badge: wishlistIds.length,
    },
    {
      href: user ? "/dashboard" : "/login",
      label: user ? t("common.nav.profile") : t("common.nav.login"),
      icon: User,
      match: pathname.startsWith("/dashboard") || pathname.startsWith("/login"),
    },
  ];

  return (
    <nav
      aria-label="Mobile Bottom Navigation"
      className="fixed bottom-0 inset-x-0 z-40 border-t backdrop-blur-md lg:hidden"
      style={{
        backgroundColor: "var(--color-card)",
        borderColor: "var(--color-border)",
      }}
    >
      <div className="mx-auto grid max-w-md grid-cols-5 items-center px-1 py-1.5">
        {items.map((item) => {
          const Icon = item.icon;
          if (item.highlight) {
            return (
              <Link
                key={item.label}
                href={item.href}
                className="flex flex-col items-center justify-center gap-0.5 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-600 px-2 py-1.5 text-[11px] font-extrabold text-white shadow-md"
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </Link>
            );
          }
          return (
            <Link
              key={item.label}
              href={item.href}
              className="relative flex flex-col items-center justify-center gap-0.5 rounded-xl py-1.5 text-[11px] font-semibold transition"
              style={{
                color: item.match ? "var(--color-primary)" : "var(--color-text-muted)",
              }}
            >
              <div className="relative">
                <Icon className="h-4 w-4" />
                {item.badge && item.badge > 0 ? (
                  <span className="absolute -right-2 -top-1.5 flex h-3.5 min-w-[14px] items-center justify-center rounded-full bg-rose-500 px-1 text-[9px] font-bold text-white">
                    {item.badge}
                  </span>
                ) : null}
              </div>
              <span>{item.label}</span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
