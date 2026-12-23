import { EndpointUnavailableError } from "@/lib/api/client";
import type {
  Coverage,
  EducationLevel,
  IntegrationStatus,
  Locale,
  PaginatedResponse,
  ScholarshipCategory,
  SchemeDetail,
  SchemeSummary,
} from "@/types";

export const SCHOLARSHIPS_INTEGRATION_STATUS: IntegrationStatus = "interface_only";

export interface ScholarshipQueryParams {
  query?: string;
  coverage?: Coverage;
  education_level?: EducationLevel;
  category?: ScholarshipCategory;
  include_stale?: boolean;
  lang?: Locale;
  page?: number;
  page_size?: number;
  top_k?: number;
}

/**
 * Planned Scholarship Services endpoints (Phase C / Phase D):
 * - GET /api/v1/scholarships
 * - POST /api/v1/scholarships/search (top_k: default 10, min 1, max 20)
 * - GET /api/v1/scholarships/{scheme_code}
 */
export async function listScholarships(
  _params: ScholarshipQueryParams = {}
): Promise<PaginatedResponse<SchemeSummary>> {
  void _params;
  throw new EndpointUnavailableError("GET /api/v1/scholarships");
}

export async function searchScholarships(
  _params: ScholarshipQueryParams
): Promise<{ items: SchemeSummary[] }> {
  void _params;
  throw new EndpointUnavailableError("POST /api/v1/scholarships/search");
}

export async function getScholarshipDetail(_schemeCode: string): Promise<SchemeDetail> {
  void _schemeCode;
  throw new EndpointUnavailableError("GET /api/v1/scholarships/{scheme_code}");
}
