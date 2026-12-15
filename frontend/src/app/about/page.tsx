"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Building2, CheckCircle2, Globe2, MapPin, ShieldCheck, Sparkles, Users, ArrowRight } from "lucide-react";
import { fetchBengaluruRegions, BengaluruRegion } from "@/lib/locations";

export default function AboutPage() {
  const [regions, setRegions] = useState<BengaluruRegion[]>([]);

  useEffect(() => {
    fetchBengaluruRegions().then(setRegions).catch(() => {});
  }, []);

  const totalListings = regions.reduce((sum, r) => sum + (r.property_count || 0), 0);
  const totalLocalities = regions.reduce((sum, r) => sum + (r.locality_count || 0), 0) || 74;

  return (
    <div className="min-h-screen bg-[var(--color-background)] text-[var(--color-text)] pb-20">
      {/* Hero Section */}
      <section
        className="border-b py-14 sm:py-20"
        style={{ backgroundColor: "var(--color-surface)", borderColor: "var(--color-border)" }}
      >
        <div className="mx-auto w-full max-w-[1440px] px-4 sm:px-6 lg:px-8">
          <div className="max-w-3xl">
            <span
              className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold uppercase tracking-wider"
              style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-card)", color: "var(--color-accent)" }}
            >
              <Sparkles className="h-3.5 w-3.5" /> About INDIAN HOMES
            </span>
            <h1 className="mt-4 text-3xl font-extrabold tracking-tight sm:text-5xl">
              Bengaluru&apos;s Transparent, Zero-Barrier Real Estate Ecosystem
            </h1>
            <p className="mt-4 text-base leading-relaxed text-[var(--color-text-muted)]">
              INDIAN HOMES connects homebuyers, tenants, property owners, real estate agents, and builders across all
              5 regions and {totalLocalities} localities of Bengaluru, Karnataka — with 100% free instant property posting,
              RERA-ready transparency, CRM, bookings, and rental management under one roof.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link href="/properties/bengaluru" className="btn-gradient-primary">
                Explore Bengaluru Properties <ArrowRight className="h-4 w-4" />
              </Link>
              <Link href="/post-property" className="btn-gradient-emerald">
                Post Your Property FREE
              </Link>
            </div>
          </div>

          {/* Live Platform Metrics */}
          <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: "Active Bengaluru Regions", value: regions.length || 5, icon: Globe2 },
              { label: "Covered Localities", value: totalLocalities, icon: MapPin },
              { label: "Active Marketplace Listings", value: totalListings || "80+", icon: Building2 },
              { label: "Property Posting Fee", value: "₹0 FREE", icon: CheckCircle2 },
            ].map((stat) => (
              <div key={stat.label} className="card-premium p-5 flex items-center gap-4">
                <div
                  className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl"
                  style={{ backgroundColor: "var(--color-surface)", color: "var(--color-accent)" }}
                >
                  <stat.icon className="h-6 w-6" />
                </div>
                <div>
                  <p className="text-2xl font-extrabold">{stat.value}</p>
                  <p className="text-xs font-medium text-[var(--color-text-muted)]">{stat.label}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Mission & Vision */}
      <section className="mx-auto w-full max-w-[1440px] px-4 py-14 sm:px-6 lg:px-8">
        <div className="grid gap-6 md:grid-cols-2">
          <div className="card-premium p-8">
            <ShieldCheck className="h-8 w-8" style={{ color: "var(--color-accent)" }} />
            <h2 className="mt-4 text-2xl font-extrabold">Our Mission</h2>
            <p className="mt-3 text-sm leading-relaxed text-[var(--color-text-muted)]">
              To make buying, selling, and renting real estate in Bengaluru effortless, trustworthy, and accessible to
              everyone — empowering individual owners to list properties for free without brokerage barriers while
              giving enterprises and agents powerful digital CRM and management tools.
            </p>
          </div>
          <div className="card-premium p-8">
            <Users className="h-8 w-8" style={{ color: "var(--color-primary)" }} />
            <h2 className="mt-4 text-2xl font-extrabold">Our Vision</h2>
            <p className="mt-3 text-sm leading-relaxed text-[var(--color-text-muted)]">
              Starting with deep hyper-local mastery across North, South, East, West, and Central Bengaluru, INDIAN
              HOMES is architected to scale into India&apos;s most trusted full-lifecycle property marketplace — from
              first search and site visit to booking, documentation, and rental management.
            </p>
          </div>
        </div>
      </section>

      {/* Platform Benefits */}
      <section className="mx-auto w-full max-w-[1440px] px-4 py-6 sm:px-6 lg:px-8">
        <h2 className="text-2xl font-extrabold">Why Choose INDIAN HOMES?</h2>
        <div className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {[
            {
              title: "100% Free Property Listing",
              desc: "Owners, landlords, agents, and builders can publish properties live immediately at zero listing fee.",
            },
            {
              title: "Complete Bengaluru Coverage",
              desc: "Structured location intelligence across 5 regions and 74 unique localities including Whitefield, Indiranagar, HSR Layout, Yelahanka, and Jayanagar.",
            },
            {
              title: "Zero Brokerage Discovery",
              desc: "Dedicated owner-direct Zero Brokerage listings so buyers and tenants can connect directly.",
            },
            {
              title: "End-to-End Site Visits & Bookings",
              desc: "Schedule conflict-free site visits, compare properties side by side, and manage bookings digitally.",
            },
            {
              title: "Enterprise Real Estate CRM",
              desc: "Role-based dashboards for Super Admins, Agents, Builders, Owners, Buyers, Tenants, and Advertisers.",
            },
            {
              title: "Transparent Advertising",
              desc: "Businesses and developers can promote projects via clearly labelled Sponsored placements with real-time analytics.",
            },
          ].map((item) => (
            <div key={item.title} className="card-premium p-6">
              <CheckCircle2 className="h-5 w-5" style={{ color: "var(--color-accent)" }} />
              <h3 className="mt-3 text-base font-extrabold">{item.title}</h3>
              <p className="mt-2 text-xs leading-relaxed text-[var(--color-text-muted)]">{item.desc}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
