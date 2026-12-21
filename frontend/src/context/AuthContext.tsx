"use client";

import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import { apiFetch } from "@/lib/api";

export interface AuthUser {
  id: number;
  email?: string | null;
  full_name: string;
  phone?: string;
  role: string;
  role_display: string;
  is_active: boolean;
  is_verified: boolean;
  is_suspended: boolean;
  is_demo?: boolean;
}

export interface LoginChallenge {
  otp_required: boolean;
  challenge_token?: string | null;
  channel?: "sms" | "email" | null;
  masked_email?: string | null;
  masked_mobile?: string | null;
  email_verified: boolean;
  mobile_verified: boolean;
  cooldown_seconds: number;
  expires_in_seconds: number;
  message: string;
  access_token?: string | null;
  refresh_token?: string | null;
  user?: AuthUser | null;
}

export interface RegisterChallenge {
  otp_required?: boolean;
  account_activated?: boolean;
  registration_token?: string | null;
  masked_email?: string | null;
  masked_mobile: string;
  email_verified: boolean;
  mobile_verified: boolean;
  cooldown_seconds: number;
  expires_in_seconds: number;
  message: string;
}

export interface OtpOnlySendResponse {
  sent: boolean;
  masked_mobile: string;
  is_existing_user: boolean;
  cooldown_seconds: number;
  expires_in_seconds: number;
  message: string;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  wishlistIds: number[];
  compareIds: number[];
  unreadNotifications: number;
  sendOtpOnly: (phone: string, countryCode?: string) => Promise<OtpOnlySendResponse>;
  verifyOtpOnly: (payload: {
    phone: string;
    country_code?: string;
    otp_code: string;
    full_name?: string;
    role?: string;
    terms_accepted?: boolean;
    terms_version?: string;
  }) => Promise<AuthUser>;
  login: (identifier: string, password: string, countryCode?: string) => Promise<LoginChallenge>;
  verifyLoginOtp: (challengeToken: string, otpCode: string, channel: "sms" | "email") => Promise<AuthUser>;
  resendLoginOtp: (challengeToken: string, channel: "sms" | "email") => Promise<{ cooldown_seconds: number; message: string }>;
  register: (payload: {
    email?: string;
    full_name: string;
    phone: string;
    country_code?: string;
    password: string;
    confirm_password?: string;
    role: string;
    terms_accepted?: boolean;
    terms_version?: string;
  }) => Promise<RegisterChallenge>;
  logout: () => Promise<void>;
  refreshUserData: () => Promise<void>;
  toggleWishlist: (propertyId: number) => Promise<boolean>;
  toggleCompare: (propertyId: number) => Promise<boolean>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [wishlistIds, setWishlistIds] = useState<number[]>([]);
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [unreadNotifications, setUnreadNotifications] = useState(0);

  const refreshUserData = useCallback(async () => {
    const token = typeof window !== "undefined" ? localStorage.getItem("ih_access_token") : null;
    if (!token) {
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
      // Complete any pending wishlist action initiated before login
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
    } catch {
      // Attempt silent refresh before clearing session
      const refreshTok = typeof window !== "undefined" ? localStorage.getItem("ih_refresh_token") : null;
      if (refreshTok) {
        try {
          const refreshed = await apiFetch("/auth/refresh", {
            method: "POST",
            body: JSON.stringify({ refresh_token: refreshTok }),
          });
          localStorage.setItem("ih_access_token", refreshed.access_token);
          localStorage.setItem("ih_refresh_token", refreshed.refresh_token);
          setUser(refreshed.user);
          const wl = await apiFetch("/wishlist", { auth: true }).catch(() => []);
          if (Array.isArray(wl)) setWishlistIds(wl.map((p: any) => p.id));
          return;
        } catch {
          // refresh failed; fall through to clear tokens
        }
      }
      localStorage.removeItem("ih_access_token");
      localStorage.removeItem("ih_refresh_token");
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUserData();
  }, [refreshUserData]);

  const sendOtpOnly = async (phone: string, countryCode = "+91"): Promise<OtpOnlySendResponse> => {
    return apiFetch("/auth/otp-login/send", {
      method: "POST",
      body: JSON.stringify({
        phone: phone.trim(),
        country_code: countryCode,
      }),
    });
  };

  const verifyOtpOnly = async (payload: {
    phone: string;
    country_code?: string;
    otp_code: string;
    full_name?: string;
    role?: string;
    terms_accepted?: boolean;
    terms_version?: string;
  }): Promise<AuthUser> => {
    const data = await apiFetch("/auth/otp-login/verify", {
      method: "POST",
      body: JSON.stringify({
        phone: payload.phone.trim(),
        country_code: payload.country_code || "+91",
        otp_code: payload.otp_code.trim(),
        full_name: payload.full_name?.trim() || undefined,
        role: payload.role || "buyer",
        terms_accepted: payload.terms_accepted ?? false,
        terms_version: payload.terms_version || "2026.1",
      }),
    });
    localStorage.setItem("ih_access_token", data.access_token);
    localStorage.setItem("ih_refresh_token", data.refresh_token);
    setUser(data.user);
    await refreshUserData();
    return data.user;
  };

  const login = async (identifier: string, password: string, countryCode = "+91"): Promise<LoginChallenge> => {
    const clean = identifier.trim();
    const payload: Record<string, string> = { password };
    if (clean.includes("@")) {
      payload.email = clean.toLowerCase();
    } else {
      payload.phone = clean;
      payload.country_code = countryCode;
    }
    const data: LoginChallenge = await apiFetch("/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    if (!data.otp_required && data.access_token && data.refresh_token && data.user) {
      localStorage.setItem("ih_access_token", data.access_token);
      localStorage.setItem("ih_refresh_token", data.refresh_token);
      setUser(data.user);
      await refreshUserData();
    }
    return data;
  };

  const verifyLoginOtp = async (
    challengeToken: string,
    otpCode: string,
    channel: "sms" | "email"
  ): Promise<AuthUser> => {
    const data = await apiFetch("/auth/login/verify-otp", {
      method: "POST",
      body: JSON.stringify({
        challenge_token: challengeToken,
        otp_code: otpCode.trim(),
        channel,
      }),
    });
    localStorage.setItem("ih_access_token", data.access_token);
    localStorage.setItem("ih_refresh_token", data.refresh_token);
    setUser(data.user);
    await refreshUserData();
    return data.user;
  };

  const resendLoginOtp = async (challengeToken: string, channel: "sms" | "email") => {
    return apiFetch("/auth/login/resend-otp", {
      method: "POST",
      body: JSON.stringify({
        challenge_token: challengeToken,
        channel,
      }),
    });
  };

  const register = async (payload: {
    email?: string;
    full_name: string;
    phone: string;
    country_code?: string;
    password: string;
    confirm_password?: string;
    role: string;
    terms_accepted?: boolean;
    terms_version?: string;
  }): Promise<RegisterChallenge> => {
    return apiFetch("/auth/register", {
      method: "POST",
      body: JSON.stringify({
        ...payload,
        email: payload.email ? payload.email.trim().toLowerCase() : undefined,
        full_name: payload.full_name.trim(),
        phone: payload.phone.trim(),
        country_code: payload.country_code || "+91",
        terms_accepted: payload.terms_accepted ?? true,
        terms_version: payload.terms_version || "2026.1",
      }),
    });
  };

  const logout = async () => {
    try {
      const refresh_token = localStorage.getItem("ih_refresh_token");
      await apiFetch("/auth/logout", {
        method: "POST",
        auth: true,
        body: JSON.stringify({ refresh_token: refresh_token || "" }),
      });
    } catch {
      // ignore
    } finally {
      localStorage.removeItem("ih_access_token");
      localStorage.removeItem("ih_refresh_token");
      setUser(null);
      setWishlistIds([]);
      setCompareIds([]);
      setUnreadNotifications(0);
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
        wishlistIds,
        compareIds,
        unreadNotifications,
        sendOtpOnly,
        verifyOtpOnly,
        login,
        verifyLoginOtp,
        resendLoginOtp,
        register,
        logout,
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
