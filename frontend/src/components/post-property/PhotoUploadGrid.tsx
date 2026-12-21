"use client";

import React, { useRef, useState } from "react";
import { Camera, ChevronLeft, ChevronRight, Star, Trash2, AlertCircle } from "lucide-react";

const MAX_PHOTOS = 20;
const MAX_FILE_MB = 10;
const ALLOWED_MIME = new Set(["image/jpeg", "image/jpg", "image/png", "image/webp", "image/gif", "image/avif"]);

interface Props {
  files: File[];
  previewUrls: string[];
  uploadProgress?: { done: number; total: number } | null;
  onAddFiles: (newFiles: File[], newUrls: string[]) => void;
  onRemoveAt: (idx: number) => void;
  onMove: (idx: number, dir: -1 | 1) => void;
  onSetPrimary: (idx: number) => void;
}

export default function PhotoUploadGrid({
  files,
  previewUrls,
  uploadProgress,
  onAddFiles,
  onRemoveAt,
  onMove,
  onSetPrimary,
}: Props) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [photoError, setPhotoError] = useState("");

  const handleSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    setPhotoError("");
    const incoming = Array.from(e.target.files || []);
    e.target.value = "";
    if (!incoming.length) return;

    const remaining = MAX_PHOTOS - files.length;
    if (remaining <= 0) {
      setPhotoError(`Maximum ${MAX_PHOTOS} photos allowed.`);
      return;
    }

    const accepted: File[] = [];
    const errors: string[] = [];

    for (const file of incoming.slice(0, remaining)) {
      const extOk = /\.(jpe?g|png|webp|gif|avif)$/i.test(file.name);
      if (!ALLOWED_MIME.has(file.type.toLowerCase()) && !extOk) {
        errors.push(`${file.name}: unsupported format (use JPG, PNG, WEBP, GIF, or AVIF).`);
        continue;
      }
      if (file.size > MAX_FILE_MB * 1024 * 1024) {
        errors.push(`${file.name}: exceeds ${MAX_FILE_MB} MB limit.`);
        continue;
      }
      if (file.size === 0) {
        errors.push(`${file.name}: empty file.`);
        continue;
      }
      accepted.push(file);
    }

    if (incoming.length > remaining) {
      errors.push(`Only ${remaining} more photo(s) could be added (max ${MAX_PHOTOS}).`);
    }
    if (errors.length) {
      setPhotoError(errors.join(" "));
    }
    if (accepted.length) {
      const urls = accepted.map((f) => URL.createObjectURL(f));
      onAddFiles(accepted, urls);
    }
  };

  // Display at least 8 slots (or up to 20 matching the OLX 4x5 grid as user adds photos)
  const totalSlots = Math.min(MAX_PHOTOS, Math.max(8, previewUrls.length + 1));
  const emptySlotCount = Math.max(0, totalSlots - previewUrls.length);

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-base font-extrabold uppercase tracking-wide text-[var(--color-text)]">
            Upload Up To 20 Photos
          </h3>
          <p className="mt-0.5 text-xs text-[var(--color-text-muted)]">
            JPG, PNG, WEBP, AVIF (max {MAX_FILE_MB} MB each). The first photo is your Cover photo — click the star or arrows to reorder.
          </p>
        </div>
        <span className="rounded-full bg-[var(--color-surface)] border px-3 py-1 text-xs font-extrabold text-[var(--color-text)]" style={{ borderColor: "var(--color-border)" }}>
          {previewUrls.length} / {MAX_PHOTOS} Photos
        </span>
      </div>

      <input
        ref={inputRef}
        type="file"
        multiple
        accept="image/jpeg,image/png,image/webp,image/gif,image/avif"
        onChange={handleSelect}
        className="hidden"
      />

      {photoError && (
        <div className="flex items-start gap-2 rounded-xl border border-rose-300 bg-rose-50 px-3.5 py-2.5 text-xs font-semibold text-rose-700">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
          <span>{photoError}</span>
        </div>
      )}

      {uploadProgress && uploadProgress.total > 0 && (
        <div className="rounded-xl border border-blue-200 bg-blue-50 p-3">
          <div className="flex items-center justify-between text-xs font-bold text-blue-800">
            <span>Uploading photos securely to persistent storage...</span>
            <span>{uploadProgress.done} / {uploadProgress.total}</span>
          </div>
          <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-blue-200">
            <div
              className="h-full bg-blue-600 transition-all duration-300"
              style={{ width: `${Math.round((uploadProgress.done / uploadProgress.total) * 100)}%` }}
            />
          </div>
        </div>
      )}

      {/* 4-column OLX-style Photo Grid */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {previewUrls.map((src, idx) => (
          <div
            key={idx}
            className={`group relative overflow-hidden rounded-xl border-2 bg-[var(--color-card)] p-1.5 transition ${
              idx === 0 ? "border-blue-600 ring-2 ring-blue-100" : "border-[var(--color-border)]"
            }`}
          >
            <img
              src={src}
              alt={`Property photo ${idx + 1}`}
              className="h-28 w-full rounded-lg object-cover"
            />
            {idx === 0 ? (
              <span className="absolute left-2.5 top-2.5 inline-flex items-center gap-1 rounded-md bg-blue-600 px-2 py-0.5 text-[10px] font-extrabold text-white shadow">
                <Star className="h-3 w-3 fill-current" /> Cover
              </span>
            ) : (
              <button
                type="button"
                onClick={() => onSetPrimary(idx)}
                title="Set as Cover photo"
                className="absolute left-2.5 top-2.5 rounded-md bg-slate-900/70 px-2 py-0.5 text-[10px] font-bold text-white opacity-90 hover:bg-blue-600"
              >
                Set Cover
              </button>
            )}
            <div className="mt-1.5 flex items-center justify-between gap-1">
              <div className="flex gap-1">
                <button
                  type="button"
                  disabled={idx === 0}
                  onClick={() => onMove(idx, -1)}
                  aria-label="Move photo left"
                  className="rounded border px-1.5 py-0.5 text-xs hover:bg-[var(--color-surface)] disabled:opacity-30"
                  style={{ borderColor: "var(--color-border)" }}
                >
                  <ChevronLeft className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  disabled={idx === previewUrls.length - 1}
                  onClick={() => onMove(idx, 1)}
                  aria-label="Move photo right"
                  className="rounded border px-1.5 py-0.5 text-xs hover:bg-[var(--color-surface)] disabled:opacity-30"
                  style={{ borderColor: "var(--color-border)" }}
                >
                  <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </div>
              <button
                type="button"
                onClick={() => onRemoveAt(idx)}
                aria-label="Remove photo"
                className="inline-flex items-center gap-0.5 rounded bg-rose-600 px-2 py-0.5 text-[10px] font-bold text-white hover:bg-rose-700"
              >
                <Trash2 className="h-3 w-3" /> Remove
              </button>
            </div>
          </div>
        ))}

        {/* Empty Add Photo Slots */}
        {Array.from({ length: emptySlotCount }).map((_, i) => {
          const isFirstAdd = i === 0;
          return (
            <button
              key={`slot-${i}`}
              type="button"
              onClick={() => inputRef.current?.click()}
              className={`flex h-36 flex-col items-center justify-center rounded-xl border-2 border-dashed transition ${
                isFirstAdd
                  ? "border-[var(--color-primary)] bg-blue-50/40 text-[var(--color-primary)] hover:bg-blue-50"
                  : "border-slate-300 bg-[var(--color-surface)]/50 text-slate-400 hover:border-slate-400 hover:text-slate-600"
              }`}
            >
              <Camera className={isFirstAdd ? "h-7 w-7" : "h-5 w-5"} />
              <span className={`mt-1.5 text-xs ${isFirstAdd ? "font-extrabold" : "font-semibold"}`}>
                {isFirstAdd ? "Add Photo" : "Add"}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
