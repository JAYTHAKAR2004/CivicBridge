import { appConfig } from "@/config/app";
import { apiFetch } from "@/lib/api/client";
import type { HealthResponse, ReadinessResponse } from "@/types";

export async function getPortalHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>(`${appConfig.portalApiBase}/api/v1/health/live`);
}

export async function getPortalReadiness(): Promise<ReadinessResponse> {
  return apiFetch<ReadinessResponse>(`${appConfig.portalApiBase}/api/v1/health/ready`);
}

export async function getScholarshipsHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>(`${appConfig.scholarshipsApiBase}/api/v1/health/live`);
}

export async function getScholarshipsReadiness(): Promise<ReadinessResponse> {
  return apiFetch<ReadinessResponse>(`${appConfig.scholarshipsApiBase}/api/v1/health/ready`);
}
