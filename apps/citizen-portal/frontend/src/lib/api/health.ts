import { apiFetch } from "@/lib/api/client";
import type { HealthResponse, ReadinessResponse } from "@/types";

export async function getPortalHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/api/portal/health/live", {
    cache: "no-store",
  });
}

export async function getPortalReadiness(): Promise<ReadinessResponse> {
  return apiFetch<ReadinessResponse>("/api/portal/health/ready", {
    cache: "no-store",
  });
}

export async function getScholarshipsHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/api/scholarships/health/live", {
    cache: "no-store",
  });
}

export async function getScholarshipsReadiness(): Promise<ReadinessResponse> {
  return apiFetch<ReadinessResponse>("/api/scholarships/health/ready", {
    cache: "no-store",
  });
}
