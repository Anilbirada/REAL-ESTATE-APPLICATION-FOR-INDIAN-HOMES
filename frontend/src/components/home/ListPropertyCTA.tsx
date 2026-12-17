"use client";

import React from "react";
import Link from "next/link";
import { PlusCircle, CheckCircle2 } from "lucide-react";

export default function ListPropertyCTA() {
  return (
    <section
      className="border-t py-14 transition-colors duration-300"
      style={{
        backgroundColor: "var(--color-surface)",
        borderColor: "var(--color-border)",
      }}
    >
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <div
          className="card-premium flex flex-col items-start justify-between gap-6 p-7 sm:p-10 lg:flex-row lg:items-center"
          style={{
            backgroundColor: "var(--color-card)",
            borderColor: "var(--color-border)",
          }}
        >
          <div className="max-w-2xl">
            <span
              className="inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold"
              style={{
                backgroundColor: "var(--color-surface)",
                borderColor: "var(--color-border)",
                color: "var(--color-primary)",
              }}
            >
              <CheckCircle2 className="h-3.5 w-3.5" style={{ color: "var(--color-success)" }} />
              Zero Listing Fee • Direct Buyer &amp; Tenant Enquiries
            </span>
            <h2
              className="mt-3 text-2xl font-extrabold tracking-tight sm:text-3xl"
              style={{ color: "var(--color-text)" }}
            >
              List Your Property for Free
            </h2>
            <p
              className="mt-2 text-sm leading-relaxed"
              style={{ color: "var(--color-text-muted)" }}
            >
              Owners, builders, and authorized agents can publish apartments, independent houses,
              villas, plots, and commercial spaces across Bangalore in minutes.
            </p>
          </div>

          <div className="shrink-0">
            <Link
              href="/post-property"
              data-testid="cta-post-property-btn"
              className="btn-gradient-emerald !px-6 !py-3.5 text-sm font-extrabold shadow-lg"
            >
              <PlusCircle className="h-4 w-4" />
              Post Property Free
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
