"use client";

import React from "react";
import Link from "next/link";
import {
  CheckCircle2,
  Eye,
  Building2,
  PlusCircle,
  LayoutDashboard,
  MapPin,
  Calendar,
  Hash,
  UserCheck,
  Clock,
} from "lucide-react";
import { resolveImageUrl } from "@/lib/api";
import { useLanguage } from "@/context/LanguageContext";

interface Props {
  property: any;
  onPostAnother: () => void;
}

export default function PostSuccessScreen({ property, onPostAnother }: Props) {
  const { t } = useLanguage();
  const isPending = property.status === "pending_approval";
  const isPublished = property.status === "published" || property.status === "verified";
  const submittedDate = property.created_at
    ? new Date(property.created_at).toLocaleString("en-IN", {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : new Date().toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });

  const contact = property.public_contact;

  return (
    <div className="min-h-screen bg-[var(--color-surface)] py-12">
      <div className="mx-auto max-w-3xl px-4 sm:px-6">
        <div className="card-premium overflow-hidden">
          {/* Celebratory Header */}
          <div
            className="px-6 py-8 text-center text-white sm:px-10"
            style={{
              backgroundImage: "linear-gradient(135deg, var(--color-btn-from), var(--color-btn-via))",
            }}
          >
            <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-white/20 backdrop-blur-sm ring-4 ring-white/30">
              <CheckCircle2 className="h-10 w-10 text-white" />
            </div>
            <h1 className="mt-4 text-2xl font-extrabold sm:text-3xl">
              🎉 {t("properties.congratsHeading")}
            </h1>
            <p className="mx-auto mt-2 max-w-xl text-sm text-white/90">
              {t("properties.congratsSubtext")}
            </p>
          </div>

          <div className="p-6 sm:p-8 space-y-6">
            {/* Status-Aware Notice */}
            {isPending ? (
              <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm font-semibold text-amber-900">
                <Clock className="h-5 w-5 shrink-0 text-amber-600 mt-0.5" />
                <div>
                  <p className="font-extrabold">Status: Pending Admin Approval</p>
                  <p className="mt-0.5 text-xs font-medium text-amber-800">
                    Your property has been submitted successfully and is awaiting admin approval. You can track its status under My Properties.
                  </p>
                </div>
              </div>
            ) : isPublished ? (
              <div className="flex items-start gap-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm font-semibold text-emerald-900">
                <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-600 mt-0.5" />
                <div>
                  <p className="font-extrabold">
                    Status: {property.status === "verified" ? "Verified & Live" : "Published & Live"}
                  </p>
                  <p className="mt-0.5 text-xs font-medium text-emerald-800">
                    Your Bengaluru property is now saved in our database and visible to buyers and tenants. You can edit or manage it anytime under My Properties.
                  </p>
                </div>
              </div>
            ) : (
              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm font-semibold text-slate-800">
                Status: <span className="uppercase">{property.status}</span>
              </div>
            )}

            {/* Property Preview Card */}
            <div
              className="flex flex-col gap-4 rounded-2xl border p-4 sm:flex-row sm:items-center"
              style={{ borderColor: "var(--color-border)", backgroundColor: "var(--color-surface)" }}
            >
              <img
                src={resolveImageUrl(property.primary_image)}
                alt={property.title}
                onError={(e) => {
                  (e.currentTarget as HTMLImageElement).src = "/placeholder-property.svg";
                }}
                className="h-32 w-full rounded-xl object-cover sm:h-28 sm:w-40 shrink-0"
              />
              <div className="min-w-0 flex-1 space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="inline-flex items-center gap-1 rounded-full bg-blue-100 px-2.5 py-0.5 text-[11px] font-bold text-blue-800">
                    <Hash className="h-3 w-3" /> {property.property_code}
                  </span>
                  <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold capitalize text-emerald-800">
                    {property.status?.replace(/_/g, " ")}
                  </span>
                  {property.images?.length > 0 && (
                    <span className="rounded-full bg-slate-200 px-2.5 py-0.5 text-[11px] font-bold text-slate-700">
                      {property.images.length} Photo{property.images.length > 1 ? "s" : ""} Saved
                    </span>
                  )}
                </div>
                <h2 className="text-lg font-extrabold text-[var(--color-text)] truncate">{property.title}</h2>
                <p className="text-base font-extrabold text-[var(--color-primary)]">{property.price_display}</p>
                <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-[var(--color-text-muted)]">
                  <span className="inline-flex items-center gap-1">
                    <MapPin className="h-3.5 w-3.5" /> {property.locality}, {property.region_name}, Bengaluru ({property.pincode})
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Calendar className="h-3.5 w-3.5" /> {submittedDate}
                  </span>
                </div>
                {contact && (
                  <p className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-700 pt-0.5">
                    <UserCheck className="h-3.5 w-3.5 text-blue-600" />
                    {contact.display_label} ({contact.role_subtitle})
                  </p>
                )}
              </div>
            </div>

            {/* Required Success Actions */}
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <Link href="/dashboard?tab=properties" className="btn-gradient-primary justify-center">
                <Building2 className="h-4 w-4" /> {t("properties.viewMyProperties")}
              </Link>
              <Link href={`/property/${property.slug}`} className="btn-outline-light justify-center">
                <Eye className="h-4 w-4" /> {t("properties.viewPropertyDetails")}
              </Link>
              <button type="button" onClick={onPostAnother} className="btn-outline-light justify-center">
                <PlusCircle className="h-4 w-4" /> {t("properties.postAnotherProperty")}
              </button>
              <Link href="/dashboard" className="btn-outline-light justify-center">
                <LayoutDashboard className="h-4 w-4" /> {t("properties.goToDashboard")}
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
