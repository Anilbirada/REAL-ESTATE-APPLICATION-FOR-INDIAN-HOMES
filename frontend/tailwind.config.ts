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
        brand: {
          blue: "#1D4ED8",
          royal: "#2563EB",
          purple: "#7C3AED",
          cyan: "#06B6D4",
          orange: "#F97316",
          emerald: "#10B981",
          gold: "#B87A35",
        },
        surface: {
          primary: "#FFFFFF",
          secondary: "#F8FAFC",
          muted: "#F1F5F9",
        },
      },
      boxShadow: {
        card: "0 4px 20px -2px rgba(15, 23, 42, 0.06), 0 2px 6px -2px rgba(15, 23, 42, 0.04)",
        "card-hover": "0 16px 32px -6px rgba(37, 99, 235, 0.14), 0 6px 14px -4px rgba(15, 23, 42, 0.06)",
      },
      fontFamily: {
        sans: ["var(--font-plus-jakarta)", "Inter", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};

export default config;
