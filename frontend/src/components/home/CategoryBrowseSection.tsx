"use client";

import React from "react";
import Link from "next/link";
import {
  Home,
  KeyRound,
  Building,
  Briefcase,
  Building2,
  House,
  Crown,
  Trees,
  ArrowRight,
} from "lucide-react";
import { useLanguage } from "@/context/LanguageContext";

const CATEGORIES = [
  {
    title: "Buy Properties",
    subtitle: "Ready & upcoming homes for sale",
    href: "/properties?listing_type=buy",
    icon: Home,
  },
  {
    title: "Rent Properties",
    subtitle: "Verified flats & houses for rent",
    href: "/properties?listing_type=rent",
    icon: KeyRound,
  },
  {
    title: "Residential Properties",
    subtitle: "Family homes across Bengaluru",
    href: "/properties?property_group=residential",
    icon: Building,
  },
  {
    title: "Commercial Properties",
    subtitle: "Offices, retail shops & workspaces",
    href: "/properties?property_group=commercial",
    icon: Briefcase,
  },
  {
    title: "Apartments",
    subtitle: "Gated community & high-rise flats",
    href: "/properties?category=apartment",
    icon: Building2,
  },
  {
    title: "Independent Houses",
    subtitle: "Standalone homes with privacy",
    href: "/properties?category=independent_house",
    icon: House,
  },
  {
    title: "Villas",
    subtitle: "Luxury duplex & gated villas",
    href: "/properties?category=villa",
    icon: Crown,
  },
  {
    title: "Plots and Land",
    subtitle: "RERA & BDA-ready residential plots",
    href: "/properties?category=plot",
    icon: Trees,
  },
];

export default function CategoryBrowseSection() {
  const { t } = useLanguage();
  return (
    <section
      className="border-y py-14 transition-colors duration-300"
      style={{
        backgroundColor: "var(--color-surface)",
        borderColor: "var(--color-border)",
      }}
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p
              className="text-xs font-bold uppercase tracking-wider"
              style={{ color: "var(--color-accent)" }}
            >
              {t("homepage.allCategories")}
            </p>
            <h2
              className="mt-1 text-2xl font-extrabold tracking-tight sm:text-3xl"
              style={{ color: "var(--color-text)" }}
            >
              {t("pages.homeWidgets.browseCategoriesTitle")}
            </h2>
          </div>
          <Link
            href="/properties"
            className="inline-flex items-center gap-1 text-sm font-bold hover:underline"
            style={{ color: "var(--color-primary)" }}
          >
            {t("homepage.browsePropertiesCta")} <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        <div className="mt-7 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {CATEGORIES.map((cat) => {
            const Icon = cat.icon;
            return (
              <Link
                key={cat.title}
                href={cat.href}
                className="card-premium group flex items-start gap-4 p-5 hover:-translate-y-0.5 hover:shadow-card-hover"
                style={{
                  backgroundColor: "var(--color-card)",
                  borderColor: "var(--color-border)",
                }}
              >
                <div
                  className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border transition-transform duration-200 group-hover:scale-105"
                  style={{
                    backgroundColor: "var(--color-surface)",
                    borderColor: "var(--color-border)",
                    color: "var(--color-primary)",
                  }}
                >
                  <Icon className="h-5 w-5" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <h3
                      className="text-sm font-extrabold truncate"
                      style={{ color: "var(--color-text)" }}
                    >
                      {cat.title}
                    </h3>
                    <ArrowRight
                      className="h-4 w-4 shrink-0 opacity-60 transition-transform duration-200 group-hover:translate-x-0.5 group-hover:opacity-100"
                      style={{ color: "var(--color-accent)" }}
                    />
                  </div>
                  <p
                    className="mt-1 text-xs leading-relaxed"
                    style={{ color: "var(--color-text-muted)" }}
                  >
                    {cat.subtitle}
                  </p>
                </div>
              </Link>
            );
          })}
        </div>
      </div>
    </section>
  );
}
