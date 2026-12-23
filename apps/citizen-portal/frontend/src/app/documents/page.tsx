"use client";

import { useState } from "react";
import { FileText } from "lucide-react";

import { PortalShell } from "@/components/layout/portal-shell";
import { DocumentChecklist } from "@/components/shared/document-checklist";
import { ProgressIndicator } from "@/components/shared/progress-indicator";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  EmptyState,
  PreviewModeBanner,
  ServiceNotConnectedNotice,
} from "@/components/ui/status-states";
import { SAMPLE_PREVIEW_SCHEMES } from "@/lib/demo/sample-preview";
import { useLanguage } from "@/lib/i18n/language-provider";

export default function DocumentsPage() {
  const { t } = useLanguage();
  const [showPreview, setShowPreview] = useState(false);
  const [checkedCodes, setCheckedCodes] = useState<Set<string>>(() => new Set());

  const totalPreviewDocs = SAMPLE_PREVIEW_SCHEMES.reduce(
    (sum, s) => sum + s.documents.length,
    0
  );

  const toggleDoc = (code: string) => {
    setCheckedCodes((prev) => {
      const next = new Set(prev);
      if (next.has(code)) next.delete(code);
      else next.add(code);
      return next;
    });
  };

  return (
    <PortalShell title={t.nav.documents}>
      <div className="space-y-6">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
          <div>
            <h2 className="text-2xl font-bold tracking-tight text-navy-950">Document guidance</h2>
            <p className="mt-1 text-sm text-slate-600">
              Scheme-specific mandatory and conditional document checklists. CivicBridge never asks you to upload certificate scans.
            </p>
          </div>
          <Button
            variant={showPreview ? "primary" : "outline"}
            size="sm"
            onClick={() => setShowPreview((prev) => !prev)}
          >
            {showPreview ? "Hide checklist preview" : "Load checklist preview"}
          </Button>
        </div>

        <ServiceNotConnectedNotice
          endpoint="GET /api/v1/scholarships/{scheme_code}/documents"
          phase="Phases C & E"
          detail="Live scheme-specific checklists and official instruction links are served by Scholarship Services once curation is complete. File uploads are intentionally unsupported."
        />

        {showPreview ? (
          <div className="space-y-5">
            <PreviewModeBanner />
            <Card>
              <CardHeader>
                <CardTitle>Session checklist progress (preview only)</CardTitle>
                <CardDescription>
                  Track readiness locally in memory during this session; backend persistence connects in Phase B.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ProgressIndicator
                  value={checkedCodes.size}
                  max={totalPreviewDocs}
                  label={`${checkedCodes.size} of ${totalPreviewDocs} sample documents checked`}
                />
              </CardContent>
            </Card>

            {SAMPLE_PREVIEW_SCHEMES.map((scheme) => (
              <section key={scheme.scheme_code} className="space-y-2.5">
                <div>
                  <h3 className="text-base font-semibold text-slate-900">{scheme.name}</h3>
                  <p className="text-xs text-slate-600">{scheme.provider}</p>
                </div>
                <DocumentChecklist
                  items={scheme.documents}
                  checkedCodes={checkedCodes}
                  onToggle={toggleDoc}
                />
              </section>
            ))}
          </div>
        ) : (
          <EmptyState
            icon={<FileText className="h-5 w-5" />}
            title="No active document checklists"
            description="Select a verified scholarship once Scholarship Services curation is connected, or load the isolated preview checklist to review the layout."
            action={
              <Button variant="accent" onClick={() => setShowPreview(true)}>
                Load checklist preview
              </Button>
            }
          />
        )}
      </div>
    </PortalShell>
  );
}
