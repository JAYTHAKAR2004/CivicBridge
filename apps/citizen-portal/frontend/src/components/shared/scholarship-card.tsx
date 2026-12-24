"use client";

import Link from "next/link";
import { Bookmark, BookmarkCheck, Calendar, ExternalLink } from "lucide-react";

import { EligibilityBadge } from "@/components/shared/eligibility-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useLanguage } from "@/lib/i18n/language-provider";
import { formatDate, isSafeHttpsUrl } from "@/lib/utils";
import type { EligibilityStatus, SchemeSummary } from "@/types";

export function ScholarshipCard({
  scheme,
  eligibilityStatus,
  isSaved = false,
  onToggleSave,
}: {
  scheme: SchemeSummary;
  eligibilityStatus?: EligibilityStatus | null;
  isSaved?: boolean;
  onToggleSave?: (scheme: SchemeSummary) => void;
}) {
  const { t } = useLanguage();
  const formattedDeadline =
    scheme.deadline_status === "published" && scheme.application_deadline
      ? formatDate(scheme.application_deadline)
      : t.common.notPublished;

  const benefitSummary =
    typeof scheme.financial_benefits?.summary === "string" && scheme.financial_benefits.summary
      ? scheme.financial_benefits.summary
      : scheme.summary;

  return (
    <Card className="flex h-full flex-col transition-colors hover:border-slate-300">
      <CardContent className="flex flex-1 flex-col gap-4 p-5">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-1.5">
              <Badge variant="navy">{t.categories[scheme.coverage] ?? scheme.coverage}</Badge>
              {scheme.categories.map((cat) => (
                <Badge key={cat} variant="neutral">
                  {t.categories[cat] ?? cat}
                </Badge>
              ))}
              {scheme.is_stale ? <Badge variant="warning">Needs reverification</Badge> : null}
            </div>
            <h3 className="pt-1 text-base font-semibold leading-snug text-slate-900">
              <Link
                href={`/scholarships/${encodeURIComponent(scheme.scheme_code)}`}
                className="hover:text-teal-700"
              >
                {scheme.name}
              </Link>
            </h3>
            <p className="text-xs text-slate-600">{scheme.provider}</p>
          </div>
          {onToggleSave ? (
            <Button
              variant="ghost"
              size="icon"
              onClick={() => onToggleSave(scheme)}
              aria-label={isSaved ? `Remove ${scheme.name} from saved` : `Save ${scheme.name}`}
              aria-pressed={isSaved}
            >
              {isSaved ? (
                <BookmarkCheck className="h-4 w-4 text-teal-700" />
              ) : (
                <Bookmark className="h-4 w-4 text-slate-500" />
              )}
            </Button>
          ) : null}
        </div>

        <div className="space-y-2 text-sm text-slate-700">
          {scheme.summary ? (
            <p className="line-clamp-2 text-sm text-slate-700">{scheme.summary}</p>
          ) : null}
          {benefitSummary && benefitSummary !== scheme.summary ? (
            <p className="line-clamp-2 text-xs text-slate-600">{benefitSummary}</p>
          ) : null}
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-slate-600">
            {scheme.education_levels?.length ? (
              <span className="font-medium uppercase text-slate-700">
                {scheme.education_levels.join(" / ")}
              </span>
            ) : null}
            {typeof scheme.income_ceiling_inr === "number" ? (
              <span>
                Income cap: ₹{scheme.income_ceiling_inr.toLocaleString("en-IN")}/yr
              </span>
            ) : null}
            <span className="inline-flex items-center gap-1">
              <Calendar className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
              {formattedDeadline}
            </span>
          </div>
        </div>

        {eligibilityStatus ? (
          <div>
            <EligibilityBadge status={eligibilityStatus} />
          </div>
        ) : null}

        <div className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              href={`/scholarships/${encodeURIComponent(scheme.scheme_code)}`}
              className="rounded-lg bg-navy-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-navy-800"
            >
              {t.common.viewDetails}
            </Link>
            <Link
              href={`/eligibility/${encodeURIComponent(scheme.scheme_code)}`}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50"
            >
              {t.common.checkEligibility}
            </Link>
          </div>
          {isSafeHttpsUrl(scheme.official_scheme_url) ? (
            <a
              href={scheme.official_scheme_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-xs font-medium text-teal-700 hover:text-teal-800"
            >
              {t.common.officialLink}
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </a>
          ) : null}
        </div>
      </CardContent>
    </Card>
  );
}
