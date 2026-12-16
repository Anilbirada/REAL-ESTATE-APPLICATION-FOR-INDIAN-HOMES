import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { SiteConfigProvider } from "@/context/SiteConfigContext";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";

export const metadata: Metadata = {
  title: {
    default: "INDIAN HOMES PROPERTIES — Best Real Estate Free Property Listing in Bangalore",
    template: "%s | INDIAN HOMES PROPERTIES",
  },
  description:
    "Best Real Estate Free Property Listing in Bangalore. Buy, sell, rent, and manage residential apartments, luxury villas, independent houses, plots, and commercial offices across all 5 regions and 74 localities of Bengaluru.",
  icons: { icon: "/favicon.svg" },
  openGraph: {
    title: "INDIAN HOMES PROPERTIES — Best Real Estate Free Property Listing in Bangalore",
    description:
      "Explore properties across North, South, East, West & Central Bengaluru with free property listing, RERA insights, CRM, site visits, and digital property management.",
    type: "website",
    locale: "en_IN",
    siteName: "INDIAN HOMES PROPERTIES",
  },
};

const THEME_INIT_SCRIPT = `(function(){try{var k='indian_homes_theme';var v=localStorage.getItem(k);var ok=['luxury-blue-gold','minimal-white','dark-luxury','fresh-green'];document.documentElement.setAttribute('data-theme',ok.indexOf(v)!==-1?v:'luxury-blue-gold');}catch(e){document.documentElement.setAttribute('data-theme','luxury-blue-gold');}})();`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="luxury-blue-gold" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
        <link rel="preload" as="image" href="/hero/slide-1-bengaluru-metro.webp" type="image/webp" />
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
      <body
        className="min-h-screen bg-[var(--color-background)] text-[var(--color-text)] flex flex-col"
        style={{ fontFamily: "'Plus Jakarta Sans', Inter, system-ui, -apple-system, sans-serif" }}
      >
        <ThemeProvider>
          <SiteConfigProvider>
            <AuthProvider>
              <Navbar />
              <main className="flex-1">{children}</main>
              <Footer />
              {/* Mobile Quick Floating CTA for 1-tap Free Property Posting */}
              <Link
                href="/post-property"
                className="fixed bottom-4 right-4 z-40 inline-flex items-center gap-1.5 rounded-full bg-gradient-to-r from-emerald-500 to-teal-600 px-4 py-2.5 text-xs font-extrabold text-white shadow-xl shadow-emerald-600/30 lg:hidden"
              >
                + Post Property FREE
              </Link>
            </AuthProvider>
          </SiteConfigProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
