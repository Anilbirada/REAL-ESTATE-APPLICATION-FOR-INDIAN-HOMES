"use client";

import React, { createContext, useContext, useEffect, useState } from "react";

export type ThemeId = "luxury-blue-gold" | "minimal-white" | "dark-luxury" | "fresh-green";

export interface ThemeMeta {
  id: ThemeId;
  name: string;
  shortName: string;
  description: string;
  isDark: boolean;
  swatches: [string, string, string]; // [primary, accent, background]
}

export const THEMES: ThemeMeta[] = [
  {
    id: "luxury-blue-gold",
    name: "Luxury Blue & Gold",
    shortName: "Blue & Gold",
    description: "Royal Navy Blue, Champagne Gold highlights & Soft Ivory surfaces",
    isDark: false,
    swatches: ["#0F2952", "#C8A24A", "#FAF8F3"],
  },
  {
    id: "minimal-white",
    name: "Modern Minimal White",
    shortName: "Minimal White",
    description: "Clean pure white canvas, Professional Blue accents & crisp typography",
    isDark: false,
    swatches: ["#2563EB", "#60A5FA", "#FFFFFF"],
  },
  {
    id: "dark-luxury",
    name: "Dark Luxury",
    shortName: "Dark Luxury",
    description: "Deep Charcoal, Midnight Slate, Premium Gold & Royal Purple glow",
    isDark: true,
    swatches: ["#0E1117", "#E2B857", "#7C3AED"],
  },
  {
    id: "fresh-green",
    name: "Fresh Green & White",
    shortName: "Fresh Green",
    description: "Emerald & Forest Green accents with Light Mint welcoming surfaces",
    isDark: false,
    swatches: ["#059669", "#065F46", "#ECFDF5"],
  },
];

export const DEFAULT_THEME: ThemeId = "luxury-blue-gold";
export const THEME_STORAGE_KEY = "indian_homes_theme";

const VALID_THEME_IDS = new Set<ThemeId>(THEMES.map((t) => t.id));

export function isValidTheme(value: unknown): value is ThemeId {
  return typeof value === "string" && VALID_THEME_IDS.has(value as ThemeId);
}

interface ThemeContextValue {
  theme: ThemeId;
  themeMeta: ThemeMeta;
  setTheme: (next: ThemeId) => void;
  themes: ThemeMeta[];
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: DEFAULT_THEME,
  themeMeta: THEMES[0],
  setTheme: () => {},
  themes: THEMES,
});

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setThemeState] = useState<ThemeId>(DEFAULT_THEME);

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
      const initial: ThemeId = isValidTheme(saved) ? saved : DEFAULT_THEME;
      setThemeState(initial);
      document.documentElement.setAttribute("data-theme", initial);
    } catch {
      document.documentElement.setAttribute("data-theme", DEFAULT_THEME);
    }
  }, []);

  const setTheme = (next: ThemeId) => {
    const safeTheme = isValidTheme(next) ? next : DEFAULT_THEME;
    setThemeState(safeTheme);
    if (typeof document !== "undefined") {
      document.documentElement.setAttribute("data-theme", safeTheme);
    }
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, safeTheme);
    } catch {
      // Ignore storage quota / private mode errors
    }
  };

  const themeMeta = THEMES.find((t) => t.id === theme) || THEMES[0];

  return (
    <ThemeContext.Provider value={{ theme, themeMeta, setTheme, themes: THEMES }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  return useContext(ThemeContext);
}
