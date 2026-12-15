export type CategoryKey = "buy" | "rent" | "commercial" | "pg" | "plots" | "flatmate";

export interface SlideAsset {
  url: string;
  fallbackUrl?: string;
  title: string;
  isPurePhoto?: boolean;
}

/**
 * Centralized media configuration for INDIAN HOMES.
 * Uses optimized WebP versions of all 5 user-supplied hero assets with JPG fallbacks.
 */
export const SUPPLIED_HERO_SLIDES: SlideAsset[] = [
  {
    url: "/hero/slide-1-bengaluru-metro.webp",
    fallbackUrl: "/hero/slide-1-bengaluru-metro.jpg",
    title: "INDIAN HOMES — Bengaluru Metro & Skyline",
    isPurePhoto: false,
  },
  {
    url: "/hero/slide-2-family-home.webp",
    fallbackUrl: "/hero/slide-2-family-home.jpg",
    title: "INDIAN HOMES — Family Dream Home in Bengaluru",
    isPurePhoto: false,
  },
  {
    url: "/hero/slide-3-city-opportunities.webp",
    fallbackUrl: "/hero/slide-3-city-opportunities.jpg",
    title: "INDIAN HOMES — Bengaluru The City of Opportunities",
    isPurePhoto: false,
  },
  {
    url: "/hero/slide-4-luxury-villa.webp",
    fallbackUrl: "/hero/slide-4-luxury-villa.jpg",
    title: "INDIAN HOMES — Luxury Twilight Pool Villa",
    isPurePhoto: true,
  },
  {
    url: "/hero/slide-5-lalbagh-green.webp",
    fallbackUrl: "/hero/slide-5-lalbagh-green.jpg",
    title: "INDIAN HOMES — Garden City Green Living",
    isPurePhoto: true,
  },
];

export const CATEGORY_SLIDESHOWS: Record<CategoryKey, SlideAsset[]> = {
  buy: SUPPLIED_HERO_SLIDES,
  rent: [
    {
      url: "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?auto=format&fit=crop&w=1600&q=80",
      fallbackUrl: "/hero/slide-4-luxury-villa.jpg",
      title: "Furnished Rental Apartment Interior",
      isPurePhoto: true,
    },
    SUPPLIED_HERO_SLIDES[3],
    SUPPLIED_HERO_SLIDES[1],
  ],
  commercial: [
    SUPPLIED_HERO_SLIDES[2],
    {
      url: "https://images.unsplash.com/photo-1497366216548-37526070297c?auto=format&fit=crop&w=1600&q=80",
      fallbackUrl: "/hero/slide-1-bengaluru-metro.jpg",
      title: "Grade-A Corporate Office Interior",
      isPurePhoto: true,
    },
    SUPPLIED_HERO_SLIDES[0],
  ],
  pg: [
    {
      url: "https://images.unsplash.com/photo-1522708323590-d24dbb6b0267?auto=format&fit=crop&w=1600&q=80",
      fallbackUrl: "/hero/slide-2-family-home.jpg",
      title: "Modern PG & Co-Living Space",
      isPurePhoto: true,
    },
    {
      url: "https://images.unsplash.com/photo-1505691938895-1758d7feb511?auto=format&fit=crop&w=1600&q=80",
      fallbackUrl: "/hero/slide-2-family-home.jpg",
      title: "Furnished Co-Living Bedroom",
      isPurePhoto: true,
    },
    SUPPLIED_HERO_SLIDES[0],
  ],
  plots: [
    SUPPLIED_HERO_SLIDES[4],
    {
      url: "https://images.unsplash.com/photo-1500382017468-9049fed747ef?auto=format&fit=crop&w=1600&q=80",
      fallbackUrl: "/hero/slide-5-lalbagh-green.jpg",
      title: "Developed Residential Plots in Bengaluru",
      isPurePhoto: true,
    },
    SUPPLIED_HERO_SLIDES[2],
  ],
  flatmate: [
    {
      url: "https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?auto=format&fit=crop&w=1600&q=80",
      fallbackUrl: "/hero/slide-4-luxury-villa.jpg",
      title: "Modern Shared Apartment Living Room",
      isPurePhoto: true,
    },
    {
      url: "https://images.unsplash.com/photo-1554995207-c18c203602cb?auto=format&fit=crop&w=1600&q=80",
      fallbackUrl: "/hero/slide-2-family-home.jpg",
      title: "Shared Flatmate Accommodation",
      isPurePhoto: true,
    },
    SUPPLIED_HERO_SLIDES[1],
  ],
};
