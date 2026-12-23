"use client";

import Link from "next/link";
import { Bookmark } from "lucide-react";

import { PortalShell } from "@/components/layout/portal-shell";
import { DisclaimerBanner, EmptyState, ServiceNotConnectedNotice } from "@/components/ui/status-states";
import { useLanguage } from "@/lib/i18n/language-provider";

export default function SavedScholarshipsPage() {
  const { t } = useLanguage();

  return (
    <PortalShell title={t.nav.saved}>
      <div className="space-y-6">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-navy-950">Saved scholarships</h2>
          <p className="mt-1 text-sm text-slate-600">
            Track bookmarked scheme snapshots, last-known eligibility statuses, and document preparation progress.
          </p>
        </div>

        <ServiceNotConnectedNotice
          endpoint="GET/POST/DELETE /api/v1/saved"
          phase="Phase B"
          detail="Idempotent bookmarking (201 Created for new, 200 OK for existing duplicate) and checklist persistence require Phase B authenticated sessions."
        />

        <DisclaimerBanner />

        <EmptyState
          icon={<Bookmark className="h-5 w-5" />}
          title="No saved scholarships yet"
          description="Once Phase B authentication and saved-snapshot APIs are live, bookmarked scholarships and per-document checklist progress will appear here."
          action={
            <Link
              href="/scholarships"
              className="rounded-lg bg-navy-900 px-4 py-2 text-sm font-medium text-white hover:bg-navy-800"
            >
              {t.common.exploreScholarships}
            </Link>
          }
        />
      </div>
    </PortalShell>
  );
}
