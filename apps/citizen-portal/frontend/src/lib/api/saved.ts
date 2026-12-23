import { EndpointUnavailableError } from "@/lib/api/client";
import type { IntegrationStatus, PaginatedResponse, SavedScholarship } from "@/types";

export const SAVED_INTEGRATION_STATUS: IntegrationStatus = "interface_only";

/**
 * Planned Citizen Portal endpoints (Phase B):
 * - GET /api/v1/saved
 * - POST /api/v1/saved (201 Created for new, 200 OK for existing duplicate)
 * - DELETE /api/v1/saved/{saved_id}
 * - PATCH /api/v1/saved/{saved_id}/checklist/{document_code}
 */
export async function listSavedScholarships(): Promise<PaginatedResponse<SavedScholarship>> {
  throw new EndpointUnavailableError("GET /api/v1/saved");
}

export async function saveScholarship(_payload: {
  scheme_code: string;
  source_network_origin: string;
  scheme_name: string;
  provider: string;
}): Promise<{ item: SavedScholarship; created: boolean }> {
  void _payload;
  throw new EndpointUnavailableError("POST /api/v1/saved");
}

export async function removeSavedScholarship(_savedId: string): Promise<void> {
  void _savedId;
  throw new EndpointUnavailableError("DELETE /api/v1/saved/{saved_id}");
}

export async function toggleChecklistItem(
  _savedId: string,
  _documentCode: string,
  _isChecked: boolean
): Promise<void> {
  void _savedId;
  void _documentCode;
  void _isChecked;
  throw new EndpointUnavailableError("PATCH /api/v1/saved/{saved_id}/checklist/{document_code}");
}
