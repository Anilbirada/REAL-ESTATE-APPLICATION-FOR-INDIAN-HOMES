import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import { AuthProvider } from "@/context/AuthContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { SiteConfigProvider } from "@/context/SiteConfigContext";
import { LanguageProvider } from "@/context/LanguageContext";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import MobileBottomNav from "@/components/MobileBottomNav";
import ShortTermStayPromoPopup from "@/components/promo/ShortTermStayPromoPopup";
import RsrChatbotWidget from "@/components/RsrChatbotWidget";

export const metadata: Metadata = {
  title: {
    default: "INDIAN HOMES PROPERTIES — Best Real Estate Free Property Listing in Bangalore",
    template: "%s | INDIAN HOMES PROPERTIES",
  },
  description:
    "Best Real Estate Free Property Listing in Bangalore. Buy, sell, rent, and manage residential apartments, luxury villas, independent houses, plots, and commercial offices across all 5 regions and 109 localities of Bengaluru.",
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

const THEME_INIT_SCRIPT = `(function(){try{var k='indian_homes_theme';var v=localStorage.getItem(k);var ok=['luxury-blue-gold','minimal-white','dark-luxury','fresh-green'];document.documentElement.setAttribute('data-theme',ok.indexOf(v)!==-1?v:'luxury-blue-gold');var l=localStorage.getItem('indian_homes_lang');var map={'en':'en-IN','en-in':'en-IN','kn':'kn-IN','kn-in':'kn-IN','hi':'hi-IN','hi-in':'hi-IN','ta':'ta-IN','ta-in':'ta-IN','te':'te-IN','te-in':'te-IN'};document.documentElement.lang=(l&&map[l.toLowerCase()])||'en-IN';}catch(e){document.documentElement.setAttribute('data-theme','luxury-blue-gold');document.documentElement.lang='en-IN';}})();`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-IN" data-theme="luxury-blue-gold" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Noto+Sans+Devanagari:wght@400;500;600;700;800&family=Noto+Sans+Kannada:wght@400;500;600;700;800&family=Noto+Sans+Tamil:wght@400;500;600;700;800&family=Noto+Sans+Telugu:wght@400;500;600;700;800&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
      <body
        className="min-h-screen bg-[var(--color-background)] text-[var(--color-text)] flex flex-col"
        style={{ fontFamily: "'Plus Jakarta Sans', 'Noto Sans Kannada', 'Noto Sans Devanagari', 'Noto Sans Tamil', 'Noto Sans Telugu', Inter, system-ui, -apple-system, sans-serif" }}
      >
        <ThemeProvider>
          <LanguageProvider>
            <SiteConfigProvider>
              <AuthProvider>
                <Navbar />
                <main className="flex-1 pb-16 lg:pb-0">{children}</main>
                <Footer />
                <MobileBottomNav />
                <ShortTermStayPromoPopup />
                <RsrChatbotWidget />
              </AuthProvider>
            </SiteConfigProvider>
          </LanguageProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
