"use client";

import { useMemo, useState } from "react";
import { Search } from "lucide-react";

import { PortalShell } from "@/components/layout/portal-shell";
import { ScholarshipCard } from "@/components/shared/scholarship-card";
import {
  ScholarshipFilters,
  type ScholarshipFilterState,
} from "@/components/shared/scholarship-filters";
import { Button } from "@/components/ui/button";
import {
  DisclaimerBanner,
  EmptyState,
  PreviewModeBanner,
  ServiceNotConnectedNotice,
} from "@/components/ui/status-states";
import { SAMPLE_PREVIEW_SCHEMES } from "@/lib/demo/sample-preview";
import { useLanguage } from "@/lib/i18n/language-provider";

const INITIAL_FILTERS: ScholarshipFilterState = {
  query: "",
  coverage: "",
  education_level: "",
  category: "",
  income_band: "",
  sort: "relevance",
};

export default function ScholarshipsPage() {
  const { t } = useLanguage();
  const [filters, setFilters] = useState<ScholarshipFilterState>(INITIAL_FILTERS);
  const [showPreview, setShowPreview] = useState(false);
  const [savedCodes, setSavedCodes] = useState<Set<string>>(() => new Set());
  const [saveNotice, setSaveNotice] = useState<string | null>(null);

  const filteredPreview = useMemo(() => {
    if (!showPreview) return [];
    const q = filters.query.trim().toLowerCase();
    const list = SAMPLE_PREVIEW_SCHEMES.filter((scheme) => {
      if (filters.coverage && scheme.coverage !== filters.coverage) return false;
      if (
        filters.education_level &&
        !(scheme.education_levels || []).includes(filters.education_level)
      ) {
        return false;
      }
      if (filters.category && !scheme.categories.includes(filters.category)) return false;
      if (
        q &&
        !`${scheme.name} ${scheme.provider} ${scheme.summary || ""}`
          .toLowerCase()
          .includes(q)
      ) {
        return false;
      }
      return true;
    });
    if (filters.sort === "verified") {
      return [...list].sort((a, b) =>
        b.last_verified_at.localeCompare(a.last_verified_at)
      );
    }
    return list;
  }, [filters, showPreview]);

  const handleToggleSave = (schemeCode: string) => {
    setSavedCodes((prev) => {
      const next = new Set(prev);
      if (next.has(schemeCode)) {
        next.delete(schemeCode);
        setSaveNotice("Removed from local session preview (not persisted to backend yet).");
      } else {
        next.add(schemeCode);
        setSaveNotice("Added to local session preview — backend persistence connects in Phase B.");
      }
      return next;
    });
  };

  return (
    <PortalShell title={t.nav.scholarships}>
      <div className="space-y-5">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
          <div>
            <h2 className="text-2xl font-bold tracking-tight text-navy-950">
              Scholarship discovery
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Search Gujarat state and selected central government schemes for UG and PG students.
            </p>
          </div>
          <Button
            variant={showPreview ? "primary" : "outline"}
            size="sm"
            onClick={() => setShowPreview((prev) => !prev)}
          >
            {showPreview ? "Hide schema preview" : "Load UI schema preview"}
          </Button>
        </div>

        <ServiceNotConnectedNotice
          endpoint="GET /api/v1/scholarships & POST /api/v1/scholarships/search"
          phase="Phases C–D"
          detail="Live curated catalogue and hybrid search (PostgreSQL ts_rank_cd + pgvector + RRF) are not yet connected. No fake government schemes are displayed by default."
        />

        <ScholarshipFilters
          filters={filters}
          onChange={setFilters}
          onReset={() => setFilters(INITIAL_FILTERS)}
        />

        <DisclaimerBanner />

        {saveNotice ? (
          <p role="status" className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
            {saveNotice}
          </p>
        ) : null}

        {showPreview ? (
          <div className="space-y-4">
            <PreviewModeBanner />
            {filteredPreview.length === 0 ? (
              <EmptyState
                icon={<Search className="h-5 w-5" />}
                title="No preview records match your filters"
                description="Try resetting your filters or clearing the search input."
                action={
                  <Button variant="outline" size="sm" onClick={() => setFilters(INITIAL_FILTERS)}>
                    Reset filters
                  </Button>
                }
              />
            ) : (
              <div className="grid gap-4 md:grid-cols-2">
                {filteredPreview.map((scheme) => (
                  <ScholarshipCard
                    key={scheme.scheme_code}
                    scheme={scheme}
                    isSaved={savedCodes.has(scheme.scheme_code)}
                    onToggleSave={(s) => handleToggleSave(s.scheme_code)}
                  />
                ))}
              </div>
            )}
          </div>
        ) : (
          <EmptyState
            icon={<Search className="h-5 w-5" />}
            title="Live scholarship catalogue not connected yet"
            description="Once Scholarship Services completes Phase C curation and Phase D hybrid retrieval, verified schemes will appear here. You can optionally load isolated placeholder records to inspect the card and detail UI."
            action={
              <Button variant="accent" onClick={() => setShowPreview(true)}>
                Load UI schema preview
              </Button>
            }
          />
        )}
      </div>
    </PortalShell>
  );
}
