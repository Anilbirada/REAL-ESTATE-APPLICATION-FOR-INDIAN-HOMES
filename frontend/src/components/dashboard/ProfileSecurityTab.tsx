"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, LogOut, Mail, ShieldCheck, Smartphone, User } from "lucide-react";
import { useAuth, OtpSendResponse } from "@/context/AuthContext";
import { apiFetch, ApiError } from "@/lib/api";
import MobileNumberInput, { isValidIndianMobile } from "@/components/auth/MobileNumberInput";
import OtpVerificationStep from "@/components/auth/OtpVerificationStep";

export default function ProfileSecurityTab() {
  const { user, sendOtp, resendOtp, verifyOtp, refreshUserData, logout, logoutAll } = useAuth();
  const router = useRouter();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [email, setEmail] = useState(user?.email || "");
  const [profileBusy, setProfileBusy] = useState(false);
  const [profileMsg, setProfileMsg] = useState("");
  const [profileErr, setProfileErr] = useState("");

  // Email OTP verification state
  const [emailOtpReqId, setEmailOtpReqId] = useState("");
  const [emailOtpCode, setEmailOtpCode] = useState("");
  const [emailOtpBusy, setEmailOtpBusy] = useState(false);
  const [emailOtpMsg, setEmailOtpMsg] = useState("");
  const [emailOtpErr, setEmailOtpErr] = useState("");

  // Mobile change OTP state
  const [editingMobile, setEditingMobile] = useState(false);
  const [newMobile, setNewMobile] = useState("");
  const [challenge, setChallenge] = useState<OtpSendResponse | null>(null);
  const [otp, setOtp] = useState("");
  const [cooldownSec, setCooldownSec] = useState(60);
  const [expirySec, setExpirySec] = useState(300);
  const [mobileBusy, setMobileBusy] = useState(false);
  const [mobileErr, setMobileErr] = useState("");
  const [mobileErrCode, setMobileErrCode] = useState("");
  const [mobileMsg, setMobileMsg] = useState("");

  if (!user) return null;

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setProfileErr("");
    setProfileMsg("");
    setProfileBusy(true);
    try {
      await apiFetch("/auth/me", {
        method: "PUT",
        auth: true,
        body: JSON.stringify({
          full_name: fullName.trim(),
          email: email.trim() || undefined,
        }),
      });
      await refreshUserData();
      setProfileMsg("Profile details saved.");
    } catch (err: any) {
      setProfileErr(err?.message || "Failed to update profile.");
    } finally {
      setProfileBusy(false);
    }
  };

  const handleSendEmailOtp = async () => {
    setEmailOtpErr("");
    setEmailOtpMsg("");
    if (!email.trim() || !email.includes("@")) {
      setEmailOtpErr("Please enter a valid email address first.");
      return;
    }
    setEmailOtpBusy(true);
    try {
      const res = await apiFetch("/otp/email/send", {
        method: "POST",
        auth: true,
        body: JSON.stringify({ email: email.trim(), purpose: "verify_contact_email" }),
      });
      setEmailOtpReqId(res.request_id);
      setEmailOtpMsg(res.message || "Verification OTP sent to your email.");
    } catch (err: any) {
      setEmailOtpErr(err?.message || "Unable to send email OTP.");
    } finally {
      setEmailOtpBusy(false);
    }
  };

  const handleVerifyEmailOtp = async () => {
    if (!emailOtpReqId || emailOtpCode.trim().length !== 6) {
      setEmailOtpErr("Enter the 6-digit OTP sent to your email.");
      return;
    }
    setEmailOtpErr("");
    setEmailOtpMsg("");
    setEmailOtpBusy(true);
    try {
      const res = await apiFetch("/otp/email/verify", {
        method: "POST",
        auth: true,
        body: JSON.stringify({ request_id: emailOtpReqId, otp: emailOtpCode.trim() }),
      });
      setEmailOtpMsg(res.message || "Email verified successfully!");
      setEmailOtpReqId("");
      setEmailOtpCode("");
      await refreshUserData();
    } catch (err: any) {
      setEmailOtpErr(err?.message || "Invalid or expired email OTP.");
    } finally {
      setEmailOtpBusy(false);
    }
  };

  const handleSendMobileOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    setMobileErr("");
    setMobileErrCode("");
    setMobileMsg("");
    if (!isValidIndianMobile(newMobile)) {
      setMobileErr("Please enter a valid 10-digit Indian mobile number.");
      return;
    }
    setMobileBusy(true);
    try {
      const res = await sendOtp({
        purpose: "change_mobile",
        mobile: newMobile,
        country_code: "+91",
      });
      setChallenge(res);
      setOtp("");
      setCooldownSec(res.resend_available_in_seconds || 60);
      setExpirySec(res.expires_in_seconds || 300);
      setMobileMsg(res.message);
    } catch (err: any) {
      if (err instanceof ApiError) {
        setMobileErrCode(err.code);
        setMobileErr(err.message);
      } else {
        setMobileErr(err?.message || "Unable to send verification OTP.");
      }
    } finally {
      setMobileBusy(false);
    }
  };

  const handleResendMobileOtp = async () => {
    if (!challenge || mobileBusy) return;
    setMobileErr("");
    setMobileBusy(true);
    try {
      const res = await resendOtp(challenge.request_id);
      setChallenge(res);
      setOtp("");
      setCooldownSec(res.resend_available_in_seconds || 60);
      setExpirySec(res.expires_in_seconds || 300);
      setMobileMsg("Fresh OTP sent to your new mobile number.");
    } catch (err: any) {
      setMobileErr(err?.message || "Could not resend OTP.");
    } finally {
      setMobileBusy(false);
    }
  };

  const handleVerifyMobileOtp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!challenge) return;
    setMobileErr("");
    setMobileBusy(true);
    try {
      const res = await verifyOtp(challenge.request_id, otp);
      setMobileMsg(res.message || "Mobile number updated successfully.");
      setChallenge(null);
      setEditingMobile(false);
      setNewMobile("");
      setOtp("");
      await refreshUserData();
    } catch (err: any) {
      setMobileErr(err?.message || "Invalid or expired OTP.");
    } finally {
      setMobileBusy(false);
    }
  };

  const handleReauth = async () => {
    await logout();
    router.push("/login?next=/dashboard?tab=profile");
  };

  const handleLogoutAll = async () => {
    await logoutAll();
    router.push("/login");
  };

  return (
    <div className="space-y-6">
      {/* Basic Profile */}
      <div className="card-premium p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-xl font-extrabold text-[var(--color-text)]">My Profile</h2>
            <p className="text-xs text-[var(--color-text-muted)]">
              Manage your personal contact information. Email is optional and never used as a password.
            </p>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-3 py-1 text-xs font-bold text-blue-700">
            {user.role_display}
          </span>
        </div>

        <form onSubmit={handleSaveProfile} className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="text-xs font-bold text-[var(--color-text-muted)]">Full Name</label>
            <div className="relative mt-1">
              <User className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
              <input
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="input-premium pl-9"
              />
            </div>
          </div>

          <div>
            <label className="text-xs font-bold text-[var(--color-text-muted)]">
              Email Address (Optional)
            </label>
            <div className="relative mt-1">
              <Mail className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-slate-400" />
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Optional contact email"
                className="input-premium pl-9"
              />
            </div>
          </div>

          {profileMsg && (
            <p className="sm:col-span-2 text-xs font-semibold text-emerald-700">{profileMsg}</p>
          )}
          {profileErr && (
            <p role="alert" className="sm:col-span-2 text-xs font-semibold text-rose-600">{profileErr}</p>
          )}

          <div className="sm:col-span-2 flex flex-wrap items-center gap-3">
            <button type="submit" disabled={profileBusy} className="btn-gradient-primary !py-2.5 text-xs">
              {profileBusy ? "Saving..." : "Save Profile"}
            </button>
            {user.email_verified ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-3 py-1 text-xs font-bold text-emerald-700">
                <CheckCircle2 className="h-3.5 w-3.5" /> Email Verified
              </span>
            ) : (
              <button
                type="button"
                disabled={emailOtpBusy}
                onClick={handleSendEmailOtp}
                data-testid="send-email-otp-btn"
                className="btn-outline-light !py-2 text-xs font-bold"
              >
                {emailOtpBusy ? "Sending Email OTP..." : "Verify Email with OTP"}
              </button>
            )}
          </div>

          {emailOtpReqId && (
            <div className="sm:col-span-2 flex flex-wrap items-center gap-2 rounded-xl border border-blue-200 bg-blue-50/70 p-3">
              <input
                type="text"
                inputMode="numeric"
                maxLength={6}
                value={emailOtpCode}
                onChange={(e) => setEmailOtpCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                placeholder="Enter 6-digit Email OTP"
                className="input-premium !w-48 !py-2 text-xs font-bold tracking-widest"
              />
              <button
                type="button"
                disabled={emailOtpBusy}
                onClick={handleVerifyEmailOtp}
                className="btn-gradient-primary !py-2 text-xs"
              >
                Verify Email OTP
              </button>
            </div>
          )}
          {emailOtpMsg && <p className="sm:col-span-2 text-xs font-semibold text-emerald-700">{emailOtpMsg}</p>}
          {emailOtpErr && <p role="alert" className="sm:col-span-2 text-xs font-semibold text-rose-600">{emailOtpErr}</p>}
        </form>
      </div>

      {/* Verified Mobile Number & OTP Change */}
      <div className="card-premium p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="flex items-center gap-2 text-lg font-extrabold text-[var(--color-text)]">
              <Smartphone className="h-5 w-5 text-blue-700" /> Registered Mobile Number
            </h3>
            <p className="mt-1 flex items-center gap-2 text-sm font-bold text-slate-800">
              <span>{user.phone || "Not set"}</span>
              {user.mobile_verified && (
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-bold text-emerald-700">
                  <CheckCircle2 className="h-3.5 w-3.5" /> Verified
                </span>
              )}
            </p>
          </div>
          {!editingMobile && (
            <button
              type="button"
              onClick={() => {
                setEditingMobile(true);
                setMobileErr("");
                setMobileErrCode("");
                setMobileMsg("");
              }}
              className="btn-outline-light !py-2 text-xs"
            >
              Change Mobile Number
            </button>
          )}
        </div>

        {mobileMsg && !challenge && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-semibold text-emerald-800">
            {mobileMsg}
          </div>
        )}

        {editingMobile && !challenge && (
          <form onSubmit={handleSendMobileOtp} className="space-y-4 rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
            <MobileNumberInput
              id="new-mobile-input"
              label="New Mobile Number"
              value={newMobile}
              onChange={setNewMobile}
              disabled={mobileBusy}
            />
            {mobileErr && (
              <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-semibold text-rose-700">
                <p>{mobileErr}</p>
                {mobileErrCode === "REAUTH_REQUIRED" && (
                  <button
                    type="button"
                    onClick={handleReauth}
                    className="mt-2 inline-flex font-bold text-blue-800 underline"
                  >
                    Sign in again to continue →
                  </button>
                )}
              </div>
            )}
            <div className="flex flex-wrap gap-2.5">
              <button type="submit" disabled={mobileBusy} className="btn-gradient-primary !py-2 text-xs">
                {mobileBusy ? "Sending OTP..." : "Send OTP to New Number"}
              </button>
              <button
                type="button"
                onClick={() => {
                  setEditingMobile(false);
                  setMobileErr("");
                  setNewMobile("");
                }}
                className="btn-outline-light !py-2 text-xs"
              >
                Cancel
              </button>
            </div>
          </form>
        )}

        {editingMobile && challenge && (
          <div className="rounded-2xl border border-blue-100 bg-white p-5">
            <OtpVerificationStep
              maskedMobile={challenge.masked_mobile}
              otp={otp}
              onOtpChange={setOtp}
              onVerify={handleVerifyMobileOtp}
              onResend={handleResendMobileOtp}
              onChangeMobile={() => {
                setChallenge(null);
                setOtp("");
                setMobileErr("");
              }}
              initialCooldownSeconds={cooldownSec}
              initialExpirySeconds={expirySec}
              submitLabel="Verify & Update Mobile"
              busy={mobileBusy}
              error={mobileErr}
              successMsg={mobileMsg}
            />
          </div>
        )}
      </div>

      {/* Session Security */}
      <div className="card-premium p-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="flex items-center gap-2 text-base font-extrabold text-[var(--color-text)]">
            <ShieldCheck className="h-5 w-5 text-amber-600" /> Active Sessions
          </h3>
          <p className="mt-1 text-xs text-[var(--color-text-muted)]">
            Sign out of Indian Homes Properties on all browsers and devices immediately.
          </p>
        </div>
        <button
          type="button"
          onClick={handleLogoutAll}
          className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2 text-xs font-bold text-rose-700 transition hover:bg-rose-100"
        >
          <LogOut className="h-4 w-4" /> Log Out From All Devices
        </button>
      </div>
    </div>
  );
}
