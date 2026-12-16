"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

export interface SiteConfig {
  brand_name: string;
  hero_headline: string;
  hero_subheadline: string;
  hero_banner_url: string;
  company_name: string;
  office_address: string;
  contact_phone: string;
  whatsapp_number: string;
  contact_email: string;
  business_hours: string;
  maps_embed_url: string;
  social_facebook: string;
  social_instagram: string;
  social_youtube: string;
  social_linkedin: string;
  terms_version: string;
  terms_custom_note: string;
  footer_note: string;
}

export const DEFAULT_SITE_CONFIG: SiteConfig = {
  brand_name: "INDIAN HOMES PROPERTIES",
  hero_headline: "Best Real Estate Free Property Listing in Bangalore",
  hero_subheadline:
    "Discover residential apartments, luxury villas, independent houses, plots, and commercial properties across all 5 regions and 74 localities of Bengaluru.",
  hero_banner_url: "/hero/slide-1-bengaluru-metro.webp",
  company_name: "INDIAN HOMES PROPERTIES",
  office_address: "Awaiting official company office address confirmation (Bengaluru, Karnataka)",
  contact_phone: "Awaiting official phone confirmation",
  whatsapp_number: "",
  contact_email: "Awaiting official email confirmation",
  business_hours: "Mon – Sun, 9:00 AM – 9:00 PM IST",
  maps_embed_url: "",
  social_facebook: "",
  social_instagram: "",
  social_youtube: "",
  social_linkedin: "",
  terms_version: "2026.1",
  terms_custom_note: "",
  footer_note: "Listings marked DEMO are illustrative demonstration records, not verified live market listings.",
};

interface SiteConfigContextValue {
  config: SiteConfig;
  refreshConfig: () => Promise<void>;
}

const SiteConfigContext = createContext<SiteConfigContextValue>({
  config: DEFAULT_SITE_CONFIG,
  refreshConfig: async () => {},
});

export function SiteConfigProvider({ children }: { children: React.ReactNode }) {
  const [config, setConfig] = useState<SiteConfig>(DEFAULT_SITE_CONFIG);

  const refreshConfig = async () => {
    try {
      const res = await apiFetch("/site-config");
      if (res && typeof res === "object") {
        setConfig({ ...DEFAULT_SITE_CONFIG, ...res });
      }
    } catch {
      // Keep defaults on transient network issues
    }
  };

  useEffect(() => {
    refreshConfig();
  }, []);

  return (
    <SiteConfigContext.Provider value={{ config, refreshConfig }}>
      {children}
    </SiteConfigContext.Provider>
  );
}

export function useSiteConfig() {
  return useContext(SiteConfigContext);
}
