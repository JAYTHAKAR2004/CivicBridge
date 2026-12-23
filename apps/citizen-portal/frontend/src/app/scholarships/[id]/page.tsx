"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import {
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  Calendar,
  CheckCircle2,
  ExternalLink,
  Scale,
} from "lucide-react";

import { PortalShell } from "@/components/layout/portal-shell";
import { DocumentChecklist } from "@/components/shared/document-checklist";
import { SourceReference } from "@/components/shared/source-reference";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DisclaimerBanner,
  EmptyState,
  PreviewModeBanner,
  ServiceNotConnectedNotice,
} from "@/components/ui/status-states";
import { SAMPLE_PREVIEW_SCHEMES } from "@/lib/demo/sample-preview";
import { useLanguage } from "@/lib/i18n/language-provider";
import { formatDate, isSafeHttpsUrl } from "@/lib/utils";

export default function ScholarshipDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { t } = useLanguage();
  const [saved, setSaved] = useState(false);
  const [checkedDocs, setCheckedDocs] = useState<Set<string>>(() => new Set());

  const previewScheme = SAMPLE_PREVIEW_SCHEMES.find((s) => s.scheme_code === id);

  const toggleDoc = (code: string) => {
    setCheckedDocs((prev) => {
      const next = new Set(prev);
      if (next.has(code)) next.delete(code);
      else next.add(code);
      return next;
    });
  };

  if (!previewScheme) {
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
          <ServiceNotConnectedNotice
            endpoint={`GET /api/v1/scholarships/${id}`}
            phase="Phase C"
            detail="Live scholarship detail fetching is not yet connected."
          />
          <EmptyState
            title="Scholarship record unavailable"
            description="No live scholarship API is connected for this identifier yet, and it is not one of the isolated UI preview placeholders."
            action={
              <Link
                href="/scholarships"
                className="rounded-lg bg-navy-900 px-4 py-2 text-sm font-medium text-white hover:bg-navy-800"
              >
                Explore scholarships
              </Link>
            }
          />
        </div>
      </PortalShell>
    );
  }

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

        <PreviewModeBanner />

        <div className="rounded-2xl border border-slate-200 bg-white p-6">
          <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-start">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="navy">{t.categories[previewScheme.coverage]}</Badge>
                {previewScheme.categories.map((cat) => (
                  <Badge key={cat} variant="neutral">
                    {t.categories[cat]}
                  </Badge>
                ))}
                <Badge variant="warning">Preview Placeholder</Badge>
              </div>
              <h2 className="text-2xl font-bold tracking-tight text-navy-950">
                {previewScheme.name}
              </h2>
              <p className="text-sm text-slate-600">{previewScheme.provider}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={() => setSaved((prev) => !prev)}>
                {saved ? (
                  <>
                    <BookmarkCheck className="h-4 w-4 text-teal-700" aria-hidden="true" />
                    {t.common.saved} (preview)
                  </>
                ) : (
                  <>
                    <Bookmark className="h-4 w-4" aria-hidden="true" />
                    {t.common.save}
                  </>
                )}
              </Button>
              <Link
                href={`/eligibility/${previewScheme.scheme_code}`}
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
                {previewScheme.deadline_status === "published" && previewScheme.application_deadline
                  ? formatDate(previewScheme.application_deadline)
                  : t.common.notPublished}
              </p>
            </div>
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Financial benefits
              </p>
              <p className="mt-1 text-slate-800">{previewScheme.financial_benefits.summary}</p>
            </div>
            <div>
              <p className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Verification status
              </p>
              <p className="mt-1 font-medium capitalize text-slate-900">
                {previewScheme.verification_status}
              </p>
            </div>
          </div>

          <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
            <SourceReference
              label="Source reference"
              url={previewScheme.source_reference}
              lastVerifiedAt={previewScheme.last_verified_at}
            />
            {isSafeHttpsUrl(previewScheme.official_application_url) ? (
              <a
                href={previewScheme.official_application_url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-lg border-2 border-teal-700 bg-teal-50 px-4 py-2 text-xs font-semibold text-teal-900 hover:bg-teal-100"
              >
                Open Official Government Portal
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              </a>
            ) : null}
          </div>
        </div>

        <DisclaimerBanner />

        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Overview & eligibility requirements</CardTitle>
              <CardDescription>
                Final eligibility is evaluated solely by the backend deterministic rule engine.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 text-sm text-slate-700">
              <p>{previewScheme.summary}</p>
              {previewScheme.eligibility_overview?.length ? (
                <ul className="space-y-2">
                  {previewScheme.eligibility_overview.map((item) => (
                    <li key={item} className="flex items-start gap-2">
                      <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-700" aria-hidden="true" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              ) : null}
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
              <ol className="space-y-3">
                {previewScheme.application_steps.map((step) => (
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
        </div>

        <section className="space-y-3">
          <h3 className="text-lg font-semibold text-slate-900">Required documents</h3>
          <DocumentChecklist
            items={previewScheme.documents}
            checkedCodes={checkedDocs}
            onToggle={toggleDoc}
          />
        </section>
      </div>
    </PortalShell>
  );
}
