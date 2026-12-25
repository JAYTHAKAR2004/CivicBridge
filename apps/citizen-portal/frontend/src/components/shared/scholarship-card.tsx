"use client";

import Link from "next/link";
import { ArrowUpRight, Bookmark, BookmarkCheck, Calendar } from "lucide-react";

import { EligibilityBadge } from "@/components/shared/eligibility-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { useLanguage } from "@/lib/i18n/language-provider";
import { cn, formatDate, isSafeHttpsUrl } from "@/lib/utils";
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

  const isStateScheme = scheme.coverage === "gujarat_state";

  return (
    <Card
      className={cn(
        "group flex h-full flex-col border-l-4 transition-all duration-150 hover:border-border-strong hover:shadow-[0_6px_18px_rgba(24,43,73,0.06)]",
        isStateScheme ? "border-l-teal-700" : "border-l-navy-900"
      )}
    >
      <CardContent className="flex flex-1 flex-col gap-4 p-5 sm:p-6">
        <div className="flex items-start justify-between gap-3">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-1.5">
              <Badge variant={isStateScheme ? "teal" : "navy"}>
                {t.categories[scheme.coverage] ?? scheme.coverage}
              </Badge>
              {scheme.categories.slice(0, 3).map((cat) => (
                <Badge key={cat} variant="neutral">
                  {t.categories[cat] ?? cat}
                </Badge>
              ))}
              {scheme.is_stale ? <Badge variant="terracotta">Needs reverification</Badge> : null}
            </div>
            <h3 className="pt-1 text-lg font-bold leading-snug tracking-tight text-navy-900">
              <Link
                href={`/scholarships/${encodeURIComponent(scheme.scheme_code)}`}
                className="transition-colors hover:text-teal-700"
              >
                {scheme.name}
              </Link>
            </h3>
            <p className="text-xs font-medium text-ink-muted">{scheme.provider}</p>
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
                <Bookmark className="h-4 w-4 text-ink-muted" />
              )}
            </Button>
          ) : null}
        </div>

        <div className="space-y-2.5 text-sm leading-relaxed text-ink-secondary">
          {scheme.summary ? <p className="line-clamp-2">{scheme.summary}</p> : null}
          {benefitSummary && benefitSummary !== scheme.summary ? (
            <p className="line-clamp-2 text-xs text-ink-muted">{benefitSummary}</p>
          ) : null}
        </div>

        {/* Structured metadata strip */}
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 border-y border-border-subtle bg-ivory/60 px-3.5 py-2.5 text-xs text-ink-secondary">
          {scheme.education_levels?.length ? (
            <span className="font-bold uppercase tracking-wide text-navy-900">
              {scheme.education_levels.join(" / ")}
            </span>
          ) : null}
          {typeof scheme.income_ceiling_inr === "number" ? (
            <span className="font-medium text-navy-900">
              Income cap: ₹{scheme.income_ceiling_inr.toLocaleString("en-IN")}/yr
            </span>
          ) : null}
          <span className="inline-flex items-center gap-1 font-medium text-ink-secondary">
            <Calendar className="h-3.5 w-3.5 text-terracotta-700" aria-hidden="true" />
            {formattedDeadline}
          </span>
        </div>

        {eligibilityStatus ? (
          <div>
            <EligibilityBadge status={eligibilityStatus} />
          </div>
        ) : null}

        <div className="mt-auto flex flex-wrap items-center justify-between gap-2 pt-1">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              href={`/scholarships/${encodeURIComponent(scheme.scheme_code)}`}
              className="inline-flex h-9 items-center rounded-md bg-navy-900 px-3.5 text-xs font-semibold text-white transition-colors hover:bg-navy-800"
            >
              {t.common.viewDetails}
            </Link>
            <Link
              href={`/eligibility/${encodeURIComponent(scheme.scheme_code)}`}
              className="inline-flex h-9 items-center rounded-md border border-border-strong bg-white px-3.5 text-xs font-semibold text-navy-900 transition-colors hover:bg-ivory"
            >
              {t.common.checkEligibility}
            </Link>
          </div>
          {isSafeHttpsUrl(scheme.official_scheme_url) ? (
            <a
              href={scheme.official_scheme_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:text-teal-800"
            >
              {t.common.officialLink}
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </a>
          ) : null}
        </div>
      </CardContent>
    </Card>
  );
}
