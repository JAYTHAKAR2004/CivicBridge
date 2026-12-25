"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowLeft,
  Calendar,
  CheckCircle2,
  ExternalLink,
  FileText,
  Scale,
} from "lucide-react";

import { PortalShell } from "@/components/layout/portal-shell";
import { DocumentChecklist } from "@/components/shared/document-checklist";
import { SourceReference } from "@/components/shared/source-reference";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DisclaimerBanner,
  EmptyState,
  ErrorState,
  LoadingSkeleton,
} from "@/components/ui/status-states";
import { ApiClientError } from "@/lib/api/client";
import { getDocumentGuidance } from "@/lib/api/documents";
import { extractFinancialBenefitLines, getScholarshipDetail } from "@/lib/api/scholarships";
import { useLanguage } from "@/lib/i18n/language-provider";
import { formatDate, isSafeHttpsUrl } from "@/lib/utils";

export default function ScholarshipDetailPage() {
  const params = useParams<{ id: string }>();
  const id = typeof params?.id === "string" ? decodeURIComponent(params.id) : "";
  const { t, locale } = useLanguage();
  const [checkedDocs, setCheckedDocs] = useState<Set<string>>(() => new Set());

  const detailQuery = useQuery({
    queryKey: ["scholarships", "detail", id],
    queryFn: () => getScholarshipDetail(id),
    enabled: Boolean(id),
    retry: (failureCount, error) => {
      if (error instanceof ApiClientError && error.status === 404) return false;
      return failureCount < 1;
    },
  });

  const documentsQuery = useQuery({
    queryKey: ["scholarships", "documents", id, locale],
    queryFn: () => getDocumentGuidance(id, locale),
    enabled: Boolean(id) && detailQuery.isSuccess,
    retry: false,
  });

  const toggleDoc = (code: string) => {
    setCheckedDocs((prev) => {
      const next = new Set(prev);
      if (next.has(code)) next.delete(code);
      else next.add(code);
      return next;
    });
  };

  if (detailQuery.isPending) {
    return (
      <PortalShell title="Scholarship details">
        <div className="space-y-5">
          <Link
            href="/scholarships"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-navy-900"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to scholarships
          </Link>
          <LoadingSkeleton rows={4} />
        </div>
      </PortalShell>
    );
  }

  const isNotFound =
    detailQuery.error instanceof ApiClientError && detailQuery.error.status === 404;

  if (detailQuery.isError || !detailQuery.data) {
    return (
      <PortalShell title="Scholarship details">
        <div className="space-y-5">
          <Link
            href="/scholarships"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-navy-900"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to scholarships
          </Link>
          {isNotFound ? (
            <EmptyState
              title="Scholarship not found"
              description="No verified scholarship matches this identifier. Draft or unverified records are never displayed."
              action={
                <Link
                  href="/scholarships"
                  className="rounded-lg bg-navy-900 px-4 py-2 text-sm font-medium text-white hover:bg-navy-800"
                >
                  Explore verified scholarships
                </Link>
              }
            />
          ) : (
            <ErrorState
              title="Unable to load scholarship details"
              message={
                detailQuery.error instanceof Error
                  ? detailQuery.error.message
                  : "Scholarship Services could not be reached."
              }
              onRetry={() => {
                void detailQuery.refetch();
              }}
            />
          )}
        </div>
      </PortalShell>
    );
  }

  const scheme = detailQuery.data;
  const benefitLines = extractFinancialBenefitLines(scheme.financial_benefits);
  const benefitNote =
    typeof scheme.financial_benefits?.notes === "string" && scheme.financial_benefits.notes.trim()
      ? scheme.financial_benefits.notes.trim()
      : null;
  const docItems = documentsQuery.data?.documents ?? scheme.documents;
  const appSteps = documentsQuery.data?.application_steps ?? scheme.application_steps;
  const officialPortalUrl = scheme.official_application_url || scheme.official_scheme_url;

  return (
    <PortalShell title="Scholarship details">
      <div className="space-y-6">
        <Link
          href="/scholarships"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-navy-900"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to scholarships
        </Link>

        {scheme.is_stale && scheme.staleness_warning ? (
          <div
            role="status"
            className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950"
          >
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" aria-hidden="true" />
            <p>{scheme.staleness_warning}</p>
          </div>
        ) : null}

        <div className="rounded-2xl border border-slate-200 bg-white p-6">
          <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="navy">{t.categories[scheme.coverage] ?? scheme.coverage}</Badge>
                {scheme.categories.map((cat) => (
                  <Badge key={cat} variant="neutral">
                    {t.categories[cat] ?? cat}
                  </Badge>
                ))}
                {scheme.education_levels?.map((lvl) => (
                  <Badge key={lvl} variant="teal">
                    {lvl.toUpperCase()}
                  </Badge>
                ))}
                <Badge variant={scheme.is_stale ? "warning" : "success"}>
                  {scheme.verification_status}
                </Badge>
              </div>
              <h2 className="text-2xl font-bold tracking-tight text-navy-950">{scheme.name}</h2>
              <p className="text-sm text-slate-600">
                {scheme.provider} · <span className="font-mono text-xs">{scheme.scheme_code}</span>
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link
                href={`/documents?scheme=${encodeURIComponent(scheme.scheme_code)}`}
                className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50"
              >
                <FileText className="h-4 w-4" aria-hidden="true" />
                Document checklist
              </Link>
              <Link
                href={`/eligibility/${encodeURIComponent(scheme.scheme_code)}`}
                className="inline-flex items-center gap-2 rounded-lg bg-navy-900 px-4 py-2 text-sm font-medium text-white hover:bg-navy-800"
              >
                <Scale className="h-4 w-4" aria-hidden="true" />
                {t.common.checkEligibility}
              </Link>
            </div>
          </div>

          <div className="mt-5 grid gap-4 border-t border-slate-100 pt-4 text-sm sm:grid-cols-3">
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-slate-500">Deadline</p>
              <p className="mt-1 inline-flex items-center gap-1.5 font-medium text-slate-900">
                <Calendar className="h-4 w-4 text-slate-400" aria-hidden="true" />
                {scheme.deadline_status === "published" && scheme.application_deadline
                  ? formatDate(scheme.application_deadline)
                  : t.common.notPublished}
              </p>
            </div>
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Income ceiling
              </p>
              <p className="mt-1 font-medium text-slate-900">
                {typeof scheme.income_ceiling_inr === "number"
                  ? `Up to ₹${scheme.income_ceiling_inr.toLocaleString("en-IN")} / year`
                  : "See scheme criteria"}
              </p>
            </div>
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Last verified
              </p>
              <p className="mt-1 font-medium text-slate-900">
                {formatDate(scheme.last_verified_at) || "—"}
              </p>
            </div>
          </div>

          <div className="mt-5 space-y-2 border-t border-slate-100 pt-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="space-y-1.5">
                {scheme.primary_source ? (
                  <SourceReference
                    label={`${scheme.primary_source.portal_name} (${scheme.primary_source.authority})`}
                    url={scheme.primary_source.official_url}
                    lastVerifiedAt={scheme.primary_source.last_verified_at}
                  />
                ) : (
                  <SourceReference
                    label="Primary source"
                    url={scheme.source_reference}
                    lastVerifiedAt={scheme.last_verified_at}
                  />
                )}
              </div>
              {isSafeHttpsUrl(officialPortalUrl) ? (
                <a
                  href={officialPortalUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg border-2 border-teal-700 bg-teal-50 px-4 py-2 text-xs font-semibold text-teal-900 hover:bg-teal-100"
                >
                  Open Official Government Portal
                  <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                </a>
              ) : null}
            </div>
            {scheme.official_sources && scheme.official_sources.length > 1 ? (
              <div className="flex flex-wrap gap-x-4 gap-y-1 pt-1">
                {scheme.official_sources
                  .filter((src) => src.official_url !== scheme.primary_source?.official_url)
                  .map((src) => (
                    <SourceReference
                      key={src.official_url}
                      label={src.portal_name}
                      url={src.official_url}
                      lastVerifiedAt={src.last_verified_at}
                    />
                  ))}
              </div>
            ) : null}
          </div>
        </div>

        <DisclaimerBanner />

        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Overview & deterministic eligibility rules</CardTitle>
              <CardDescription>
                Final eligibility is evaluated solely by the backend deterministic C1 rule engine.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 text-sm text-slate-700">
              <p>{scheme.description || scheme.summary}</p>
              {scheme.eligibility_criteria?.length ? (
                <div className="space-y-4">
                  {scheme.eligibility_criteria.map((group) => (
                    <div
                      key={group.group_code}
                      className="rounded-xl border border-slate-200 bg-slate-50 p-3.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-navy-950">
                          {group.description || group.group_code}
                        </span>
                        <Badge variant="neutral">
                          {group.condition_type === "any_of"
                            ? "Match any condition"
                            : "Match all conditions"}
                        </Badge>
                      </div>
                      <ul className="mt-2.5 space-y-2">
                        {group.rules.map((rule) => (
                          <li key={rule.rule_code} className="space-y-0.5 text-xs text-slate-700">
                            <div className="flex items-start gap-2">
                              <CheckCircle2
                                className="mt-0.5 h-3.5 w-3.5 shrink-0 text-teal-700"
                                aria-hidden="true"
                              />
                              <span className="font-medium text-slate-900">{rule.description}</span>
                            </div>
                            {rule.exception_notes ? (
                              <p className="pl-5 text-[11px] text-slate-600">
                                Note: {rule.exception_notes}
                              </p>
                            ) : null}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-500">
                  No active structured rules are codified for this scheme yet. Verify criteria directly on the official portal.
                </p>
              )}
            </CardContent>
          </Card>

          <div className="space-y-6">
            <Card>
              <CardHeader>
                <CardTitle>Verified financial benefits</CardTitle>
                <CardDescription>
                  Recorded from cited official guidelines; confirm current academic year rates on the issuing portal.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-sm text-slate-700">
                {benefitLines.length > 0 ? (
                  <dl className="space-y-2">
                    {benefitLines.map((line) => (
                      <div
                        key={line.label}
                        className="rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs"
                      >
                        <dt className="font-semibold text-navy-950">{line.label}</dt>
                        <dd className="mt-0.5 text-slate-700">{line.value}</dd>
                      </div>
                    ))}
                  </dl>
                ) : (
                  <p className="text-xs text-slate-600">{scheme.financial_benefits.summary}</p>
                )}
                {benefitNote ? <p className="text-xs text-slate-500">{benefitNote}</p> : null}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Application process</CardTitle>
                <CardDescription>
                  CivicBridge does not submit applications or upload files on your behalf.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {appSteps.length > 0 ? (
                  <ol className="space-y-3">
                    {appSteps.map((step) => (
                      <li key={step.step_no} className="flex gap-3">
                        <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-navy-900 text-xs font-semibold text-white">
                          {step.step_no}
                        </span>
                        <div className="text-sm">
                          <p className="font-semibold text-slate-900">{step.title}</p>
                          <p className="mt-0.5 text-slate-600">{step.description}</p>
                        </div>
                      </li>
                    ))}
                  </ol>
                ) : (
                  <p className="text-xs leading-relaxed text-slate-600">
                    Review your eligibility and required documents below, then complete registration and submission directly on the official government portal linked above.
                  </p>
                )}
              </CardContent>
            </Card>
          </div>
        </div>

        <section className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-lg font-semibold text-slate-900">Required documents</h3>
            {documentsQuery.data?.translation_fallback ? (
              <span className="text-xs text-amber-800">
                Showing verified English document names where localized translations are not yet verified.
              </span>
            ) : null}
          </div>
          {docItems.length > 0 ? (
            <DocumentChecklist
              items={docItems}
              checkedCodes={checkedDocs}
              onToggle={toggleDoc}
            />
          ) : (
            <EmptyState
              title="No verified document list recorded"
              description="Refer directly to the official government portal for current document instructions."
            />
          )}
          {scheme.disclaimer ? (
            <p className="text-xs text-slate-500">{scheme.disclaimer}</p>
          ) : null}
        </section>
      </div>
    </PortalShell>
  );
}
