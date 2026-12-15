"use client";

import Link from "next/link";
import { Building2, Mail, MapPin, Phone, ShieldCheck } from "lucide-react";
import { useTheme } from "@/context/ThemeContext";

const BENGALURU_REGIONS = [
  { name: "North Bengaluru", slug: "north" },
  { name: "South Bengaluru", slug: "south" },
  { name: "East Bengaluru", slug: "east" },
  { name: "West Bengaluru", slug: "west" },
  { name: "Central Bengaluru", slug: "central" },
];

const POPULAR_LOCALITIES = [
  { name: "Whitefield", slug: "whitefield" },
  { name: "Indiranagar", slug: "indiranagar" },
  { name: "HSR Layout", slug: "hsr-layout" },
  { name: "Yelahanka", slug: "yelahanka" },
  { name: "Jayanagar", slug: "jayanagar" },
  { name: "Electronic City", slug: "electronic-city" },
  { name: "Hebbal", slug: "hebbal" },
  { name: "Sarjapur Road", slug: "sarjapur-road" },
  { name: "Rajajinagar", slug: "rajajinagar" },
  { name: "MG Road", slug: "mg-road" },
];

export default function Footer() {
  const { theme } = useTheme();
  const isDarkFooter = theme !== "minimal-white";

  return (
    <footer
      className="transition-colors duration-300"
      style={{
        backgroundColor: "var(--color-footer-bg)",
        color: "var(--color-footer-text)",
        borderTop: "1px solid var(--color-nav-border)",
      }}
    >
      <div className="mx-auto w-full max-w-[1600px] px-4 py-14 sm:px-6 lg:px-8">
        <div className="grid gap-10 md:grid-cols-2 lg:grid-cols-4">
          <div>
            <span className={`inline-flex rounded-xl ${isDarkFooter ? "bg-white/95 px-3 py-1.5" : ""}`}>
              <img src="/logo.png" alt="INDIAN HOMES" className="h-10 w-auto object-contain" />
            </span>
            <p className="mt-4 text-sm leading-relaxed" style={{ color: "var(--color-footer-muted)" }}>
              Bengaluru&apos;s end-to-end real estate marketplace and enterprise property management ecosystem covering all
              5 regions and 74 localities of Bengaluru, Karnataka.
            </p>
            <div
              className="mt-4 inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-semibold"
              style={{
                borderColor: "var(--color-nav-border)",
                backgroundColor: "var(--color-nav-chip-bg)",
                color: "var(--color-accent)",
              }}
            >
              <ShieldCheck className="h-3.5 w-3.5" />
              Bengaluru, Karnataka • RERA-Ready
            </div>
          </div>

          <div>
            <h3 className="text-sm font-bold uppercase tracking-wider">Explore INDIAN HOMES</h3>
            <ul className="mt-4 space-y-2 text-sm" style={{ color: "var(--color-footer-muted)" }}>
              <li>
                <Link href="/properties/bengaluru" className="font-semibold hover:underline" style={{ color: "var(--color-accent)" }}>
                  All Bengaluru Properties
                </Link>
              </li>
              <li>
                <Link href="/projects" className="transition hover:underline">
                  Newly Launched Projects
                </Link>
              </li>
              <li>
                <Link href="/post-property" className="transition hover:underline">
                  Post Your Property FREE
                </Link>
              </li>
              <li>
                <Link href="/advertise" className="transition hover:underline">
                  Advertise With Us
                </Link>
              </li>
              <li>
                <Link href="/about" className="transition hover:underline">
                  About INDIAN HOMES
                </Link>
              </li>
              <li>
                <Link href="/contact" className="transition hover:underline">
                  Contact Support
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h3 className="text-sm font-bold uppercase tracking-wider">Bengaluru Locations</h3>
            <ul className="mt-4 grid grid-cols-2 gap-2 text-sm" style={{ color: "var(--color-footer-muted)" }}>
              {BENGALURU_REGIONS.map((r) => (
                <li key={r.slug}>
                  <Link href={`/properties/bengaluru/${r.slug}`} className="font-semibold transition hover:underline">
                    {r.name}
                  </Link>
                </li>
              ))}
              {POPULAR_LOCALITIES.slice(0, 5).map((l) => (
                <li key={l.slug}>
                  <Link href={`/properties/bengaluru/${l.slug}`} className="transition hover:underline">
                    {l.name}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h3 className="text-sm font-bold uppercase tracking-wider">Contact INDIAN HOMES</h3>
            <ul className="mt-4 space-y-3 text-sm" style={{ color: "var(--color-footer-muted)" }}>
              <li className="flex items-start gap-2.5">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0" style={{ color: "var(--color-accent)" }} />
                <span>Whitefield Main Road, East Bengaluru, Karnataka 560066</span>
              </li>
              <li className="flex items-center gap-2.5">
                <Phone className="h-4 w-4 shrink-0" style={{ color: "var(--color-accent)" }} />
                <span>+91 1800-120-4663 (Toll Free)</span>
              </li>
              <li className="flex items-center gap-2.5">
                <Mail className="h-4 w-4 shrink-0" style={{ color: "var(--color-accent)" }} />
                <span>support@indianhomes.in</span>
              </li>
              <li className="flex items-center gap-2.5">
                <Building2 className="h-4 w-4 shrink-0" style={{ color: "var(--color-accent)" }} />
                <Link href="/dashboard" className="font-semibold hover:underline" style={{ color: "var(--color-accent)" }}>
                  Enterprise CRM &amp; Dashboard →
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div
          className="mt-10 border-t pt-6 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between text-xs"
          style={{ borderColor: "var(--color-nav-border)", color: "var(--color-footer-muted)" }}
        >
          <p>© {new Date().getFullYear()} INDIAN HOMES — Bengaluru Real Estate Platform.</p>
          <p>
            Listings marked <span className="font-semibold text-amber-400">DEMO</span> are illustrative demonstration records,
            not verified live market listings. Peripheral areas (Devanahalli, Anekal) represent extended Bengaluru market coverage.
          </p>
        </div>
      </div>
    </footer>
  );
}
