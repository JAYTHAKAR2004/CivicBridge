import { EndpointUnavailableError } from "@/lib/api/client";
import type { EligibilityResult, IntegrationStatus, Locale, StudentProfile } from "@/types";

export const ELIGIBILITY_INTEGRATION_STATUS: IntegrationStatus = "interface_only";

/**
 * Planned Scholarship Services endpoint (Phase E):
 * - POST /api/v1/eligibility/evaluate
 *
 * Architectural invariant: Eligibility is ALWAYS computed by the backend
 * deterministic Python rule engine — never in frontend JavaScript.
 */
export async function evaluateEligibility(_payload: {
  scheme_codes: string[];
  student_attributes: Partial<StudentProfile>;
  lang: Locale;
}): Promise<{ results: EligibilityResult[] }> {
  void _payload;
  throw new EndpointUnavailableError("POST /api/v1/eligibility/evaluate");
}
