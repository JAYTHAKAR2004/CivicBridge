"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ExternalLink, FileText, Scale } from "lucide-react";

import { PortalShell } from "@/components/layout/portal-shell";
import { DocumentChecklist } from "@/components/shared/document-checklist";
import { ProgressIndicator } from "@/components/shared/progress-indicator";
import { SourceReference } from "@/components/shared/source-reference";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Label, Select } from "@/components/ui/input";
import {
  DisclaimerBanner,
  EmptyState,
  ErrorState,
  LoadingSkeleton,
} from "@/components/ui/status-states";
import { getDocumentGuidance } from "@/lib/api/documents";
import { listScholarships } from "@/lib/api/scholarships";
import { useLanguage } from "@/lib/i18n/language-provider";
import { isSafeHttpsUrl } from "@/lib/utils";

type MandatoryFilter = "all" | "mandatory" | "optional";

export default function DocumentsPage() {
  const { t, locale } = useLanguage();
  const [selectedSchemeCode, setSelectedSchemeCode] = useState<string>("");
  const [mandatoryFilter, setMandatoryFilter] = useState<MandatoryFilter>("all");
  const [checkedByScheme, setCheckedByScheme] = useState<Record<string, string[]>>({});

  useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const requested = params.get("scheme")?.trim();
    if (requested) {
      setSelectedSchemeCode(requested);
    }
  }, []);

  const schemesQuery = useQuery({
    queryKey: ["scholarships", "documents-selector"],
    queryFn: () => listScholarships({ page: 1, page_size: 50, sort: "name_asc" }),
  });

  const schemes = useMemo(
    () => schemesQuery.data?.items ?? [],
    [schemesQuery.data?.items]
  );

  useEffect(() => {
    if (!schemes.length) return;
    if (!selectedSchemeCode || !schemes.some((s) => s.scheme_code === selectedSchemeCode)) {
      const first = schemes[0];
      if (first && !selectedSchemeCode) {
        setSelectedSchemeCode(first.scheme_code);
      }
    }
  }, [schemes, selectedSchemeCode]);

  const isMandatoryParam =
    mandatoryFilter === "mandatory"
      ? true
      : mandatoryFilter === "optional"
        ? false
        : undefined;

  const docsQuery = useQuery({
    queryKey: ["scholarships", "documents", selectedSchemeCode, locale, mandatoryFilter],
    queryFn: () => getDocumentGuidance(selectedSchemeCode, locale, isMandatoryParam),
    enabled: Boolean(selectedSchemeCode),
  });

  const activeCheckedSet = new Set(checkedByScheme[selectedSchemeCode] ?? []);

  const toggleDoc = (docCode: string) => {
    if (!selectedSchemeCode) return;
    setCheckedByScheme((prev) => {
      const current = new Set(prev[selectedSchemeCode] ?? []);
      if (current.has(docCode)) current.delete(docCode);
      else current.add(docCode);
      return { ...prev, [selectedSchemeCode]: Array.from(current) };
    });
  };

  const guidance = docsQuery.data;
  const visibleDocs = guidance?.documents ?? [];
  const checkedVisibleCount = visibleDocs.filter((d) =>
    activeCheckedSet.has(d.document_code)
  ).length;

  return (
    <PortalShell title={t.nav.documents}>
      <div className="space-y-6">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-2xl font-bold tracking-tight text-navy-950">
                Document guidance
              </h2>
              <Badge variant="teal">Verified official requirements</Badge>
            </div>
            <p className="mt-1 text-sm text-slate-600">
              Scheme-specific mandatory and conditional document checklists from Scholarship Services. CivicBridge never asks for document numbers or certificate file uploads.
            </p>
          </div>
        </div>

        <DisclaimerBanner />

        {schemesQuery.isPending ? (
          <LoadingSkeleton rows={3} />
        ) : schemesQuery.isError ? (
          <ErrorState
            title="Unable to load scholarships"
            message={
              schemesQuery.error instanceof Error
                ? schemesQuery.error.message
                : "Scholarship Services could not be reached."
            }
            onRetry={() => {
              void schemesQuery.refetch();
            }}
          />
        ) : schemes.length === 0 ? (
          <EmptyState
            icon={<FileText className="h-5 w-5" />}
            title="No verified scholarships available"
            description="Verified schemes will appear here automatically once curated in Scholarship Services."
          />
        ) : (
          <div className="space-y-5">
            <Card>
              <CardContent className="grid gap-4 p-4 sm:grid-cols-3">
                <div className="space-y-1.5 sm:col-span-2">
                  <Label htmlFor="doc-scheme-select">Select scholarship scheme</Label>
                  <Select
                    id="doc-scheme-select"
                    aria-label="Select scholarship scheme"
                    value={selectedSchemeCode}
                    onChange={(e) => setSelectedSchemeCode(e.target.value)}
                  >
                    {schemes.map((s) => (
                      <option key={s.scheme_code} value={s.scheme_code}>
                        {s.name} ({s.scheme_code})
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="doc-mandatory-filter">Requirement type</Label>
                  <Select
                    id="doc-mandatory-filter"
                    aria-label="Requirement type"
                    value={mandatoryFilter}
                    onChange={(e) => setMandatoryFilter(e.target.value as MandatoryFilter)}
                  >
                    <option value="all">All documents</option>
                    <option value="mandatory">Mandatory only</option>
                    <option value="optional">Conditional / optional only</option>
                  </Select>
                </div>
              </CardContent>
            </Card>

            {docsQuery.isPending ? (
              <LoadingSkeleton rows={3} />
            ) : docsQuery.isError ? (
              <ErrorState
                title="Unable to load document requirements"
                message={
                  docsQuery.error instanceof Error
                    ? docsQuery.error.message
                    : "Document guidance could not be retrieved for this scheme."
                }
                onRetry={() => {
                  void docsQuery.refetch();
                }}
              />
            ) : guidance ? (
              <div className="space-y-5">
                {guidance.is_stale && guidance.staleness_warning ? (
                  <div
                    role="status"
                    className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950"
                  >
                    <AlertTriangle
                      className="mt-0.5 h-4 w-4 shrink-0 text-amber-700"
                      aria-hidden="true"
                    />
                    <p>{guidance.staleness_warning}</p>
                  </div>
                ) : null}

                {guidance.translation_fallback ? (
                  <p className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-950">
                    Showing verified English document names where localized translations are not yet verified in Official Sources.
                  </p>
                ) : null}

                <Card>
                  <CardHeader>
                    <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                      <div>
                        <CardTitle>{guidance.scheme_name}</CardTitle>
                        <CardDescription>
                          {guidance.mandatory_count} mandatory · {guidance.optional_count}{" "}
                          conditional/optional ({guidance.total_documents} shown)
                        </CardDescription>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <Link
                          href={`/scholarships/${encodeURIComponent(guidance.scheme_code)}`}
                          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-50"
                        >
                          Scheme details
                        </Link>
                        <Link
                          href={`/eligibility/${encodeURIComponent(guidance.scheme_code)}`}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-navy-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-navy-800"
                        >
                          <Scale className="h-3.5 w-3.5" aria-hidden="true" />
                          {t.common.checkEligibility}
                        </Link>
                        {isSafeHttpsUrl(guidance.official_application_url) ? (
                          <a
                            href={guidance.official_application_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 rounded-lg border border-teal-700 bg-teal-50 px-3 py-1.5 text-xs font-semibold text-teal-900 hover:bg-teal-100"
                          >
                            {t.common.officialLink}
                            <ExternalLink className="h-3 w-3" aria-hidden="true" />
                          </a>
                        ) : null}
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-4">
                    <ProgressIndicator
                      value={checkedVisibleCount}
                      max={Math.max(1, visibleDocs.length)}
                      label={`${checkedVisibleCount} of ${visibleDocs.length} documents marked ready in this session`}
                    />
                    {guidance.official_sources.length > 0 ? (
                      <div className="flex flex-wrap gap-x-4 gap-y-1 border-t border-slate-100 pt-3">
                        {guidance.official_sources.map((src) => (
                          <SourceReference
                            key={src.official_url}
                            label={`${src.portal_name} (${src.authority})`}
                            url={src.official_url}
                            lastVerifiedAt={src.last_verified_at}
                          />
                        ))}
                      </div>
                    ) : null}
                  </CardContent>
                </Card>

                {visibleDocs.length > 0 ? (
                  <DocumentChecklist
                    items={visibleDocs}
                    checkedCodes={activeCheckedSet}
                    onToggle={toggleDoc}
                  />
                ) : (
                  <EmptyState
                    icon={<FileText className="h-5 w-5" />}
                    title="No documents match this filter"
                    description="Switch the requirement filter to view all verified documents for this scholarship."
                  />
                )}

                {guidance.application_steps.length > 0 ? (
                  <Card>
                    <CardHeader>
                      <CardTitle>Verified application steps</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <ol className="space-y-3">
                        {guidance.application_steps.map((step) => (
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
                    </CardContent>
                  </Card>
                ) : null}

                <p className="text-xs text-slate-500">{guidance.disclaimer}</p>
              </div>
            ) : null}
          </div>
        )}
      </div>
    </PortalShell>
  );
}
