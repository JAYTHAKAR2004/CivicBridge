"use client";

import { ExternalLink, ShieldCheck } from "lucide-react";

import { useLanguage } from "@/lib/i18n/language-provider";
import { formatDate, isSafeHttpsUrl } from "@/lib/utils";

export function SourceReference({
  label,
  url,
  lastVerifiedAt,
}: {
  label: string;
  url: string;
  lastVerifiedAt?: string | null;
}) {
  const { t } = useLanguage();
  const safeUrl = isSafeHttpsUrl(url);
  const formattedDate = formatDate(lastVerifiedAt);

  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-600">
      <span className="inline-flex items-center gap-1 font-medium text-slate-700">
        <ShieldCheck className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
        {label}
      </span>
      {safeUrl ? (
        <a
          href={url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 font-medium text-navy-800 underline decoration-slate-300 underline-offset-2 hover:text-teal-700 hover:decoration-teal-600"
        >
          {t.common.officialLink}
          <ExternalLink className="h-3 w-3" aria-hidden="true" />
        </a>
      ) : null}
      {formattedDate ? (
        <span className="text-slate-500">
          {t.common.lastVerified}: {formattedDate}
        </span>
      ) : null}
    </div>
  );
}
