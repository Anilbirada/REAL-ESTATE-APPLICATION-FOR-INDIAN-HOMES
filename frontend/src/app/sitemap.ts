import type { MetadataRoute } from "next";

export default function sitemap(): MetadataRoute.Sitemap {
  const base = process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000";
  const regions = ["north", "south", "east", "west", "central"];
  const topLocalities = [
    "whitefield", "indiranagar", "hsr-layout", "yelahanka", "jayanagar", "electronic-city",
    "hebbal", "sarjapur-road", "bellandur", "marathahalli", "jp-nagar", "banashankari",
    "rajajinagar", "vijayanagar", "rr-nagar", "mg-road", "malleshwaram", "ulsoor",
  ];
  return [
    { url: base, lastModified: new Date(), priority: 1.0 },
    { url: `${base}/properties`, lastModified: new Date(), priority: 0.9 },
    { url: `${base}/properties/bengaluru`, lastModified: new Date(), priority: 0.95 },
    { url: `${base}/projects`, lastModified: new Date(), priority: 0.9 },
    { url: `${base}/about`, lastModified: new Date(), priority: 0.8 },
    { url: `${base}/terms-and-conditions`, lastModified: new Date(), priority: 0.7 },
    { url: `${base}/post-property`, lastModified: new Date(), priority: 0.9 },
    { url: `${base}/advertise`, lastModified: new Date(), priority: 0.8 },
    { url: `${base}/agents`, lastModified: new Date(), priority: 0.8 },
    { url: `${base}/builders`, lastModified: new Date(), priority: 0.8 },
    { url: `${base}/contact`, lastModified: new Date(), priority: 0.7 },
    ...regions.map((r) => ({ url: `${base}/properties/bengaluru/${r}`, lastModified: new Date(), priority: 0.9 })),
    ...topLocalities.map((l) => ({ url: `${base}/properties/bengaluru/${l}`, lastModified: new Date(), priority: 0.85 })),
  ];
}
