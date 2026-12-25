"use client";

import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Search } from "lucide-react";

import { PortalShell } from "@/components/layout/portal-shell";
import { ScholarshipCard } from "@/components/shared/scholarship-card";
import {
  ScholarshipFilters,
  type ScholarshipFilterState,
} from "@/components/shared/scholarship-filters";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  DisclaimerBanner,
  EmptyState,
  ErrorState,
  LoadingSkeleton,
} from "@/components/ui/status-states";
import { listScholarships } from "@/lib/api/scholarships";
import { useLanguage } from "@/lib/i18n/language-provider";
import type { ScholarshipCategory } from "@/types";

const PAGE_SIZE = 10;

const VALID_CATEGORIES = new Set<ScholarshipCategory>([
  "merit",
  "means",
  "category_specific",
  "disability",
  "gender_specific",
  "special",
]);

const INITIAL_FILTERS: ScholarshipFilterState = {
  query: "",
  coverage: "",
  education_level: "",
  category: "",
  income_band: "",
  sort: "name_asc",
};

export default function ScholarshipsPage() {
  const { t } = useLanguage();
  const [filters, setFilters] = useState<ScholarshipFilterState>(INITIAL_FILTERS);
  const [page, setPage] = useState(1);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const params = new URLSearchParams(window.location.search);
    const cat = params.get("category") as ScholarshipCategory | null;
    if (cat && VALID_CATEGORIES.has(cat)) {
      setFilters((prev) => ({ ...prev, category: cat }));
    }
  }, []);

  const handleFiltersChange = (next: ScholarshipFilterState) => {
    setFilters(next);
    setPage(1);
  };

  const handleReset = () => {
    setFilters(INITIAL_FILTERS);
    setPage(1);
  };

  const scholarshipsQuery = useQuery({
    queryKey: [
      "scholarships",
      "list",
      filters.query.trim(),
      filters.coverage,
      filters.education_level,
      filters.category,
      filters.income_band,
      filters.sort,
      page,
    ],
    queryFn: () =>
      listScholarships({
        query: filters.query,
        coverage: filters.coverage,
        education_level: filters.education_level,
        category: filters.category,
        income_band: filters.income_band,
        sort: filters.sort,
        page,
        page_size: PAGE_SIZE,
      }),
  });

  const items = scholarshipsQuery.data?.items ?? [];
  const pagination = scholarshipsQuery.data?.pagination;

  return (
    <PortalShell title={t.nav.scholarships}>
      <div className="space-y-5">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-2xl font-bold tracking-tight text-navy-950">
                Scholarship discovery
              </h2>
              <Badge variant="teal">Verified official catalogue</Badge>
            </div>
            <p className="mt-1 text-sm text-slate-600">
              Search verified Gujarat state and central government schemes for UG and PG students. Draft or unverified records are excluded.
            </p>
          </div>
          {pagination ? (
            <p className="text-xs font-medium text-slate-600" aria-live="polite">
              Showing {items.length} of {pagination.total_items} verified{" "}
              {pagination.total_items === 1 ? "scholarship" : "scholarships"}
            </p>
          ) : null}
        </div>

        <ScholarshipFilters
          filters={filters}
          onChange={handleFiltersChange}
          onReset={handleReset}
        />

        {filters.income_band ? (
          <p className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
            Income band filter uses the band&apos;s lower INR boundary so potentially applicable schemes are not hidden prematurely. Run a deterministic eligibility check on any scheme for exact interval evaluation.
          </p>
        ) : null}

        <DisclaimerBanner />

        {scholarshipsQuery.isPending ? (
          <LoadingSkeleton rows={4} />
        ) : scholarshipsQuery.isError ? (
          <ErrorState
            title="Unable to load scholarships"
            message={
              scholarshipsQuery.error instanceof Error
                ? scholarshipsQuery.error.message
                : "Scholarship Services could not be reached. Please try again."
            }
            onRetry={() => {
              void scholarshipsQuery.refetch();
            }}
          />
        ) : items.length === 0 ? (
          <EmptyState
            icon={<Search className="h-5 w-5" />}
            title="No verified scholarships match your filters"
            description="Try clearing your search terms or resetting filters to view all verified Gujarat state and central schemes."
            action={
              <Button type="button" variant="outline" size="sm" onClick={handleReset}>
                Reset filters
              </Button>
            }
          />
        ) : (
          <div className="space-y-4">
            <div className="grid gap-4 md:grid-cols-2">
              {items.map((scheme) => (
                <ScholarshipCard key={scheme.scheme_code} scheme={scheme} />
              ))}
            </div>

            {pagination && pagination.total_pages > 1 ? (
              <nav
                aria-label="Scholarships pagination"
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-700"
              >
                <span>
                  Page {pagination.page} of {pagination.total_pages} ({pagination.total_items} total)
                </span>
                <div className="flex items-center gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={pagination.page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                    Previous
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={pagination.page >= pagination.total_pages}
                    onClick={() => setPage((p) => p + 1)}
                  >
                    Next
                    <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                </div>
              </nav>
            ) : null}
          </div>
        )}
      </div>
    </PortalShell>
  );
}
