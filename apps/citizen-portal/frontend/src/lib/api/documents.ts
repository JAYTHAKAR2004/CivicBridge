import { ApiClientError, apiFetch } from "@/lib/api/client";
import type {
  ApplicationStep,
  DocumentItem,
  IntegrationStatus,
  Locale,
  OfficialSourceItem,
  VerificationStatus,
} from "@/types";

export const DOCUMENTS_INTEGRATION_STATUS: IntegrationStatus = "connected";

const SCHOLARSHIPS_PROXY_BASE = "/api/scholarships";

interface RawDocumentGuidanceItem {
  document_code: string;
  document_name: string;
  description: string | null;
  is_mandatory: boolean;
  condition_note: string | null;
  issuing_authority: string | null;
  accepted_formats: string[] | null;
  instructions: string | null;
  official_instruction_ref: string | null;
  source_reference: string;
  last_verified_at: string;
  translation_fallback: boolean;
}

interface RawScholarshipDocumentsResponse {
  scholarship_id: string;
  scheme_name: string;
  official_application_url: string | null;
  application_steps: Array<Record<string, unknown>>;
  documents: RawDocumentGuidanceItem[];
  total_documents: number;
  mandatory_count: number;
  optional_count: number;
  official_sources: OfficialSourceItem[];
  verification_status: string;
  is_stale: boolean;
  staleness_warning: string | null;
  last_verified_at: string;
  language: Locale;
  disclaimer: string;
}

export interface DocumentGuidanceResponse {
  scholarship_id: string;
  scheme_code: string;
  scheme_name: string;
  documents: DocumentItem[];
  total_documents: number;
  mandatory_count: number;
  optional_count: number;
  application_steps: ApplicationStep[];
  official_sources: OfficialSourceItem[];
  official_application_url: string | null;
  verification_status: VerificationStatus;
  is_stale: boolean;
  staleness_warning: string | null;
  last_verified_at: string;
  language: Locale;
  translation_fallback: boolean;
  disclaimer: string;
}

function mapApplicationSteps(rawSteps: Array<Record<string, unknown>>): ApplicationStep[] {
  const steps: ApplicationStep[] = [];
  for (const [idx, item] of (rawSteps ?? []).entries()) {
    if (!item || typeof item !== "object") continue;
    const title = typeof item.title === "string" ? item.title.trim() : "";
    const description = typeof item.description === "string" ? item.description.trim() : "";
    if (!title && !description) continue;
    const stepNo =
      typeof item.step_no === "number" && Number.isFinite(item.step_no) ? item.step_no : idx + 1;
    steps.push({
      step_no: stepNo,
      title: title || `Step ${stepNo}`,
      description,
      official_ref: typeof item.official_ref === "string" ? item.official_ref : null,
    });
  }
  return steps;
}

export async function getDocumentGuidance(
  schemeCode: string,
  lang: Locale = "en",
  isMandatory?: boolean
): Promise<DocumentGuidanceResponse> {
  const trimmed = schemeCode.trim();
  if (!trimmed) {
    throw new ApiClientError({
      message: "Scholarship identifier is required.",
      status: 400,
      code: "INVALID_SCHOLARSHIP_ID",
      retryable: false,
    });
  }

  const qs = new URLSearchParams({ lang });
  if (typeof isMandatory === "boolean") {
    qs.set("is_mandatory", String(isMandatory));
  }

  const raw = await apiFetch<RawScholarshipDocumentsResponse>(
    `${SCHOLARSHIPS_PROXY_BASE}/${encodeURIComponent(trimmed)}/documents?${qs.toString()}`,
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

  const documents: DocumentItem[] = (raw.documents ?? []).map((doc) => ({
    document_code: doc.document_code,
    document_name: doc.document_name,
    description: doc.description,
    purpose: doc.description,
    is_mandatory: doc.is_mandatory,
    condition_note: doc.condition_note,
    issuing_authority: doc.issuing_authority,
    accepted_formats: doc.accepted_formats,
    instructions: doc.instructions,
    official_instruction_ref: doc.official_instruction_ref,
    source_reference: doc.source_reference,
    last_verified_at: doc.last_verified_at,
    translation_fallback: doc.translation_fallback,
  }));

  return {
    scholarship_id: raw.scholarship_id,
    scheme_code: raw.scholarship_id,
    scheme_name: raw.scheme_name,
    documents,
    total_documents: raw.total_documents,
    mandatory_count: raw.mandatory_count,
    optional_count: raw.optional_count,
    application_steps: mapApplicationSteps(raw.application_steps),
    official_sources: raw.official_sources ?? [],
    official_application_url: raw.official_application_url,
    verification_status: raw.verification_status as VerificationStatus,
    is_stale: raw.is_stale,
    staleness_warning: raw.staleness_warning,
    last_verified_at: raw.last_verified_at,
    language: raw.language,
    translation_fallback: documents.some((d) => Boolean(d.translation_fallback)),
    disclaimer: raw.disclaimer,
  };
}
