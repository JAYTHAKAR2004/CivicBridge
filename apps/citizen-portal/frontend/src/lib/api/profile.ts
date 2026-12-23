import { EndpointUnavailableError } from "@/lib/api/client";
import type { IntegrationStatus, StudentProfile } from "@/types";

export const PROFILE_INTEGRATION_STATUS: IntegrationStatus = "interface_only";

/**
 * Planned Citizen Portal endpoints (Phase B):
 * - GET /api/v1/profile
 * - PATCH /api/v1/profile
 * - DELETE /api/v1/profile/fields/{field_name}
 * - DELETE /api/v1/profile
 */
export async function fetchProfile(): Promise<StudentProfile> {
  throw new EndpointUnavailableError("GET /api/v1/profile");
}

export async function updateProfile(_patch: Partial<StudentProfile>): Promise<StudentProfile> {
  void _patch;
  throw new EndpointUnavailableError("PATCH /api/v1/profile");
}

export async function deleteProfileField(_fieldName: string): Promise<StudentProfile> {
  void _fieldName;
  throw new EndpointUnavailableError("DELETE /api/v1/profile/fields/{field_name}");
}

export async function clearProfile(): Promise<{ cleared: boolean }> {
  throw new EndpointUnavailableError("DELETE /api/v1/profile");
}
