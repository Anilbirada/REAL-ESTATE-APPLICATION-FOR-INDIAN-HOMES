import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      screens: {
        "3xl": "1920px",
        tv: "2560px",
      },
      colors: {
        theme: {
          primary: "var(--color-primary)",
          secondary: "var(--color-secondary)",
          accent: "var(--color-accent)",
          bg: "var(--color-background)",
          surface: "var(--color-surface)",
          card: "var(--color-card)",
          text: "var(--color-text)",
          muted: "var(--color-text-muted)",
          border: "var(--color-border)",
        },
        brand: {
          blue: "#1D4ED8",
          royal: "#2563EB",
          purple: "#7C3AED",
          cyan: "#06B6D4",
          orange: "#F97316",
          emerald: "#10B981",
          gold: "#C8A24A",
        },
        surface: {
          primary: "#FFFFFF",
          secondary: "#F8FAFC",
          muted: "#F1F5F9",
        },
      },
      boxShadow: {
        card: "0 4px 20px -2px rgba(15, 23, 42, 0.07), 0 2px 6px -2px rgba(15, 23, 42, 0.04)",
        "card-hover": "0 16px 32px -6px rgba(37, 99, 235, 0.16), 0 6px 14px -4px rgba(15, 23, 42, 0.08)",
      },
      fontFamily: {
        sans: ["var(--font-plus-jakarta)", "Inter", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};

export default config;
