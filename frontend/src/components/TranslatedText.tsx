"use client";

import React, { useEffect, useState } from "react";
import { useLanguage } from "@/context/LanguageContext";
import { SupportedLocale } from "@/i18n";
import { apiFetch } from "@/lib/api";

// In-memory client cache: `${locale}::${text}` -> translated string
const CLIENT_TRANSLATION_CACHE = new Map<string, string>();
let providerUnavailable = false;

interface PendingItem {
  text: string;
  resolve: (val: string) => void;
}

const batchQueues = new Map<SupportedLocale, PendingItem[]>();
const batchTimers = new Map<SupportedLocale, ReturnType<typeof setTimeout>>();

function detectScriptLocale(text: string): SupportedLocale {
  for (let i = 0; i < text.length; i++) {
    const code = text.charCodeAt(i);
    if (code >= 0x0c80 && code <= 0x0cff) return "kn-IN";
    if (code >= 0x0900 && code <= 0x097f) return "hi-IN";
    if (code >= 0x0c00 && code <= 0x0c7f) return "te-IN";
    if (code >= 0x0b80 && code <= 0x0bff) return "ta-IN";
  }
  return "en-IN";
}

function enqueueDynamicTranslation(text: string, locale: SupportedLocale): Promise<string> {
  const clean = (text || "").trim();
  if (!clean || providerUnavailable) return Promise.resolve(text);
  if (detectScriptLocale(clean) === locale) return Promise.resolve(text);

  const cacheKey = `${locale}::${clean}`;
  const hit = CLIENT_TRANSLATION_CACHE.get(cacheKey);
  if (hit !== undefined) return Promise.resolve(hit);

  return new Promise<string>((resolve) => {
    const queue = batchQueues.get(locale) || [];
    queue.push({ text: clean, resolve });
    batchQueues.set(locale, queue);

    if (!batchTimers.has(locale)) {
      const timer = setTimeout(async () => {
        batchTimers.delete(locale);
        const batch = batchQueues.get(locale) || [];
        batchQueues.delete(locale);
        if (batch.length === 0) return;

        const uniqueTexts = Array.from(new Set(batch.map((b) => b.text))).slice(0, 50);
        try {
          const res = await apiFetch<{
            provider_configured: boolean;
            items: Array<{ source_text: string; text: string; translated: boolean }>;
          }>("/translate/batch", {
            method: "POST",
            body: JSON.stringify({ texts: uniqueTexts, target_language: locale }),
          });

          const bySource = new Map<string, string>();
          for (const item of res.items || []) {
            bySource.set(item.source_text, item.text || item.source_text);
            if (item.translated) {
              CLIENT_TRANSLATION_CACHE.set(`${locale}::${item.source_text}`, item.text);
            }
          }
          if (res.provider_configured === false && (res.items || []).every((i) => !i.translated)) {
            providerUnavailable = true;
          }
          for (const entry of batch) {
            entry.resolve(bySource.get(entry.text) || entry.text);
          }
        } catch {
          for (const entry of batch) {
            entry.resolve(entry.text);
          }
        }
      }, 35);
      batchTimers.set(locale, timer);
    }
  });
}

export function useDynamicTranslation(text?: string | null): string {
  const { locale } = useLanguage();
  const safeText = text || "";
  const [translated, setTranslated] = useState<string>(safeText);

  useEffect(() => {
    setTranslated(safeText);
    if (!safeText.trim()) return;
    if (detectScriptLocale(safeText) === locale) return;

    let cancelled = false;
    enqueueDynamicTranslation(safeText, locale).then((res) => {
      if (!cancelled && res) setTranslated(res);
    });
    return () => {
      cancelled = true;
    };
  }, [safeText, locale]);

  return translated;
}

export default function TranslatedText({
  text,
  className,
  as: Tag = "span",
}: {
  text?: string | null;
  className?: string;
  as?: "span" | "p" | "div" | "h1" | "h2" | "h3" | "h4";
}) {
  const translated = useDynamicTranslation(text);
  return <Tag className={className}>{translated}</Tag>;
}
