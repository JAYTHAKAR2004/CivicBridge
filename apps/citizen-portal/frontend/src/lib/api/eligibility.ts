import { ApiClientError, apiFetch } from "@/lib/api/client";
import type {
  DeterministicEligibilityResponse,
  EducationLevel,
  IncomeBand,
  InstitutionType,
  IntegrationStatus,
  Locale,
  StudentProfile,
} from "@/types";

export const ELIGIBILITY_INTEGRATION_STATUS: IntegrationStatus = "connected";

const SCHOLARSHIPS_PROXY_BASE = "/api/scholarships";

export type ExtraSchemeAttributeValue = string | number | boolean | string[];

export interface EligibilityProfilePayload {
  study_state?: string;
  study_district?: string;
  education_level?: EducationLevel;
  course_name?: string;
  institution_type?: InstitutionType;
  academic_percentage?: number;
  current_year_of_study?: number;
  domicile_state?: string;
  annual_family_income?: number;
  income_band?: IncomeBand;
  reservation_category?: string;
  gender?: string;
  has_disability?: boolean;
  is_minority?: boolean;
  extra_scheme_attributes?: Record<string, ExtraSchemeAttributeValue>;
}

function cleanString(value: string | null | undefined): string | undefined {
  if (typeof value !== "string") return undefined;
  const trimmed = value.trim();
  return trimmed ? trimmed : undefined;
}

function sanitizeProfilePayload(
  raw: Partial<StudentProfile> & {
    extra_scheme_attributes?: Record<string, ExtraSchemeAttributeValue>;
  }
): EligibilityProfilePayload {
  const payload: EligibilityProfilePayload = {};

  const studyState = cleanString(raw.study_state);
  if (studyState) payload.study_state = studyState;

  const studyDistrict = cleanString(raw.study_district);
  if (studyDistrict) payload.study_district = studyDistrict;

  if (raw.education_level === "ug" || raw.education_level === "pg") {
    payload.education_level = raw.education_level;
  }

  const courseName = cleanString(raw.course_name);
  if (courseName) payload.course_name = courseName;

  if (raw.institution_type) {
    payload.institution_type = raw.institution_type;
  }

  if (typeof raw.academic_percentage === "number" && Number.isFinite(raw.academic_percentage)) {
    payload.academic_percentage = raw.academic_percentage;
  }

  if (
    typeof raw.current_year_of_study === "number" &&
    Number.isInteger(raw.current_year_of_study)
  ) {
    payload.current_year_of_study = raw.current_year_of_study;
  }

  const domicileState = cleanString(raw.domicile_state);
  if (domicileState) payload.domicile_state = domicileState;

  if (typeof raw.annual_family_income === "number" && Number.isFinite(raw.annual_family_income)) {
    payload.annual_family_income = raw.annual_family_income;
  }

  if (raw.income_band) {
    payload.income_band = raw.income_band;
  }

  const reservationCategory = cleanString(raw.reservation_category);
  if (reservationCategory) payload.reservation_category = reservationCategory;

  const gender = cleanString(raw.gender);
  if (gender) payload.gender = gender;

  if (typeof raw.has_disability === "boolean") {
    payload.has_disability = raw.has_disability;
  }

  if (typeof raw.is_minority === "boolean") {
    payload.is_minority = raw.is_minority;
  }

  if (raw.extra_scheme_attributes && Object.keys(raw.extra_scheme_attributes).length > 0) {
    payload.extra_scheme_attributes = raw.extra_scheme_attributes;
  }

  return payload;
}

/**
 * Evaluate deterministic scholarship eligibility via Phase C1 backend engine:
 * `POST /api/scholarships/{scholarship_id}/eligibility/evaluate`
 *
 * Architectural invariant: Eligibility is ALWAYS computed by the backend
 * deterministic Python rule engine — never in frontend JavaScript or inferred from LLM prose.
 */
export async function evaluateScholarshipEligibility(
  scholarshipId: string,
  studentAttributes: Partial<StudentProfile> & {
    extra_scheme_attributes?: Record<string, ExtraSchemeAttributeValue>;
  }
): Promise<DeterministicEligibilityResponse> {
  const trimmed = scholarshipId.trim();
  if (!trimmed) {
    throw new ApiClientError({
      message: "Scholarship identifier is required.",
      status: 400,
      code: "INVALID_SCHOLARSHIP_ID",
      retryable: false,
    });
  }

  const studentProfile = sanitizeProfilePayload(studentAttributes);
  return apiFetch<DeterministicEligibilityResponse>(
    `${SCHOLARSHIPS_PROXY_BASE}/${encodeURIComponent(trimmed)}/eligibility/evaluate`,
    {
      method: "POST",
      cache: "no-store",
      body: JSON.stringify({ student_profile: studentProfile }),
    }
  );
}

export async function evaluateEligibility(payload: {
  scheme_codes: string[];
  student_attributes: Partial<StudentProfile> & {
    extra_scheme_attributes?: Record<string, ExtraSchemeAttributeValue>;
  };
  lang?: Locale;
}): Promise<{ results: DeterministicEligibilityResponse[] }> {
  if (!payload.scheme_codes.length) {
    throw new ApiClientError({
      message: "At least one scholarship identifier is required.",
      status: 400,
      code: "INVALID_SCHOLARSHIP_ID",
      retryable: false,
    });
  }
  const results = await Promise.all(
    payload.scheme_codes.map((code) =>
      evaluateScholarshipEligibility(code, payload.student_attributes)
    )
  );
  return { results };
}
