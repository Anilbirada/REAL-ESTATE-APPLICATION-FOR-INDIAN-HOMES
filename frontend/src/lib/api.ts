export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL !== undefined
    ? process.env.NEXT_PUBLIC_API_URL
    : process.env.NODE_ENV === "production"
    ? ""
    : "http://localhost:8001";
export const API_V1 = `${API_BASE}/api/v1`;

const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);
const NO_REFRESH_PREFIXES = ["/auth/refresh", "/auth/logout", "/otp/"];

// Lightweight client-side in-memory cache for anonymous public GETs (instant Back/Forward navigation)
const PUBLIC_GET_CACHE = new Map<string, { expiresAt: number; data: any }>();
const CACHEABLE_PUBLIC_PREFIXES = [
  "/homepage-bundle",
  "/site-config",
  "/locations/",
  "/properties/bengaluru",
  "/properties?",
  "/short-term-stays",
  "/property-management/plans",
  "/auth/mode",
];

export function clearPublicApiCache() {
  PUBLIC_GET_CACHE.clear();
}

export class ApiError extends Error {
  status: number;
  code: string;
  data: Record<string, any>;

  constructor(message: string, status: number, code = "API_ERROR", data: Record<string, any> = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.data = data;
  }
}

// Clear any legacy localStorage tokens from pre-cookie auth versions
if (typeof window !== "undefined") {
  try {
    window.localStorage.removeItem("ih_access_token");
    window.localStorage.removeItem("ih_refresh_token");
  } catch {
    // ignore storage access errors
  }
}

export function getCsrfToken(): string | null {
  if (typeof document === "undefined") return null;
  const match = document.cookie.match(/(?:^|;\s*)ih_csrf=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : null;
}

let inflightRefresh: Promise<boolean> | null = null;

async function tryRefreshSession(): Promise<boolean> {
  if (inflightRefresh) return inflightRefresh;
  inflightRefresh = (async () => {
    try {
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      const csrf = getCsrfToken();
      if (csrf) headers["X-CSRF-Token"] = csrf;
      const res = await fetch(`${API_V1}/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers,
        body: JSON.stringify({}),
        cache: "no-store",
      });
      return res.ok;
    } catch {
      return false;
    } finally {
      inflightRefresh = null;
    }
  })();
  return inflightRefresh;
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit & { auth?: boolean; _retried?: boolean } = {}
): Promise<T> {
  const { auth: _auth, _retried = false, headers: customHeaders, ...rest } = options;
  const method = (rest.method || "GET").toUpperCase();
  const headers: Record<string, string> = {
    ...(customHeaders as Record<string, string>),
  };

  if (!(rest.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  if (UNSAFE_METHODS.has(method)) {
    PUBLIC_GET_CACHE.clear();
    const csrf = getCsrfToken();
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }
  }

  const isPublicRead = method === "GET" && !_auth && !rest.cache;
  const canUseMemCache =
    isPublicRead && CACHEABLE_PUBLIC_PREFIXES.some((prefix) => path === prefix || path.startsWith(prefix));
  if (canUseMemCache) {
    const cached = PUBLIC_GET_CACHE.get(path);
    if (cached && cached.expiresAt > Date.now()) {
      return cached.data as T;
    }
  }

  const res = await fetch(`${API_V1}${path}`, {
    ...rest,
    method,
    headers,
    credentials: "include",
    cache: rest.cache || (isPublicRead ? "default" : "no-store"),
  });

  if (
    res.status === 401 &&
    !_retried &&
    Boolean(getCsrfToken()) &&
    !NO_REFRESH_PREFIXES.some((prefix) => path.startsWith(prefix))
  ) {
    const refreshed = await tryRefreshSession();
    if (refreshed) {
      return apiFetch<T>(path, { ...options, _retried: true });
    }
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    let code = "API_ERROR";
    let data: Record<string, any> = {};
    try {
      const parsed = await res.json();
      if (parsed && typeof parsed === "object") {
        data = parsed;
        if (typeof parsed.code === "string") code = parsed.code;
        if (typeof parsed.detail === "string") message = parsed.detail;
        else if (Array.isArray(parsed.detail)) {
          message = parsed.detail.map((d: any) => d.msg).join(", ");
        }
      }
    } catch {
      // ignore parse error
    }
    throw new ApiError(message, res.status, code, data);
  }

  if (res.status === 204) return undefined as T;
  const parsedBody = await res.json();
  if (canUseMemCache) {
    PUBLIC_GET_CACHE.set(path, { expiresAt: Date.now() + 45_000, data: parsedBody });
  }
  return parsedBody;
}

export function formatINR(amount: number): string {
  if (amount >= 10000000) return `₹${(amount / 10000000).toFixed(2)} Cr`;
  if (amount >= 100000) return `₹${(amount / 100000).toFixed(2)} Lakh`;
  return `₹${Math.round(amount).toLocaleString("en-IN")}`;
}

export function resolveImageUrl(url?: string | null): string {
  if (!url) return "/placeholder-property.svg";
  if (url.startsWith("http://") || url.startsWith("https://") || url.startsWith("/placeholder")) {
    return url;
  }
  if (url.startsWith("/uploads/")) return `${API_BASE}${url}`;
  return url;
}
