/**
 * Frontend domain types strictly aligned with shared/common/enums.py,
 * shared/schemas/scholarship.py, and docs/api/api-design.md.
 */

export type Locale = "en" | "gu" | "hi";

export type Coverage = "gujarat_state" | "central";
export type EducationLevel = "ug" | "pg";
export type InstitutionType =
  | "government"
  | "grant_in_aid"
  | "self_financed"
  | "private"
  | "central"
  | "unknown";

export type ScholarshipCategory =
  | "merit"
  | "means"
  | "category_specific"
  | "disability"
  | "gender_specific"
  | "special";

export type EligibilityStatus =
  | "potentially_eligible"
  | "not_eligible"
  | "insufficient_information";

export type DeadlineStatus =
  | "published"
  | "not_published"
  | "closed"
  | "rolling"
  | "needs_reverification";

export type VerificationStatus = "verified" | "draft" | "stale" | "archived";

export type ConsentDecision = "approved" | "declined" | "revoked";
export type ConsentScope = "single_request" | "session_origin";

export type IncomeBand =
  | "below_1_lakh"
  | "1_to_2_lakh"
  | "2_to_3_lakh"
  | "3_to_6_lakh"
  | "6_to_8_lakh"
  | "8_to_10_lakh"
  | "above_10_lakh";

export type IntegrationStatus = "connected" | "interface_only" | "unavailable";

export interface HealthResponse {
  status: string;
  service: string;
}

export interface ReadinessResponse {
  status: string;
  service: string;
  checks: Record<string, string>;
}

export interface ErrorDetail {
  field: string | null;
  issue: string;
}

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: ErrorDetail[] | Record<string, unknown> | null;
    request_id: string;
    retryable: boolean;
  };
}

export interface PaginationMeta {
  page: number;
  page_size: number;
  total_items: number;
  total_pages: number;
}

export interface PaginatedResponse<T> {
  items: T[];
  pagination: PaginationMeta;
}

export type ScholarshipSortOption =
  | "name_asc"
  | "name_desc"
  | "deadline_asc"
  | "deadline_desc"
  | "verified_desc"
  | "income_ceiling_asc"
  | "income_ceiling_desc";

export interface OfficialSourceItem {
  portal_name: string;
  authority: string;
  official_url: string;
  source_type: string;
  last_verified_at: string;
}

export interface DiscoveryRuleItem {
  rule_code: string;
  profile_field: string;
  operator: string;
  expected_value: unknown;
  is_mandatory: boolean;
  description: string;
  exception_notes?: string | null;
  source_reference: string;
  last_verified_at: string;
}

export interface DiscoveryRuleGroupItem {
  group_code: string;
  condition_type: string;
  is_mandatory: boolean;
  display_order: number;
  description?: string | null;
  rules: DiscoveryRuleItem[];
}

export interface ScholarshipFiltersMeta {
  coverage_options: string[];
  education_levels: string[];
  categories: string[];
  verification_statuses: string[];
  deadline_statuses: string[];
  income_ceiling_range: {
    min_inr?: number | null;
    max_inr?: number | null;
  };
  sort_options: ScholarshipSortOption[];
  total_discoverable_schemes: number;
}

export interface ApplicationStep {
  step_no: number;
  title: string;
  description: string;
  localized?: Record<string, Record<string, string>>;
  official_ref?: string | null;
}

export interface SchemeSummary {
  scholarship_id?: string;
  scheme_code: string;
  name: string;
  provider: string;
  coverage: Coverage;
  categories: ScholarshipCategory[];
  education_levels?: EducationLevel[];
  financial_benefits: {
    summary?: string;
    tuition_support?: string | Record<string, unknown>;
    stipend?: string;
    notes?: string;
    [key: string]: unknown;
  };
  income_ceiling_inr?: number | null;
  summary?: string;
  application_deadline: string | null;
  deadline_status: DeadlineStatus;
  official_scheme_url: string;
  official_application_url: string | null;
  source_reference: string;
  verification_status: VerificationStatus;
  is_stale: boolean;
  staleness_warning: string | null;
  last_verified_at: string;
  eligibility_evaluation_endpoint?: string;
  retrieval_score?: number | null;
  retrieval_mode?: string | null;
  translation_fallback?: boolean;
  /** Clearly marks isolated preview/demo records (never live government data). */
  is_demo_sample?: boolean;
}

export interface DocumentItem {
  document_code: string;
  document_name: string;
  description?: string | null;
  is_mandatory: boolean;
  condition_note: string | null;
  purpose: string | null;
  issuing_authority?: string | null;
  accepted_formats?: string[] | null;
  instructions?: string | null;
  official_instruction_ref: string | null;
  source_reference: string;
  last_verified_at: string;
  translation_fallback?: boolean;
}

export interface SchemeDetail extends SchemeSummary {
  description?: string;
  income_ceiling_operator?: string | null;
  application_start?: string | null;
  primary_source?: OfficialSourceItem;
  official_sources?: OfficialSourceItem[];
  eligibility_criteria?: DiscoveryRuleGroupItem[];
  required_documents?: DocumentItem[];
  application_steps: ApplicationStep[];
  documents: DocumentItem[];
  eligibility_overview?: string[];
  required_profile_fields?: string[];
  disclaimer?: string;
}

export interface CriterionOutcome {
  rule_code: string;
  group_code: string;
  profile_field: string;
  operator: string;
  outcome: string;
  is_mandatory: boolean;
  description: string;
  reason: string;
  source_reference: string;
  expected_value?: unknown;
  provided_value_present: boolean;
  exception_notes?: string | null;
  last_verified_at?: string | null;
}

export interface DeterministicEligibilityResponse {
  scholarship_id: string;
  eligibility_status: EligibilityStatus;
  status_label: string;
  evaluated_at: string;
  satisfied_criteria: CriterionOutcome[];
  unmet_criteria: CriterionOutcome[];
  missing_information: CriterionOutcome[];
  warnings: string[];
  explanation: string;
  profile_fields_used: string[];
  disclaimer: string;
}

export interface ConditionOutcome {
  rule_code: string;
  group_code: string;
  profile_field: string | null;
  description: string;
  provided_value: unknown;
  reason_requested: string | null;
  exception_notes: string | null;
  source_reference: string;
  last_verified_at: string | null;
}

export interface EligibilityResult {
  scheme_code: string;
  eligibility_status: EligibilityStatus;
  status_label: string;
  verification_status: VerificationStatus;
  is_stale: boolean;
  income_evaluation_note: string | null;
  satisfied_conditions: ConditionOutcome[];
  unmet_conditions: ConditionOutcome[];
  missing_conditions: ConditionOutcome[];
  disclaimer: string;
}

export interface StudentProfile {
  study_state?: string | null;
  study_district?: string | null;
  education_level?: EducationLevel | null;
  course_name?: string | null;
  institution_type?: InstitutionType | null;
  academic_percentage?: number | null;
  current_year_of_study?: number | null;
  domicile_state?: string | null;
  annual_family_income?: number | null;
  income_band?: IncomeBand | null;
  reservation_category?: string | null;
  gender?: string | null;
  has_disability?: boolean | null;
  is_minority?: boolean | null;
  preferred_language?: Locale;
  updated_at?: string;
}

export interface SavedScholarship {
  id: string;
  scheme_code: string;
  source_network_origin: string;
  scheme_name: string;
  provider: string;
  coverage: Coverage | null;
  financial_benefits_snapshot: Record<string, unknown>;
  last_eligibility_status: EligibilityStatus | null;
  application_deadline: string | null;
  deadline_status: DeadlineStatus;
  official_scheme_url: string | null;
  official_application_url: string | null;
  scheme_verification_status: VerificationStatus | null;
  source_verified_at: string | null;
  notes: string | null;
  saved_at: string;
  checklist_items: Array<{
    id: string;
    document_code: string;
    document_name: string;
    is_mandatory: boolean;
    is_checked: boolean;
    official_instruction_ref: string | null;
  }>;
}

export interface ConsentRecordItem {
  id: string;
  parent_consent_id: string | null;
  destination_origin: string;
  destination_network: string;
  purpose: string;
  decision: ConsentDecision;
  scope: ConsentScope;
  expires_at: string | null;
  revoked_at: string | null;
  created_at: string;
}

export interface UserAccount {
  id: string;
  email: string;
  preferred_language: Locale;
}

export interface AssistantCitationItem {
  source_url: string;
  scheme_code?: string | null;
  label: string;
}

export interface AssistantScholarshipSummary {
  scholarship_id: string;
  scheme_code: string;
  name: string;
  summary: string;
  provider: string;
  coverage: string;
  categories: string[];
  education_levels: string[];
  financial_benefits: Record<string, unknown>;
  income_ceiling_inr?: number | null;
  application_deadline?: string | null;
  deadline_status: string;
  official_scheme_url: string;
  official_application_url?: string | null;
  source_reference: string;
  verification_status: string;
  is_stale: boolean;
  staleness_warning?: string | null;
  last_verified_at: string;
  eligibility_evaluation_endpoint: string;
}

export interface AssistantCriterionOutcome {
  rule_code: string;
  group_code: string;
  profile_field: string;
  operator: string;
  outcome: string;
  is_mandatory: boolean;
  description: string;
  reason: string;
  source_reference: string;
  expected_value?: unknown;
  provided_value_present: boolean;
  exception_notes?: string | null;
  last_verified_at?: string | null;
}

export interface AssistantEligibilityResult {
  scholarship_id: string;
  eligibility_status: EligibilityStatus;
  status_label: string;
  evaluated_at: string;
  satisfied_criteria: AssistantCriterionOutcome[];
  unmet_criteria: AssistantCriterionOutcome[];
  missing_information: AssistantCriterionOutcome[];
  warnings: string[];
  explanation: string;
  profile_fields_used: string[];
  disclaimer: string;
}

export interface AssistantDocumentGuidanceItem {
  document_code: string;
  document_name: string;
  description?: string | null;
  is_mandatory: boolean;
  condition_note?: string | null;
  issuing_authority?: string | null;
  accepted_formats?: string[] | null;
  instructions?: string | null;
  official_instruction_ref?: string | null;
  source_reference: string;
  last_verified_at: string;
  translation_fallback: boolean;
}

export interface AssistantDocumentGuidance {
  scholarship_id: string;
  scheme_name: string;
  official_application_url?: string | null;
  application_steps: Array<Record<string, unknown>>;
  documents: AssistantDocumentGuidanceItem[];
  total_documents: number;
  mandatory_count: number;
  optional_count: number;
  official_sources: Array<{
    portal_name: string;
    authority: string;
    official_url: string;
    source_type: string;
    last_verified_at: string;
  }>;
  verification_status: string;
  is_stale: boolean;
  staleness_warning?: string | null;
  last_verified_at: string;
  language: Locale;
  disclaimer: string;
}

export interface AssistantChatResponse {
  conversation_id: string;
  assistant_message: string;
  detected_intent: string;
  language: Locale;
  relevant_scholarships: AssistantScholarshipSummary[];
  eligibility_results: AssistantEligibilityResult[];
  document_guidance: AssistantDocumentGuidance[];
  citations: AssistantCitationItem[];
  follow_up_questions: string[];
  clarification_required: boolean;
  llm_used: boolean;
  llm_status: string;
  translation_fallback: boolean;
  disclaimer: string;
}

export interface AssistantConversationSummary {
  conversation_id: string;
  language: Locale;
  last_intent?: string | null;
  message_count: number;
  created_at: string;
  updated_at: string;
  expires_at: string;
}

export interface AssistantConversationListResponse {
  conversations: AssistantConversationSummary[];
  total_conversations: number;
}

export interface AssistantConversationDetailResponse {
  conversation_id: string;
  language: Locale;
  last_intent?: string | null;
  message_count: number;
  context_fields_present: string[];
  messages: Array<{
    role: string;
    content: string;
    language: Locale;
    detected_intent?: string | null;
    metadata: Record<string, unknown>;
    created_at: string;
  }>;
  created_at: string;
  updated_at: string;
  expires_at: string;
}

export interface ChatMessageItem {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  timestamp: string;
  sources?: Array<{
    label: string;
    url: string;
    verifiedAt?: string;
  }>;
  status?: "sent" | "pending" | "unavailable" | "error";
  detectedIntent?: string;
  relevantScholarships?: AssistantScholarshipSummary[];
  eligibilityResults?: AssistantEligibilityResult[];
  documentGuidance?: AssistantDocumentGuidance[];
  followUpQuestions?: string[];
  clarificationRequired?: boolean;
  translationFallback?: boolean;
  llmUsed?: boolean;
  llmStatus?: string;
  disclaimer?: string;
}
