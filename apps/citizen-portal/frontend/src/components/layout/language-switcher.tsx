"use client";

import { Globe } from "lucide-react";

import { LOCALE_OPTIONS } from "@/lib/i18n/dictionaries";
import { useLanguage } from "@/lib/i18n/language-provider";
import type { Locale } from "@/types";

export function LanguageSwitcher({ compact = false }: { compact?: boolean }) {
  const { locale, setLocale, t } = useLanguage();

  return (
    <label className="inline-flex items-center gap-1.5 text-xs text-slate-600">
      <Globe className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
      <span className="sr-only">{t.common.language}</span>
      <select
        aria-label={t.common.language}
        value={locale}
        onChange={(e) => setLocale(e.target.value as Locale)}
        className="min-h-9 rounded-md border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-800 hover:border-slate-300 focus:border-teal-600 focus:outline-none focus:ring-2 focus:ring-teal-600/20"
      >
        {LOCALE_OPTIONS.map((opt) => (
          <option key={opt.code} value={opt.code}>
            {compact ? opt.code.toUpperCase() : opt.nativeLabel}
          </option>
        ))}
      </select>
    </label>
  );
}
