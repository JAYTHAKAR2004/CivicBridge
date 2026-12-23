import { EndpointUnavailableError } from "@/lib/api/client";
import type { ConsentDecision, ConsentRecordItem, ConsentScope, IntegrationStatus, PaginatedResponse } from "@/types";

export const CONSENT_INTEGRATION_STATUS: IntegrationStatus = "interface_only";

/**
 * Planned Citizen Portal endpoints (Phase B):
 * - GET /api/v1/consent
 * - POST /api/v1/consent (server derives session_hash; client MUST NOT send it)
 * - POST /api/v1/consent/{consent_id}/revoke (append-only revocation event)
 *
 * NOTE: approved_fields was removed from the Portal consent_records schema
 * during Phase A integrity hardening.
 */
export async function listConsentRecords(): Promise<PaginatedResponse<ConsentRecordItem>> {
  throw new EndpointUnavailableError("GET /api/v1/consent");
}

export async function recordConsentDecision(_payload: {
  request_correlation_id: string;
  destination_origin: string;
  destination_network: string;
  purpose: string;
  decision: Exclude<ConsentDecision, "revoked">;
  scope: ConsentScope;
}): Promise<ConsentRecordItem> {
  void _payload;
  throw new EndpointUnavailableError("POST /api/v1/consent");
}

export async function revokeConsentRecord(_consentId: string): Promise<ConsentRecordItem> {
  void _consentId;
  throw new EndpointUnavailableError("POST /api/v1/consent/{consent_id}/revoke");
}
