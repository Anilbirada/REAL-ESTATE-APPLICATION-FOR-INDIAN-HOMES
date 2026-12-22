"use client";

import React, { createContext, useContext, useEffect, useState } from "react";

export type AppLang = "en" | "kn" | "hi";

const STORAGE_KEY = "indian_homes_lang";

const DICT: Record<AppLang, Record<string, string>> = {
  en: {
    "nav.home": "Home",
    "nav.short_term_stays": "Short-Term Stays",
    "nav.maintained_by_us": "Managed by Indian Homes",
    "nav.buy": "Buy",
    "nav.rent": "Rent",
    "nav.resale": "Resale",
    "nav.commercial": "Commercial",
    "nav.projects": "Projects",
    "nav.about": "About Us",
    "nav.contact": "Contact Us",
    "nav.post_property": "POST PROPERTY FREE",
    "nav.login": "Login",
    "nav.register": "Register",
    "nav.dashboard": "My Dashboard",
    "nav.insights": "Price Insights",
    "ai.search_placeholder": 'Ask AI: e.g. "2 BHK apartment under 50 lakhs in Electronic City"',
    "ai.search_btn": "AI Search",
    "sts.title": "Short-Term Stays in Bengaluru",
    "sts.subtitle": "Clean, comfortable hourly, day-use, and overnight rooms across all 5 Bengaluru zones.",
    "sts.request_booking": "Submit Booking Request",
    "sts.awaiting_confirmation": "Awaiting Confirmation",
    "lang.label": "Language",
  },
  kn: {
    "nav.home": "ಮುಖಪುಟ",
    "nav.short_term_stays": "ಅಲ್ಪಾವಧಿ ವಾಸ್ತವ್ಯ",
    "nav.maintained_by_us": "ನಮ್ಮ ನಿರ್ವಹಣೆ",
    "nav.buy": "ಖರೀದಿ",
    "nav.rent": "ಬಾಡಿಗೆ",
    "nav.resale": "ಮರುಮಾರಾಟ",
    "nav.commercial": "ವಾಣಿಜ್ಯ",
    "nav.projects": "ಪ್ರಾಜೆಕ್ಟ್‌ಗಳು",
    "nav.about": "ನಮ್ಮ ಬಗ್ಗೆ",
    "nav.contact": "ಸಂಪರ್ಕಿಸಿ",
    "nav.post_property": "ಉಚಿತ ಆಸ್ತಿ ಪ್ರಕಟಿಸಿ",
    "nav.login": "ಲಾಗಿನ್",
    "nav.register": "ನೋಂದಣಿ",
    "nav.dashboard": "ನನ್ನ ಡ್ಯಾಶ್‌ಬೋರ್ಡ್",
    "nav.insights": "ಬೆಲೆ ಮಾಹಿತಿ",
    "ai.search_placeholder": 'AI ಹುಡುಕಾಟ: ಉದಾ. "Electronic City ನಲ್ಲಿ 50 ಲಕ್ಷದೊಳಗೆ 2 BHK"',
    "ai.search_btn": "AI ಹುಡುಕಾಟ",
    "sts.title": "ಬೆಂಗಳೂರಿನಲ್ಲಿ ಅಲ್ಪಾವಧಿ ವಾಸ್ತವ್ಯ",
    "sts.subtitle": "ಬೆಂಗಳೂರಿನ ಎಲ್ಲಾ 5 ವಲಯಗಳಲ್ಲಿ ಗಂಟೆಗಳ, ದಿನದ ಮತ್ತು ರಾತ್ರಿಯ ಸ್ವಚ್ಛ ಕೊಠಡಿಗಳು.",
    "sts.request_booking": "ಬುಕಿಂಗ್ ವಿನಂತಿ ಸಲ್ಲಿಸಿ",
    "sts.awaiting_confirmation": "ದೃಢೀಕರಣಕ್ಕಾಗಿ ಕಾಯುತ್ತಿದೆ",
    "lang.label": "ಭಾಷೆ",
  },
  hi: {
    "nav.home": "होम",
    "nav.short_term_stays": "शॉर्ट-टर्म स्टे",
    "nav.maintained_by_us": "हमारे द्वारा प्रबंधित",
    "nav.buy": "खरीदें",
    "nav.rent": "किराया",
    "nav.resale": "रीसेल",
    "nav.commercial": "कमर्शियल",
    "nav.projects": "प्रोजेक्ट्स",
    "nav.about": "हमारे बारे में",
    "nav.contact": "संपर्क करें",
    "nav.post_property": "मुफ़्त प्रॉपर्टी पोस्ट करें",
    "nav.login": "लॉगिन",
    "nav.register": "रजिस्टर",
    "nav.dashboard": "मेरा डैशबोर्ड",
    "nav.insights": "कीमत की जानकारी",
    "ai.search_placeholder": 'AI खोज: जैसे "Electronic City में 50 लाख के अंदर 2 BHK"',
    "ai.search_btn": "AI खोज",
    "sts.title": "बेंगलुरु में शॉर्ट-टर्म स्टे",
    "sts.subtitle": "बेंगलुरु के सभी 5 ज़ोन में घंटे, दिन और रात के लिए स्वच्छ और आरामदायक कमरे।",
    "sts.request_booking": "बुकिंग अनुरोध सबमिट करें",
    "sts.awaiting_confirmation": "पुष्टि की प्रतीक्षा में",
    "lang.label": "भाषा",
  },
};

interface LanguageContextValue {
  lang: AppLang;
  setLang: (next: AppLang) => void;
  t: (key: string, fallback?: string) => string;
}

const LanguageContext = createContext<LanguageContextValue>({
  lang: "en",
  setLang: () => {},
  t: (k, f) => f || DICT.en[k] || k,
});

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<AppLang>("en");

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY) as AppLang | null;
      if (saved && (saved === "en" || saved === "kn" || saved === "hi")) {
        setLangState(saved);
      }
    } catch {
      // ignore storage errors
    }
  }, []);

  const setLang = (next: AppLang) => {
    setLangState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // ignore
    }
  };

  const t = (key: string, fallback?: string) => {
    return DICT[lang]?.[key] || DICT.en[key] || fallback || key;
  };

  return (
    <LanguageContext.Provider value={{ lang, setLang, t }}>
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage() {
  return useContext(LanguageContext);
}
