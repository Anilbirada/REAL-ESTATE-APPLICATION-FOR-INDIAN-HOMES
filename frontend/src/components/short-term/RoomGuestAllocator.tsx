"use client";

import React, { useState } from "react";
import { ChevronDown, Minus, Plus, Users } from "lucide-react";

const TIER_RATES: Record<number, number> = { 1: 299, 2: 499, 3: 699 };

export default function RoomGuestAllocator({
  rooms,
  onChange,
}: {
  rooms: number[];
  onChange: (next: number[]) => void;
}) {
  const [open, setOpen] = useState(false);

  const totalRooms = rooms.length;
  const totalGuests = rooms.reduce((sum, g) => sum + g, 0);
  const unitSubtotal = rooms.reduce((sum, g) => sum + (TIER_RATES[g] || 699), 0);

  const updateRoom = (idx: number, delta: number) => {
    const next = [...rooms];
    next[idx] = Math.min(3, Math.max(1, next[idx] + delta));
    onChange(next);
  };

  const addRoom = () => {
    if (rooms.length < 6) onChange([...rooms, 1]);
  };

  const deleteRoom = () => {
    if (rooms.length > 1) onChange(rooms.slice(0, -1));
  };

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        data-testid="room-guest-allocator-trigger"
        className="flex w-full items-center justify-between gap-2 rounded-xl border px-3.5 py-2.5 text-left text-xs font-extrabold transition"
        style={{
          borderColor: "var(--color-border)",
          backgroundColor: "var(--color-card)",
          color: "var(--color-text)",
        }}
      >
        <span className="inline-flex items-center gap-2">
          <Users className="h-4 w-4 text-indigo-600" />
          {totalRooms} Room{totalRooms === 1 ? "" : "s"}, {totalGuests} Guest{totalGuests === 1 ? "" : "s"}
          <span className="text-[11px] font-bold text-emerald-700">
            (₹{unitSubtotal.toLocaleString("en-IN")}/unit)
          </span>
        </span>
        <ChevronDown className={`h-4 w-4 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>

      {open && (
        <div
          className="mt-2 rounded-2xl border p-4 shadow-xl space-y-3"
          style={{
            borderColor: "var(--color-border)",
            backgroundColor: "var(--color-card)",
          }}
        >
          <div className="flex items-center justify-between border-b pb-2 text-xs font-extrabold" style={{ borderColor: "var(--color-border)" }}>
            <span>Rooms</span>
            <span>Guests (Max 3 / room)</span>
          </div>

          <div className="space-y-2.5">
            {rooms.map((g, idx) => (
              <div key={idx} className="flex items-center justify-between gap-2 border-b pb-2.5 last:border-b-0 last:pb-0" style={{ borderColor: "var(--color-border)" }}>
                <div>
                  <p className="text-xs font-bold">Room {idx + 1}</p>
                  <p className="text-[11px] font-semibold text-emerald-700">₹{TIER_RATES[g] || 699}</p>
                </div>
                <div className="flex items-center gap-3">
                  <button
                    type="button"
                    onClick={() => updateRoom(idx, -1)}
                    disabled={g <= 1}
                    aria-label={`Decrease guests in Room ${idx + 1}`}
                    className="flex h-7 w-7 items-center justify-center rounded-lg border text-sky-600 disabled:opacity-35"
                    style={{ borderColor: "var(--color-border)" }}
                  >
                    <Minus className="h-3.5 w-3.5" />
                  </button>
                  <span className="w-4 text-center text-xs font-extrabold">{g}</span>
                  <button
                    type="button"
                    onClick={() => updateRoom(idx, 1)}
                    disabled={g >= 3}
                    aria-label={`Increase guests in Room ${idx + 1}`}
                    className="flex h-7 w-7 items-center justify-center rounded-lg border text-sky-600 disabled:opacity-35"
                    style={{ borderColor: "var(--color-border)" }}
                  >
                    <Plus className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="flex items-center justify-between border-t pt-2.5 text-xs font-bold" style={{ borderColor: "var(--color-border)" }}>
            <button
              type="button"
              onClick={deleteRoom}
              disabled={rooms.length <= 1}
              className="text-rose-600 disabled:opacity-40 hover:underline"
            >
              Delete Room
            </button>
            <button
              type="button"
              onClick={addRoom}
              disabled={rooms.length >= 6}
              className="text-indigo-700 disabled:opacity-40 hover:underline"
            >
              Add Room
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
