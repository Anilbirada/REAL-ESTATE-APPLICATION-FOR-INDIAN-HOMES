"use client";

import Link from "next/link";
import { Building2, Mail, MapPin, Phone, ShieldCheck, Facebook, Instagram, Youtube, Linkedin, MessageCircle, Clock } from "lucide-react";
import { useTheme } from "@/context/ThemeContext";
import { useSiteConfig } from "@/context/SiteConfigContext";
import { useLanguage } from "@/context/LanguageContext";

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
];

export default function Footer() {
  const { theme } = useTheme();
  const { config } = useSiteConfig();
  const { t } = useLanguage();
  const isDarkFooter = theme !== "minimal-white";

  const whatsappHref = config.whatsapp_number
    ? `https://wa.me/${config.whatsapp_number.replace(/[^0-9]/g, "")}`
    : "";

  const socialItems = [
    { name: "Facebook", url: config.social_facebook, icon: Facebook, color: "#1877F2" },
    { name: "Instagram", url: config.social_instagram, icon: Instagram, color: "#E4405F" },
    { name: "YouTube", url: config.social_youtube, icon: Youtube, color: "#FF0000" },
    { name: "LinkedIn", url: config.social_linkedin, icon: Linkedin, color: "#0A66C2" },
    { name: "WhatsApp", url: whatsappHref, icon: MessageCircle, color: "#25D366" },
  ];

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
            <span className={`inline-flex items-center rounded-xl ${isDarkFooter ? "bg-white/95 px-3 py-1.5" : ""}`}>
              <img src="/logo.png" alt={config.brand_name} className="h-12 w-auto object-contain" />
            </span>
            <p className="mt-4 text-sm leading-relaxed" style={{ color: "var(--color-footer-muted)" }}>
              {t("common.footer.tagline")}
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
              {t("common.footer.reraBadge")}
            </div>

            {/* Social Media Integration */}
            <div className="mt-5">
              <p className="text-xs font-bold uppercase tracking-wider mb-2.5">{t("common.footer.followUs")}</p>
              <div className="flex flex-wrap gap-2">
                {socialItems.map((s) =>
                  s.url ? (
                    <a
                      key={s.name}
                      href={s.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      aria-label={s.name}
                      title={s.name}
                      className="inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-xs font-semibold transition hover:opacity-85"
                      style={{ borderColor: "var(--color-nav-border)", backgroundColor: "var(--color-nav-chip-bg)" }}
                    >
                      <s.icon className="h-3.5 w-3.5" style={{ color: s.color }} />
                      <span>{s.name}</span>
                    </a>
                  ) : (
                    <Link
                      key={s.name}
                      href="/contact"
                      title={`${s.name} — Official URL configurable in Admin Settings`}
                      className="inline-flex items-center gap-1.5 rounded-xl border px-2.5 py-1.5 text-xs font-semibold opacity-65 transition hover:opacity-100"
                      style={{ borderColor: "var(--color-nav-border)", backgroundColor: "var(--color-nav-chip-bg)" }}
                    >
                      <s.icon className="h-3.5 w-3.5" style={{ color: s.color }} />
                      <span>{s.name}</span>
                    </Link>
                  )
                )}
              </div>
            </div>
          </div>

          <div>
            <h3 className="text-sm font-bold uppercase tracking-wider">{t("common.footer.explore")} {config.brand_name}</h3>
            <ul className="mt-4 space-y-2 text-sm" style={{ color: "var(--color-footer-muted)" }}>
              <li>
                <Link href="/properties/bengaluru" className="font-semibold hover:underline" style={{ color: "var(--color-accent)" }}>
                  {t("common.footer.allBengaluruProperties")}
                </Link>
              </li>
              <li>
                <Link href="/projects" className="transition hover:underline">
                  {t("common.footer.newProjects")}
                </Link>
              </li>
              <li>
                <Link href="/post-property" className="transition hover:underline">
                  Post Property FREE
                </Link>
              </li>
              <li>
                <Link href="/advertise" className="transition hover:underline">
                  Advertise With Us
                </Link>
              </li>
              <li>
                <Link href="/about" className="transition hover:underline">
                  About Us
                </Link>
              </li>
              <li>
                <Link href="/contact" className="transition hover:underline">
                  Contact Us
                </Link>
              </li>
              <li>
                <Link href="/terms-and-conditions" className="transition hover:underline">
                  Terms &amp; Conditions
                </Link>
              </li>
              <li>
                <Link href="/terms-and-conditions#privacy-policy" className="transition hover:underline">
                  Privacy Policy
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
              {POPULAR_LOCALITIES.map((l) => (
                <li key={l.slug}>
                  <Link href={`/properties/bengaluru/${l.slug}`} className="transition hover:underline">
                    {l.name}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div>
            <h3 className="text-sm font-bold uppercase tracking-wider">Contact {config.company_name}</h3>
            <ul className="mt-4 space-y-3 text-sm" style={{ color: "var(--color-footer-muted)" }}>
              <li className="flex items-start gap-2.5">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0" style={{ color: "var(--color-accent)" }} />
                <span>{config.office_address}</span>
              </li>
              <li className="flex items-center gap-2.5">
                <Phone className="h-4 w-4 shrink-0" style={{ color: "var(--color-accent)" }} />
                <a href={`tel:${config.contact_phone.replace(/[^0-9+]/g, "")}`} className="hover:underline">
                  {config.contact_phone}
                </a>
              </li>
              <li className="flex items-center gap-2.5">
                <Mail className="h-4 w-4 shrink-0" style={{ color: "var(--color-accent)" }} />
                <a href={`mailto:${config.contact_email}`} className="hover:underline">
                  {config.contact_email}
                </a>
              </li>
              <li className="flex items-center gap-2.5">
                <Clock className="h-4 w-4 shrink-0" style={{ color: "var(--color-accent)" }} />
                <span>{config.business_hours}</span>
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
          <p>
            © {new Date().getFullYear()} {config.brand_name}.{" "}
            <Link href="/terms-and-conditions" className="underline hover:opacity-80">
              Terms &amp; Conditions
            </Link>
            {" · "}
            <Link href="/terms-and-conditions#privacy-policy" className="underline hover:opacity-80">
              Privacy Policy
            </Link>
          </p>
          <p>{config.footer_note}</p>
        </div>
      </div>
    </footer>
  );
}
