"use client";

import { Search, SlidersHorizontal } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/input";
import { PROVISIONAL_INCOME_BANDS } from "@/config/app";
import { useLanguage } from "@/lib/i18n/language-provider";
import type { Coverage, EducationLevel, ScholarshipCategory } from "@/types";

export interface ScholarshipFilterState {
  query: string;
  coverage: "" | Coverage;
  education_level: "" | EducationLevel;
  category: "" | ScholarshipCategory;
  income_band: string;
  sort: "relevance" | "deadline" | "verified";
}

export function ScholarshipFilters({
  filters,
  onChange,
  onReset,
}: {
  filters: ScholarshipFilterState;
  onChange: (next: ScholarshipFilterState) => void;
  onReset: () => void;
}) {
  const { t } = useLanguage();

  return (
    <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-4 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
      <div className="flex flex-col gap-3 sm:flex-row">
        <div className="relative flex-1">
          <Search
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400"
            aria-hidden="true"
          />
          <Input
            type="search"
            value={filters.query}
            onChange={(e) => onChange({ ...filters, query: e.target.value })}
            placeholder="Search by course, category, provider, or keyword..."
            aria-label="Search scholarships"
            className="pl-9"
          />
        </div>
        <Button variant="outline" onClick={onReset} className="shrink-0">
          <SlidersHorizontal className="h-4 w-4" aria-hidden="true" />
          Reset filters
        </Button>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <Select
          aria-label="Coverage"
          value={filters.coverage}
          onChange={(e) => onChange({ ...filters, coverage: e.target.value as "" | Coverage })}
        >
          <option value="">All coverage</option>
          <option value="gujarat_state">{t.categories.gujarat_state}</option>
          <option value="central">{t.categories.central}</option>
        </Select>

        <Select
          aria-label="Education level"
          value={filters.education_level}
          onChange={(e) =>
            onChange({ ...filters, education_level: e.target.value as "" | EducationLevel })
          }
        >
          <option value="">All levels (UG & PG)</option>
          <option value="ug">Undergraduate (UG)</option>
          <option value="pg">Postgraduate (PG)</option>
        </Select>

        <Select
          aria-label="Category"
          value={filters.category}
          onChange={(e) =>
            onChange({ ...filters, category: e.target.value as "" | ScholarshipCategory })
          }
        >
          <option value="">All categories</option>
          <option value="merit">{t.categories.merit}</option>
          <option value="means">{t.categories.means}</option>
          <option value="category_specific">{t.categories.category_specific}</option>
          <option value="disability">{t.categories.disability}</option>
          <option value="gender_specific">{t.categories.gender_specific}</option>
          <option value="special">{t.categories.special}</option>
        </Select>

        <Select
          aria-label="Provisional income band"
          value={filters.income_band}
          onChange={(e) => onChange({ ...filters, income_band: e.target.value })}
        >
          <option value="">Any income band</option>
          {PROVISIONAL_INCOME_BANDS.map((band) => (
            <option key={band.value} value={band.value}>
              {band.label}
            </option>
          ))}
        </Select>

        <Select
          aria-label="Sort results"
          value={filters.sort}
          onChange={(e) =>
            onChange({
              ...filters,
              sort: e.target.value as ScholarshipFilterState["sort"],
            })
          }
        >
          <option value="relevance">Sort: Relevance</option>
          <option value="deadline">Sort: Deadline (published)</option>
          <option value="verified">Sort: Recently verified</option>
        </Select>
      </div>
    </div>
  );
}
