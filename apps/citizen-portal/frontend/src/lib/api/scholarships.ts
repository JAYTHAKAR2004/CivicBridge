import { ApiClientError, apiFetch } from "@/lib/api/client";
import type {
  Coverage,
  DeadlineStatus,
  DiscoveryRuleGroupItem,
  DocumentItem,
  EducationLevel,
  IncomeBand,
  IntegrationStatus,
  OfficialSourceItem,
  PaginatedResponse,
  ScholarshipCategory,
  ScholarshipFiltersMeta,
  ScholarshipSortOption,
  SchemeDetail,
  SchemeSummary,
  VerificationStatus,
} from "@/types";

export const SCHOLARSHIPS_INTEGRATION_STATUS: IntegrationStatus = "connected";

const SCHOLARSHIPS_PROXY_BASE = "/api/scholarships";

export interface ScholarshipQueryParams {
  query?: string;
  coverage?: Coverage | "";
  education_level?: EducationLevel | "";
  category?: ScholarshipCategory | "";
  income_ceiling?: number;
  income_band?: IncomeBand | "";
  status?: Exclude<VerificationStatus, "draft"> | "";
  include_stale?: boolean;
  sort?: ScholarshipSortOption;
  page?: number;
  page_size?: number;
}

interface RawScholarshipSummary {
  scholarship_id: string;
  scheme_code: string;
  name: string;
  summary: string;
  provider: string;
  coverage: string;
  categories: string[];
  education_levels: string[];
  financial_benefits: Record<string, unknown>;
  income_ceiling_inr?: number | null;
  application_deadline: string | null;
  deadline_status: string;
  official_scheme_url: string;
  official_application_url: string | null;
  source_reference: string;
  verification_status: string;
  is_stale: boolean;
  staleness_warning: string | null;
  last_verified_at: string;
  eligibility_evaluation_endpoint: string;
}

interface RawScholarshipDetail extends Omit<RawScholarshipSummary, "summary" | "source_reference"> {
  description: string;
  income_ceiling_operator?: string | null;
  application_start?: string | null;
  primary_source: OfficialSourceItem;
  official_sources: OfficialSourceItem[];
  eligibility_criteria: DiscoveryRuleGroupItem[];
  required_documents: Array<{
    document_code: string;
    document_name: string;
    is_mandatory: boolean;
    condition_note: string | null;
    purpose: string | null;
    official_instruction_ref: string | null;
    source_reference: string;
    last_verified_at: string;
  }>;
  disclaimer: string;
}

const SKIPPED_BENEFIT_META_KEYS = new Set(["currency", "period", "notes", "summary"]);

function humanizeKey(rawKey: string): string {
  return rawKey
    .replace(/_/g, " ")
    .replace(/\binr\b/gi, "INR")
    .replace(/\bug\b/gi, "UG")
    .replace(/\bpg\b/gi, "PG")
    .replace(/^\w/, (c) => c.toUpperCase());
}

function formatScalarBenefit(value: unknown): string | null {
  if (typeof value === "string") {
    const trimmed = value.trim();
    if (!trimmed || trimmed.toLowerCase() === "unknown") return null;
    return trimmed;
  }
  if (typeof value === "number" && Number.isFinite(value)) {
    return `₹${value.toLocaleString("en-IN")}`;
  }
  return null;
}

/**
 * Deterministically extract readable benefit lines from verified backend
 * `financial_benefits` JSON objects without inventing numbers or rendering
 * raw objects as React children.
 */
export function extractFinancialBenefitLines(
  benefits: Record<string, unknown> | null | undefined
): Array<{ label: string; value: string }> {
  if (!benefits || typeof benefits !== "object") return [];
  const lines: Array<{ label: string; value: string }> = [];

  for (const [key, rawVal] of Object.entries(benefits)) {
    if (SKIPPED_BENEFIT_META_KEYS.has(key)) continue;
    const scalar = formatScalarBenefit(rawVal);
    if (scalar) {
      lines.push({ label: humanizeKey(key), value: scalar });
      continue;
    }
    if (rawVal && typeof rawVal === "object" && !Array.isArray(rawVal)) {
      const subParts: string[] = [];
      for (const [subKey, subVal] of Object.entries(rawVal as Record<string, unknown>)) {
        const subScalar = formatScalarBenefit(subVal);
        if (subScalar) {
          subParts.push(`${humanizeKey(subKey)}: ${subScalar}`);
        }
      }
      if (subParts.length > 0) {
        lines.push({ label: humanizeKey(key), value: subParts.join(" · ") });
      }
    }
  }
  return lines;
}

export function formatFinancialBenefitsSummary(
  benefits: Record<string, unknown> | null | undefined,
  fallbackText?: string
): string {
  if (benefits && typeof benefits.summary === "string" && benefits.summary.trim()) {
    return benefits.summary.trim();
  }
  const lines = extractFinancialBenefitLines(benefits);
  if (lines.length > 0) {
    return lines
      .slice(0, 2)
      .map((item) => `${item.label}: ${item.value}`)
      .join(" | ");
  }
  return fallbackText?.trim() || "Refer to official scheme portal for verified benefit rates.";
}

/**
 * Conservative lower-bound INR mapping for provisional income bands.
 * Backend `income_ceiling` returns schemes whose verified income cap >= supplied INR,
 * so using the band's lower bound never hides schemes a student in that band may qualify for.
 */
export function incomeBandToMinCeiling(band?: string | null): number | undefined {
  switch (band) {
    case "below_1_lakh":
      return undefined;
    case "1_to_2_lakh":
      return 100_000;
    case "2_to_3_lakh":
      return 200_000;
    case "3_to_6_lakh":
      return 300_000;
    case "6_to_8_lakh":
      return 600_000;
    case "8_to_10_lakh":
      return 800_000;
    case "above_10_lakh":
      return 1_000_000;
    default:
      return undefined;
  }
}

function mapSummaryRecord(raw: RawScholarshipSummary): SchemeSummary {
  const normalizedBenefits: SchemeSummary["financial_benefits"] = {
    ...raw.financial_benefits,
    summary: formatFinancialBenefitsSummary(raw.financial_benefits, raw.summary),
  };

  return {
    scholarship_id: raw.scholarship_id,
    scheme_code: raw.scheme_code,
    name: raw.name,
    summary: raw.summary,
    provider: raw.provider,
    coverage: raw.coverage as Coverage,
    categories: raw.categories as ScholarshipCategory[],
    education_levels: raw.education_levels as EducationLevel[],
    financial_benefits: normalizedBenefits,
    income_ceiling_inr: raw.income_ceiling_inr ?? null,
    application_deadline: raw.application_deadline,
    deadline_status: raw.deadline_status as DeadlineStatus,
    official_scheme_url: raw.official_scheme_url,
    official_application_url: raw.official_application_url,
    source_reference: raw.source_reference,
    verification_status: raw.verification_status as VerificationStatus,
    is_stale: raw.is_stale,
    staleness_warning: raw.staleness_warning,
    last_verified_at: raw.last_verified_at,
    eligibility_evaluation_endpoint: raw.eligibility_evaluation_endpoint,
    is_demo_sample: false,
  };
}

function mapDetailRecord(raw: RawScholarshipDetail): SchemeDetail {
  const mappedDocs: DocumentItem[] = (raw.required_documents ?? []).map((doc) => ({
    document_code: doc.document_code,
    document_name: doc.document_name,
    description: doc.purpose,
    is_mandatory: doc.is_mandatory,
    condition_note: doc.condition_note,
    purpose: doc.purpose,
    official_instruction_ref: doc.official_instruction_ref,
    source_reference: doc.source_reference,
    last_verified_at: doc.last_verified_at,
  }));

  const requiredFields = new Set<string>();
  const overviewItems: string[] = [];
  for (const group of raw.eligibility_criteria ?? []) {
    for (const rule of group.rules ?? []) {
      if (rule.profile_field) {
        requiredFields.add(rule.profile_field);
      }
      if (rule.description) {
        overviewItems.push(rule.description);
      }
    }
  }

  const normalizedBenefits: SchemeDetail["financial_benefits"] = {
    ...raw.financial_benefits,
    summary: formatFinancialBenefitsSummary(raw.financial_benefits, raw.description),
  };

  return {
    scholarship_id: raw.scholarship_id,
    scheme_code: raw.scheme_code,
    name: raw.name,
    summary: raw.description,
    description: raw.description,
    provider: raw.provider,
    coverage: raw.coverage as Coverage,
    categories: raw.categories as ScholarshipCategory[],
    education_levels: raw.education_levels as EducationLevel[],
    financial_benefits: normalizedBenefits,
    income_ceiling_inr: raw.income_ceiling_inr ?? null,
    income_ceiling_operator: raw.income_ceiling_operator ?? null,
    application_start: raw.application_start ?? null,
    application_deadline: raw.application_deadline,
    deadline_status: raw.deadline_status as DeadlineStatus,
    official_scheme_url: raw.official_scheme_url,
    official_application_url: raw.official_application_url,
    source_reference: raw.primary_source?.official_url || raw.official_scheme_url,
    primary_source: raw.primary_source,
    official_sources: raw.official_sources ?? [],
    eligibility_criteria: raw.eligibility_criteria ?? [],
    required_documents: mappedDocs,
    documents: mappedDocs,
    application_steps: [],
    eligibility_overview: overviewItems,
    required_profile_fields: Array.from(requiredFields),
    verification_status: raw.verification_status as VerificationStatus,
    is_stale: raw.is_stale,
    staleness_warning: raw.staleness_warning,
    last_verified_at: raw.last_verified_at,
    eligibility_evaluation_endpoint: raw.eligibility_evaluation_endpoint,
    disclaimer: raw.disclaimer,
    is_demo_sample: false,
  };
}

export async function listScholarships(
  params: ScholarshipQueryParams = {}
): Promise<PaginatedResponse<SchemeSummary>> {
  const qs = new URLSearchParams();
  const trimmedQ = params.query?.trim();
  if (trimmedQ) qs.set("q", trimmedQ);
  if (params.coverage) qs.set("coverage", params.coverage);
  if (params.education_level) qs.set("education_level", params.education_level);
  if (params.category) qs.set("category", params.category);

  const ceiling =
    params.income_ceiling !== undefined
      ? params.income_ceiling
      : incomeBandToMinCeiling(params.income_band);
  if (ceiling !== undefined) {
    qs.set("income_ceiling", String(ceiling));
  }
  if (params.status) qs.set("status", params.status);
  if (params.include_stale) qs.set("include_stale", "true");
  if (params.sort) qs.set("sort", params.sort);
  if (params.page) qs.set("page", String(params.page));
  if (params.page_size) qs.set("page_size", String(params.page_size));

  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  const raw = await apiFetch<PaginatedResponse<RawScholarshipSummary>>(
    `${SCHOLARSHIPS_PROXY_BASE}${suffix}`,
    { cache: "no-store" }
  );

  // Defense-in-depth: never display draft schemes even if upstream ever included one.
  const nonDraftItems = (raw.items ?? [])
    .filter((item) => item.verification_status !== "draft")
    .map(mapSummaryRecord);

  return {
    items: nonDraftItems,
    pagination: raw.pagination,
  };
}

export async function getScholarshipFilters(
  includeStale = false
): Promise<ScholarshipFiltersMeta> {
  const suffix = includeStale ? "?include_stale=true" : "";
  return apiFetch<ScholarshipFiltersMeta>(`${SCHOLARSHIPS_PROXY_BASE}/filters${suffix}`, {
    cache: "no-store",
  });
}

export async function getScholarshipDetail(schemeCode: string): Promise<SchemeDetail> {
  const trimmed = schemeCode.trim();
  if (!trimmed) {
    throw new ApiClientError({
      message: "Scholarship identifier is required.",
      status: 400,
      code: "INVALID_SCHOLARSHIP_ID",
      retryable: false,
    });
  }
  const raw = await apiFetch<RawScholarshipDetail>(
    `${SCHOLARSHIPS_PROXY_BASE}/${encodeURIComponent(trimmed)}`,
    { cache: "no-store" }
  );
  if (raw.verification_status === "draft") {
    throw new ApiClientError({
      message: "Scholarship not found.",
      status: 404,
      code: "SCHOLARSHIP_NOT_FOUND",
      retryable: false,
    });
  }
  return mapDetailRecord(raw);
}
