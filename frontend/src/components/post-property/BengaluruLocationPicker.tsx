"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { MapPin, Search, Lock, CheckCircle2, X } from "lucide-react";
import {
  BengaluruRegion,
  BengaluruLocality,
  fetchBengaluruLocalities,
} from "@/lib/locations";

interface Props {
  regions: BengaluruRegion[];
  regionId: string;
  locationId: string;
  locality: string;
  pincode: string;
  address: string;
  onSelectRegion: (regionId: string, regionName: string) => void;
  onSelectLocality: (loc: BengaluruLocality) => void;
  onChangePincode: (pin: string) => void;
  onChangeAddress: (addr: string) => void;
}

export default function BengaluruLocationPicker({
  regions,
  regionId,
  locationId,
  locality,
  pincode,
  address,
  onSelectRegion,
  onSelectLocality,
  onChangePincode,
  onChangeAddress,
}: Props) {
  const [allLocalities, setAllLocalities] = useState<BengaluruLocality[]>([]);
  const [query, setQuery] = useState(locality || "");
  const [open, setOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    fetchBengaluruLocalities()
      .then((list) => setAllLocalities(Array.isArray(list) ? list : []))
      .catch(() => setAllLocalities([]));
  }, []);

  useEffect(() => {
    setQuery(locality || "");
  }, [locality]);

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  const filteredLocalities = useMemo(() => {
    const q = query.trim().toLowerCase();
    let pool = allLocalities;
    if (regionId) {
      pool = pool.filter((l) => String(l.region_id) === String(regionId));
    }
    if (!q) return pool.slice(0, 40);
    return pool
      .filter(
        (l) =>
          l.locality.toLowerCase().includes(q) ||
          l.pincode.includes(q) ||
          l.region_name.toLowerCase().includes(q)
      )
      .slice(0, 30);
  }, [allLocalities, regionId, query]);

  const zoneLocalityCount = useMemo(() => {
    if (!regionId) return allLocalities.length;
    return allLocalities.filter((l) => String(l.region_id) === String(regionId)).length;
  }, [allLocalities, regionId]);

  const pinValid = !pincode.trim() || /^(560|561|562)\d{3}$/.test(pincode.trim());

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="flex items-center gap-2 text-base font-extrabold uppercase tracking-wide text-[var(--color-text)]">
            <MapPin className="h-4 w-4 text-[var(--color-primary)]" />
            Confirm Your Location
          </h3>
          <p className="mt-0.5 text-xs text-[var(--color-text-muted)]">
            Listings are strictly verified for Bengaluru, Karnataka across 5 zones and {allLocalities.length || 109}+ localities.
          </p>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-3 py-1 text-[11px] font-bold text-emerald-700">
          <Lock className="h-3 w-3" /> Bengaluru Only
        </span>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        {/* Locked State & City */}
        <div>
          <label className="text-xs font-bold text-[var(--color-text-muted)]">
            State &amp; City *
          </label>
          <div className="relative mt-1">
            <input
              value="Bengaluru, Karnataka"
              disabled
              readOnly
              aria-label="City (Bengaluru Only)"
              className="input-premium pr-9 opacity-85 cursor-not-allowed font-semibold"
            />
            <Lock className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          </div>
          <p className="mt-1 text-[11px] text-[var(--color-text-muted)]">
            City is locked to Bengaluru. Other cities are not permitted.
          </p>
        </div>

        {/* Bengaluru Zone Selector */}
        <div>
          <label className="text-xs font-bold text-[var(--color-text-muted)]">
            Bengaluru Zone *
          </label>
          <select
            required
            aria-label="Bengaluru Zone"
            value={regionId}
            onChange={(e) => {
              const id = e.target.value;
              const reg = regions.find((r) => String(r.id) === id);
              onSelectRegion(id, reg?.name || "");
              setQuery("");
            }}
            className="input-premium mt-1"
          >
            <option value="">Select Bengaluru Zone...</option>
            {regions.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name} ({r.locality_count} localities)
              </option>
            ))}
          </select>
        </div>

        {/* Searchable Locality Autocomplete */}
        <div ref={dropdownRef} className="relative">
          <label className="text-xs font-bold text-[var(--color-text-muted)]">
            Area / Locality * ({zoneLocalityCount} verified localities)
          </label>
          <div className="relative mt-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={query}
              onFocus={() => setOpen(true)}
              onChange={(e) => {
                setQuery(e.target.value);
                setOpen(true);
              }}
              placeholder={regionId ? "Search locality in selected zone..." : "Type any Bengaluru locality or PIN..."}
              aria-label="Search Bengaluru Locality"
              className="input-premium pl-9 pr-8"
            />
            {query && (
              <button
                type="button"
                onClick={() => {
                  setQuery("");
                  setOpen(true);
                }}
                aria-label="Clear locality search"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700"
              >
                <X className="h-4 w-4" />
              </button>
            )}
          </div>

          {locationId && locality && (
            <p className="mt-1 flex items-center gap-1 text-[11px] font-semibold text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5" /> Selected: {locality} ({pincode})
            </p>
          )}

          {open && (
            <div
              className="absolute z-30 mt-1 max-h-60 w-full overflow-y-auto rounded-xl border bg-[var(--color-card)] shadow-xl"
              style={{ borderColor: "var(--color-border)" }}
            >
              {filteredLocalities.length === 0 ? (
                <div className="p-3 text-xs text-rose-600 font-semibold">
                  No matching Bengaluru locality found. Only verified Bengaluru localities are allowed.
                </div>
              ) : (
                filteredLocalities.map((loc) => (
                  <button
                    key={loc.id}
                    type="button"
                    onClick={() => {
                      onSelectLocality(loc);
                      setQuery(loc.locality);
                      setOpen(false);
                    }}
                    className={`flex w-full items-center justify-between px-3.5 py-2.5 text-left text-xs transition hover:bg-[var(--color-surface)] ${
                      String(locationId) === String(loc.id) ? "bg-blue-50 font-bold text-blue-700" : "text-[var(--color-text)]"
                    }`}
                  >
                    <div>
                      <span className="font-semibold">{loc.locality}</span>
                      <span className="ml-1.5 text-[10px] text-[var(--color-text-muted)]">
                        • {loc.region_name}
                      </span>
                    </div>
                    <span className="font-mono text-[11px] text-[var(--color-text-muted)]">{loc.pincode}</span>
                  </button>
                ))
              )}
            </div>
          )}
        </div>

        {/* PIN Code */}
        <div>
          <label className="text-xs font-bold text-[var(--color-text-muted)]">
            Bengaluru PIN Code *
          </label>
          <input
            required
            maxLength={6}
            value={pincode}
            onChange={(e) => onChangePincode(e.target.value.replace(/\D/g, "").slice(0, 6))}
            placeholder="e.g. 560066"
            className="input-premium mt-1 font-mono"
          />
          {!pinValid && (
            <p className="mt-1 text-[11px] font-semibold text-rose-600">
              Enter a valid 6-digit Bengaluru PIN code (560xxx, 561xxx, or 562xxx).
            </p>
          )}
        </div>

        {/* Full Address / Landmark */}
        <div className="sm:col-span-2">
          <label className="text-xs font-bold text-[var(--color-text-muted)]">
            Complete Property Address / Landmark *
          </label>
          <input
            required
            value={address}
            onChange={(e) => onChangeAddress(e.target.value)}
            placeholder="Flat / House No., Building / Layout Name, Cross / Main Road, Landmark"
            className="input-premium mt-1"
          />
        </div>
      </div>
    </div>
  );
}
