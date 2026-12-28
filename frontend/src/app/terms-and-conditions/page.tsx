"use client";

import React from "react";
import Link from "next/link";
import { ShieldCheck, FileText, ArrowLeft } from "lucide-react";
import { useSiteConfig } from "@/context/SiteConfigContext";
import { useLanguage } from "@/context/LanguageContext";

const SECTIONS = [
  {
    title: "1. Introduction",
    body: "Welcome to INDIAN HOMES PROPERTIES. These Terms and Conditions govern your access to and use of our real estate marketplace, property listing services, CRM tools, and digital workflows operating primarily in Bengaluru, Karnataka, India.",
  },
  {
    title: "2. Acceptance of Terms",
    body: "By accessing, browsing, registering an account, or submitting a property or advertisement on INDIAN HOMES PROPERTIES, you agree to be bound by these Terms and Conditions and our Privacy practices. If you do not agree, please discontinue use of the platform.",
  },
  {
    title: "3. User Registration",
    body: "Users must register using accurate personal details, including a valid email address and mobile number. Each email address and normalized mobile number may belong to only one active account. Users must be at least 18 years of age and legally competent to contract under Indian law.",
  },
  {
    title: "4. Account Responsibilities",
    body: "You are responsible for maintaining the confidentiality of your password, OTP codes, and session tokens, and for all activities performed under your account. Notify us immediately if you suspect unauthorized access.",
  },
  {
    title: "5. Free Property Listing",
    body: "Basic residential and commercial property listings on INDIAN HOMES PROPERTIES are free of charge for eligible owners, landlords, agents, and builders. Optional promotional or sponsored advertisement placements are governed separately.",
  },
  {
    title: "6. Property Owner Responsibilities",
    body: "Property owners and listers warrant that they hold lawful title, authority, or written authorization to list, sell, lease, or rent the advertised property in Bengaluru and to respond truthfully to buyer or tenant enquiries.",
  },
  {
    title: "7. Accuracy of Property Information",
    body: "Listers must provide accurate pricing, carpet/built-up area, bedroom counts, Bengaluru region and locality details, possession status, and RERA registration disclosures where applicable under the Real Estate (Regulation and Development) Act, 2016.",
  },
  {
    title: "8. Property Images and Media",
    body: "Uploaded photographs, floor plans, and videos must accurately represent the listed property and must not infringe any third-party copyright or privacy rights. By uploading media, you grant INDIAN HOMES PROPERTIES a non-exclusive license to display it on the platform.",
  },
  {
    title: "9. Buyer and Tenant Responsibilities",
    body: "Buyers and tenants are advised to independently verify legal title, encumbrance certificates, RERA filings, physical site conditions, and rental/sale agreements before making financial commitments.",
  },
  {
    title: "10. Enquiries and Communication",
    body: "When you submit an enquiry, site visit request, or booking application, you consent to being contacted by the property owner, authorized agent, or platform support via phone, SMS, WhatsApp, or email.",
  },
  {
    title: "11. Advertisements",
    body: "Sponsored advertisements submitted through 'Advertise With Us' are clearly labelled as Sponsored. Advertisers are solely responsible for compliance with applicable Indian advertising and consumer protection laws.",
  },
  {
    title: "12. Prohibited Content",
    body: "Users must not post misleading, defamatory, discriminatory, unlawful, or spam content, automated scraping scripts, or unauthorized commercial solicitations.",
  },
  {
    title: "13. Fraudulent Listings",
    body: "Misrepresenting broker listings as owner-direct Zero Brokerage, posting non-existent properties, or manipulating prices is strictly prohibited. Reported listings may be suspended or removed immediately.",
  },
  {
    title: "14. Privacy and Personal Data",
    body: "We collect and process personal data (such as name, email, normalized mobile number, and property preferences) strictly to provide marketplace, authentication, and CRM services in accordance with applicable Indian data protection laws.",
  },
  {
    title: "15. Account Suspension",
    body: "INDIAN HOMES PROPERTIES reserves the right to suspend or terminate accounts that violate these terms, submit fraudulent listings, abuse OTP systems, or engage in harassment.",
  },
  {
    title: "16. Intellectual Property",
    body: "All platform branding, logos, software code, design systems, and curated content belong to INDIAN HOMES PROPERTIES and may not be copied or redistributed without written permission.",
  },
  {
    title: "17. Limitation of Liability",
    body: "INDIAN HOMES PROPERTIES acts as a digital real estate marketplace and technology facilitator. To the maximum extent permitted by law, we are not liable for disputes, losses, or damages arising out of transactions between buyers, tenants, owners, agents, or builders.",
  },
  {
    title: "18. Changes to Terms",
    body: "We may update these Terms and Conditions periodically. The active terms version is displayed on this page, and continued use after updates constitutes acceptance of the revised terms.",
  },
  {
    title: "19. Contact Information",
    body: "For questions, grievance redressal, or legal notices regarding these Terms and Conditions, please reach out via our official Contact page.",
  },
];

export default function TermsAndConditionsPage() {
  const { config } = useSiteConfig();
  const { t } = useLanguage();

  return (
    <div className="min-h-screen bg-[var(--color-surface)] text-[var(--color-text)] py-12 sm:py-16">
      <div className="mx-auto max-w-4xl px-4 sm:px-6 lg:px-8">
        <Link href="/" className="inline-flex items-center gap-1.5 text-xs font-bold hover:underline" style={{ color: "var(--color-primary)" }}>
          <ArrowLeft className="h-3.5 w-3.5" /> Back to {config.brand_name}
        </Link>

        <div className="card-premium mt-4 p-6 sm:p-10">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b pb-6" style={{ borderColor: "var(--color-border)" }}>
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 px-3 py-1 text-xs font-bold text-emerald-600">
                <FileText className="h-3.5 w-3.5" /> Legal &amp; Marketplace Policy
              </span>
              <h1 className="mt-3 text-2xl font-extrabold sm:text-4xl">
                {t("pages.terms.title")} — {config.brand_name}
              </h1>
              <p className="mt-1 text-xs text-[var(--color-text-muted)]">
                {t("pages.terms.subtitle")} ({config.terms_version})
              </p>
            </div>
            <ShieldCheck className="h-10 w-10 shrink-0" style={{ color: "var(--color-accent)" }} />
          </div>

          <div className="mt-5 rounded-2xl border border-amber-300/60 bg-amber-50/70 p-4 text-xs font-medium text-amber-900">
            <strong>Legal Review Notice:</strong> These terms are professionally structured for an Indian real estate marketplace and should be reviewed by your company&apos;s legal representative prior to commercial launch.
          </div>

          {config.terms_custom_note && (
            <div className="mt-4 rounded-2xl border p-4 text-xs" style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}>
              {config.terms_custom_note}
            </div>
          )}

          <div className="mt-8 space-y-6">
            {SECTIONS.map((sec) => (
              <section
                key={sec.title}
                id={sec.title.startsWith("14.") ? "privacy-policy" : undefined}
                className="border-b pb-5 last:border-b-0 scroll-mt-24"
                style={{ borderColor: "var(--color-border)" }}
              >
                <h2 className="text-base font-extrabold">{sec.title}</h2>
                <p className="mt-2 text-sm leading-relaxed text-[var(--color-text-muted)]">{sec.body}</p>
              </section>
            ))}
          </div>

          <div className="mt-8 rounded-2xl border p-5 text-xs space-y-1.5" style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}>
            <p className="font-extrabold">{config.company_name}</p>
            <p className="text-[var(--color-text-muted)]">Office Address: {config.office_address}</p>
            <p className="text-[var(--color-text-muted)]">Phone: {config.contact_phone} • Email: {config.contact_email}</p>
            <Link href="/contact" className="inline-block pt-1 font-bold underline" style={{ color: "var(--color-primary)" }}>
              Open Contact &amp; Grievance Form →
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
