"use client";

import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import { apiFetch, clearPublicApiCache, getCsrfToken } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";

const AUTH_SYNC_STORAGE_KEY = "ih_auth_sync_event";

function broadcastAuthSync(type: "login" | "logout") {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(AUTH_SYNC_STORAGE_KEY, `${type}:${Date.now()}`);
  } catch {
    // ignore storage access errors
  }
}

export interface AuthUser {
  id: number;
  email?: string | null;
  full_name: string;
  phone?: string | null;
  role: string;
  role_display: string;
  is_active: boolean;
  is_verified: boolean;
  email_verified?: boolean;
  mobile_verified?: boolean;
  account_status?: string;
  is_suspended: boolean;
  is_demo?: boolean;
  preferred_language?: string | null;
  created_at?: string;
}

export interface OtpSendPayload {
  purpose: "login" | "register" | "change_mobile";
  mobile: string;
  country_code?: string;
  full_name?: string;
  email?: string;
  role?: string;
  terms_accepted?: boolean;
  terms_version?: string;
}

export interface OtpSendResponse {
  request_id: string;
  purpose: "login" | "register" | "change_mobile";
  masked_mobile: string;
  expires_in_seconds: number;
  resend_available_in_seconds: number;
  message: string;
}

export interface OtpVerifyResponse {
  authenticated: boolean;
  purpose: "login" | "register" | "change_mobile";
  is_new_user?: boolean;
  user: AuthUser;
  redirect_to?: string;
  message: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  authMode: "otp" | "password";
  wishlistIds: number[];
  compareIds: number[];
  unreadNotifications: number;
  sendOtp: (payload: OtpSendPayload) => Promise<OtpSendResponse>;
  resendOtp: (requestId: string) => Promise<OtpSendResponse>;
  verifyOtp: (requestId: string, otp: string) => Promise<OtpVerifyResponse>;
  loginWithPassword: (mobile: string, password: string, countryCode?: string) => Promise<AuthUser>;
  registerWithPassword: (payload: {
    full_name: string;
    mobile: string;
    country_code?: string;
    email?: string;
    password: string;
    confirm_password?: string;
    role?: string;
    terms_accepted: boolean;
    terms_version?: string;
  }) => Promise<AuthUser>;
  logout: () => Promise<void>;
  logoutAll: () => Promise<void>;
  refreshUserData: () => Promise<void>;
  toggleWishlist: (propertyId: number) => Promise<boolean>;
  toggleCompare: (propertyId: number) => Promise<boolean>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const { syncFromUserProfile } = useLanguage();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [authMode, setAuthMode] = useState<"otp" | "password">("otp");
  const [wishlistIds, setWishlistIds] = useState<number[]>([]);
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [unreadNotifications, setUnreadNotifications] = useState(0);

  const loadAccountExtras = useCallback(async () => {
    const [wl, cmp, notifs] = await Promise.allSettled([
      apiFetch("/wishlist", { auth: true }),
      apiFetch("/compare", { auth: true }),
      apiFetch("/notifications", { auth: true }),
    ]);
    if (wl.status === "fulfilled" && Array.isArray(wl.value)) {
      setWishlistIds(wl.value.map((p: any) => p.id));
    }
    if (cmp.status === "fulfilled" && Array.isArray(cmp.value)) {
      setCompareIds(cmp.value.map((p: any) => p.id));
    }
    if (notifs.status === "fulfilled" && notifs.value) {
      setUnreadNotifications(notifs.value.unread_count || 0);
    }
    const pendingWl = typeof window !== "undefined" ? sessionStorage.getItem("ih_pending_wishlist_id") : null;
    if (pendingWl) {
      sessionStorage.removeItem("ih_pending_wishlist_id");
      const propId = Number(pendingWl);
      if (propId > 0) {
        try {
          const res = await apiFetch(`/wishlist/${propId}`, { method: "POST", auth: true });
          if (res?.wishlisted) {
            setWishlistIds((prev) => Array.from(new Set([...prev, propId])));
          }
        } catch {
          // ignore
        }
      }
    }
  }, []);

  const refreshUserData = useCallback(async () => {
    // Fast-path for guests: if no session CSRF cookie exists, skip wasted /auth/me 401 round-trip
    if (typeof document !== "undefined" && !getCsrfToken()) {
      setUser(null);
      setWishlistIds([]);
      setCompareIds([]);
      setUnreadNotifications(0);
      setLoading(false);
      return;
    }
    try {
      const me = await apiFetch("/auth/me", { auth: true });
      setUser(me.user);
      if (me.user?.preferred_language) {
        syncFromUserProfile(me.user.preferred_language);
      }
      await loadAccountExtras();
    } catch {
      setUser(null);
      setWishlistIds([]);
      setCompareIds([]);
      setUnreadNotifications(0);
    } finally {
      setLoading(false);
    }
  }, [loadAccountExtras]);

  useEffect(() => {
    apiFetch<{ auth_mode: "otp" | "password" }>("/auth/mode")
      .then((res) => {
        if (res?.auth_mode === "password" || res?.auth_mode === "otp") {
          setAuthMode(res.auth_mode);
        }
      })
      .catch(() => {
        // default to otp
      });
    refreshUserData();

    // Multi-tab authentication synchronization (zero secrets stored)
    const onStorage = (e: StorageEvent) => {
      if (e.key === AUTH_SYNC_STORAGE_KEY && e.newValue) {
        clearPublicApiCache();
        if (e.newValue.startsWith("logout:")) {
          setUser(null);
          setWishlistIds([]);
          setCompareIds([]);
          setUnreadNotifications(0);
        } else {
          refreshUserData();
        }
      }
    };
    // Prevent stale protected UI if browser restores a page from bfcache after logout
    const onPageShow = (e: PageTransitionEvent) => {
      if (e.persisted) {
        refreshUserData();
      }
    };
    window.addEventListener("storage", onStorage);
    window.addEventListener("pageshow", onPageShow);
    return () => {
      window.removeEventListener("storage", onStorage);
      window.removeEventListener("pageshow", onPageShow);
    };
  }, [refreshUserData]);

  const sendOtp = async (payload: OtpSendPayload): Promise<OtpSendResponse> => {
    return apiFetch<OtpSendResponse>("/otp/send", {
      method: "POST",
      body: JSON.stringify({
        purpose: payload.purpose,
        mobile: payload.mobile.trim(),
        country_code: payload.country_code || "+91",
        full_name: payload.full_name?.trim() || undefined,
        email: payload.email?.trim() ? payload.email.trim().toLowerCase() : undefined,
        role: payload.role || "buyer",
        terms_accepted: payload.terms_accepted ?? false,
        terms_version: payload.terms_version || "2026.1",
      }),
    });
  };

  const resendOtp = async (requestId: string): Promise<OtpSendResponse> => {
    return apiFetch<OtpSendResponse>("/otp/resend", {
      method: "POST",
      body: JSON.stringify({ request_id: requestId }),
    });
  };

  const verifyOtp = async (requestId: string, otp: string): Promise<OtpVerifyResponse> => {
    const data = await apiFetch<OtpVerifyResponse>("/otp/verify", {
      method: "POST",
      body: JSON.stringify({
        request_id: requestId,
        otp: otp.trim(),
      }),
    });
    if (data.user) {
      clearPublicApiCache();
      setUser(data.user);
      broadcastAuthSync("login");
      await loadAccountExtras();
    }
    return data;
  };

  const loginWithPassword = async (mobile: string, password: string, countryCode = "+91"): Promise<AuthUser> => {
    const data = await apiFetch<{ user: AuthUser }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({
        mobile: mobile.trim(),
        country_code: countryCode,
        password,
      }),
    });
    if (data.user) {
      clearPublicApiCache();
      setUser(data.user);
      broadcastAuthSync("login");
      await loadAccountExtras();
    }
    return data.user;
  };

  const registerWithPassword = async (payload: {
    full_name: string;
    mobile: string;
    country_code?: string;
    email?: string;
    password: string;
    confirm_password?: string;
    role?: string;
    terms_accepted: boolean;
    terms_version?: string;
  }): Promise<AuthUser> => {
    const data = await apiFetch<{ user: AuthUser }>("/auth/register", {
      method: "POST",
      body: JSON.stringify({
        full_name: payload.full_name.trim(),
        mobile: payload.mobile.trim(),
        country_code: payload.country_code || "+91",
        email: payload.email?.trim() ? payload.email.trim().toLowerCase() : undefined,
        password: payload.password,
        confirm_password: payload.confirm_password,
        role: payload.role || "buyer",
        terms_accepted: payload.terms_accepted,
        terms_version: payload.terms_version || "2026.1",
      }),
    });
    if (data.user) {
      clearPublicApiCache();
      setUser(data.user);
      broadcastAuthSync("login");
      await loadAccountExtras();
    }
    return data.user;
  };

  const logout = async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST", body: JSON.stringify({}) });
    } catch {
      // ignore
    } finally {
      clearPublicApiCache();
      setUser(null);
      setWishlistIds([]);
      setCompareIds([]);
      setUnreadNotifications(0);
      broadcastAuthSync("logout");
    }
  };

  const logoutAll = async () => {
    try {
      await apiFetch("/auth/logout-all", { method: "POST", auth: true, body: JSON.stringify({}) });
    } catch {
      // ignore
    } finally {
      clearPublicApiCache();
      setUser(null);
      setWishlistIds([]);
      setCompareIds([]);
      setUnreadNotifications(0);
      broadcastAuthSync("logout");
    }
  };

  const toggleWishlist = async (propertyId: number) => {
    const res = await apiFetch(`/wishlist/${propertyId}`, { method: "POST", auth: true });
    setWishlistIds((prev) =>
      res.wishlisted ? Array.from(new Set([...prev, propertyId])) : prev.filter((id) => id !== propertyId)
    );
    return res.wishlisted;
  };

  const toggleCompare = async (propertyId: number) => {
    const res = await apiFetch(`/compare/${propertyId}`, { method: "POST", auth: true });
    setCompareIds((prev) =>
      res.compared ? Array.from(new Set([...prev, propertyId])) : prev.filter((id) => id !== propertyId)
    );
    return res.compared;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        authMode,
        wishlistIds,
        compareIds,
        unreadNotifications,
        sendOtp,
        resendOtp,
        verifyOtp,
        loginWithPassword,
        registerWithPassword,
        logout,
        logoutAll,
        refreshUserData,
        toggleWishlist,
        toggleCompare,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
