"use client";

import React, { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Palette } from "lucide-react";
import { useTheme, ThemeId } from "@/context/ThemeContext";

export default function ThemeSwitcher({
  variant = "dropdown",
}: {
  variant?: "dropdown" | "panel" | "compact";
}) {
  const { theme, themeMeta, setTheme, themes } = useTheme();
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleOutside = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", handleOutside);
    document.addEventListener("keydown", handleEsc);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      document.removeEventListener("keydown", handleEsc);
    };
  }, []);

  const handleSelect = (id: ThemeId) => {
    setTheme(id);
    setOpen(false);
  };

  if (variant === "panel") {
    return (
      <div className="grid gap-4 sm:grid-cols-2">
        {themes.map((t) => {
          const active = theme === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => handleSelect(t.id)}
              aria-pressed={active}
              className={`group flex flex-col justify-between rounded-2xl border p-5 text-left transition-all duration-200 ${
                active
                  ? "border-[var(--color-accent)] ring-2 ring-[var(--color-accent)]/40 bg-[var(--color-surface)] shadow-lg"
                  : "border-[var(--color-border)] bg-[var(--color-card)] hover:border-[var(--color-primary)]/50 hover:shadow-md"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-2">
                  <span className="flex -space-x-1.5">
                    {t.swatches.map((hex, i) => (
                      <span
                        key={i}
                        className="h-6 w-6 rounded-full border-2 border-white shadow-sm"
                        style={{ backgroundColor: hex }}
                      />
                    ))}
                  </span>
                  <div>
                    <p className="text-sm font-extrabold text-[var(--color-text)]">{t.name}</p>
                    <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
                      {t.isDark ? "Dark Mode" : "Light Mode"}
                    </span>
                  </div>
                </div>
                {active && (
                  <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-[var(--color-primary)] text-white">
                    <Check className="h-3.5 w-3.5" />
                  </span>
                )}
              </div>
              <p className="mt-3 text-xs leading-relaxed text-[var(--color-text-muted)]">{t.description}</p>
            </button>
          );
        })}
      </div>
    );
  }

  if (variant === "compact") {
    return (
      <div className="space-y-2">
        <p className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[var(--color-text-muted)]">
          <Palette className="h-3.5 w-3.5" /> Website Theme
        </p>
        <div className="grid grid-cols-2 gap-2">
          {themes.map((t) => {
            const active = theme === t.id;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => handleSelect(t.id)}
                className={`flex items-center gap-2 rounded-xl border px-3 py-2 text-xs font-bold transition ${
                  active
                    ? "border-[var(--color-accent)] bg-[var(--color-surface)] text-[var(--color-text)] ring-1 ring-[var(--color-accent)]"
                    : "border-[var(--color-border)] bg-[var(--color-card)] text-[var(--color-text-muted)]"
                }`}
              >
                <span className="flex -space-x-1 shrink-0">
                  <span className="h-3.5 w-3.5 rounded-full border border-white" style={{ backgroundColor: t.swatches[0] }} />
                  <span className="h-3.5 w-3.5 rounded-full border border-white" style={{ backgroundColor: t.swatches[1] }} />
                </span>
                <span className="truncate">{t.shortName}</span>
              </button>
            );
          })}
        </div>
      </div>
    );
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-label="Switch Website Theme"
        aria-expanded={open}
        data-testid="theme-switcher-btn"
        className="flex items-center gap-2 rounded-xl border border-[var(--color-nav-border)] bg-[var(--color-nav-chip-bg)] px-2.5 py-2 text-xs font-bold text-[var(--color-nav-text)] transition hover:opacity-90"
      >
        <span className="flex -space-x-1">
          <span
            className="h-3.5 w-3.5 rounded-full border border-white/80 shadow-sm"
            style={{ backgroundColor: themeMeta.swatches[0] }}
          />
          <span
            className="h-3.5 w-3.5 rounded-full border border-white/80 shadow-sm"
            style={{ backgroundColor: themeMeta.swatches[1] }}
          />
        </span>
        <span className="hidden 2xl:inline max-w-[92px] truncate">{themeMeta.shortName}</span>
        <ChevronDown className={`h-3.5 w-3.5 transition-transform ${open ? "rotate-180" : ""}`} />
      </button>

      {open && (
        <div
          role="menu"
          className="absolute right-0 mt-2 w-72 rounded-2xl border border-[var(--color-border)] bg-[var(--color-card)] p-2 shadow-2xl z-50"
        >
          <div className="flex items-center gap-2 border-b border-[var(--color-border)] px-3 py-2">
            <Palette className="h-4 w-4 text-[var(--color-accent)]" />
            <div>
              <p className="text-xs font-extrabold uppercase tracking-wider text-[var(--color-text)]">
                Choose Theme
              </p>
              <p className="text-[11px] text-[var(--color-text-muted)]">Applies instantly across all pages</p>
            </div>
          </div>
          <div className="mt-1.5 space-y-1">
            {themes.map((t) => {
              const active = theme === t.id;
              return (
                <button
                  key={t.id}
                  type="button"
                  role="menuitem"
                  data-theme-option={t.id}
                  onClick={() => handleSelect(t.id)}
                  className={`flex w-full items-center justify-between gap-2.5 rounded-xl px-3 py-2.5 text-left transition ${
                    active
                      ? "bg-[var(--color-surface)] text-[var(--color-text)] ring-1 ring-[var(--color-accent)]/50"
                      : "text-[var(--color-text)] hover:bg-[var(--color-surface)]"
                  }`}
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <span className="flex -space-x-1.5 shrink-0">
                      {t.swatches.map((hex, i) => (
                        <span
                          key={i}
                          className="h-4 w-4 rounded-full border border-white shadow-sm"
                          style={{ backgroundColor: hex }}
                        />
                      ))}
                    </span>
                    <div className="min-w-0">
                      <p className="text-xs font-bold truncate">{t.name}</p>
                      <p className="text-[10px] text-[var(--color-text-muted)] truncate">{t.description}</p>
                    </div>
                  </div>
                  {active && <Check className="h-4 w-4 shrink-0 text-[var(--color-accent)]" />}
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
