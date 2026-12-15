import { apiFetch } from "@/lib/api";

export interface BengaluruRegion {
  id: number;
  name: string;
  slug: string;
  description?: string;
  image_url?: string;
  latitude?: number;
  longitude?: number;
  property_count: number;
  locality_count: number;
  localities?: BengaluruLocality[];
}

export interface BengaluruLocality {
  id: number;
  locality: string;
  slug: string;
  pincode: string;
  city_id: number;
  city_name: string;
  region_id: number;
  region_name: string;
  region_slug: string;
  latitude?: number;
  longitude?: number;
  is_peripheral: boolean;
  is_popular: boolean;
  is_active: boolean;
  property_count: number;
}

const RECENT_KEY = "ih_blr_recent_locations";

export async function fetchBengaluruRegions(includeLocalities = false): Promise<BengaluruRegion[]> {
  return apiFetch(`/locations/bengaluru/regions?include_localities=${includeLocalities}`);
}

export async function fetchBengaluruLocalities(params?: {
  region_id?: number | string;
  region_slug?: string;
  q?: string;
  popular_only?: boolean;
  include_inactive?: boolean;
}): Promise<BengaluruLocality[]> {
  const qs = new URLSearchParams();
  if (params?.region_id) qs.set("region_id", String(params.region_id));
  if (params?.region_slug) qs.set("region_slug", params.region_slug);
  if (params?.q) qs.set("q", params.q);
  if (params?.popular_only) qs.set("popular_only", "true");
  if (params?.include_inactive) qs.set("include_inactive", "true");
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch(`/locations/bengaluru/localities${suffix}`);
}

export function getRecentLocations(): string[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = localStorage.getItem(RECENT_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

export function saveRecentLocation(name: string) {
  if (typeof window === "undefined" || !name.trim()) return;
  try {
    const prev = getRecentLocations().filter((x) => x.toLowerCase() !== name.toLowerCase());
    const next = [name.trim(), ...prev].slice(0, 6);
    localStorage.setItem(RECENT_KEY, JSON.stringify(next));
  } catch {
    // ignore storage quota
  }
}
