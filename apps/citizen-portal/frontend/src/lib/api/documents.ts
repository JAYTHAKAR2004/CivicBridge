import { EndpointUnavailableError } from "@/lib/api/client";
import type { ApplicationStep, DocumentItem, IntegrationStatus, Locale, VerificationStatus } from "@/types";

export const DOCUMENTS_INTEGRATION_STATUS: IntegrationStatus = "interface_only";

export interface DocumentGuidanceResponse {
  scheme_code: string;
  documents: DocumentItem[];
  application_steps: ApplicationStep[];
  official_application_url: string | null;
  verification_status: VerificationStatus;
  is_stale: boolean;
  last_verified_at: string;
}

/**
 * Planned Scholarship Services endpoint (Phase C / Phase E):
 * - GET /api/v1/scholarships/{scheme_code}/documents
 */
export async function getDocumentGuidance(
  _schemeCode: string,
  _lang: Locale = "en"
): Promise<DocumentGuidanceResponse> {
  void _schemeCode;
  void _lang;
  throw new EndpointUnavailableError("GET /api/v1/scholarships/{scheme_code}/documents");
}
