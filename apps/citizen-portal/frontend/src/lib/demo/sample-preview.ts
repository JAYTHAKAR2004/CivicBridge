/**
 * Explicitly isolated sample schema placeholders for layout preview only.
 * NEVER live government scholarship data, deadlines, or verified eligibility rules.
 */

import type { SchemeDetail } from "@/types";

export const SAMPLE_PREVIEW_SCHEMES: SchemeDetail[] = [
  {
    scheme_code: "sample_gj_ug_merit_preview",
    name: "Sample Merit Scholarship (Preview Placeholder)",
    provider: "Illustrative Gujarat State Department",
    coverage: "gujarat_state",
    categories: ["merit"],
    education_levels: ["ug"],
    financial_benefits: {
      summary: "Illustrative placeholder — verify real benefits on official guidelines.",
    },
    summary:
      "Schema preview demonstrating how verified merit-based undergraduate scholarships will appear once Phase C curation is connected.",
    application_deadline: null,
    deadline_status: "not_published",
    official_scheme_url: "https://www.digitalgujarat.gov.in/",
    official_application_url: "https://www.digitalgujarat.gov.in/",
    source_reference: "https://www.digitalgujarat.gov.in/",
    verification_status: "draft",
    is_stale: false,
    staleness_warning: "Preview placeholder record — not curated or verified.",
    last_verified_at: "2026-12-01T00:00:00Z",
    is_demo_sample: true,
    eligibility_overview: [
      "Enrollment in an undergraduate program in Gujarat (illustrative condition).",
      "Qualifying percentage threshold as published in official guidelines.",
    ],
    required_profile_fields: ["study_state", "education_level", "course_name", "academic_percentage"],
    application_steps: [
      {
        step_no: 1,
        title: "Review official notification",
        description: "Confirm active cycle criteria and deadlines on the official portal.",
        official_ref: "https://www.digitalgujarat.gov.in/",
      },
      {
        step_no: 2,
        title: "Prepare required certificates",
        description: "Gather verified marksheets and admission confirmation documents.",
        official_ref: "https://www.digitalgujarat.gov.in/",
      },
    ],
    documents: [
      {
        document_code: "sample_bonafide",
        document_name: "Institution Bonafide / Enrollment Certificate",
        is_mandatory: true,
        condition_note: null,
        purpose: "Confirms active UG/PG enrollment in Gujarat (illustrative).",
        official_instruction_ref: "https://www.digitalgujarat.gov.in/",
        source_reference: "https://www.digitalgujarat.gov.in/",
        last_verified_at: "2026-12-01T00:00:00Z",
      },
      {
        document_code: "sample_marksheet",
        document_name: "Latest Qualifying Examination Marksheet",
        is_mandatory: true,
        condition_note: null,
        purpose: "Used by issuing authority to verify academic criteria (illustrative).",
        official_instruction_ref: "https://www.digitalgujarat.gov.in/",
        source_reference: "https://www.digitalgujarat.gov.in/",
        last_verified_at: "2026-12-01T00:00:00Z",
      },
    ],
  },
  {
    scheme_code: "sample_central_means_preview",
    name: "Sample Means & Merit Scheme (Preview Placeholder)",
    provider: "Illustrative Central Ministry",
    coverage: "central",
    categories: ["means", "merit"],
    education_levels: ["ug", "pg"],
    financial_benefits: {
      summary: "Illustrative placeholder — official amount will display after curation.",
    },
    summary:
      "Schema preview illustrating central government means-based scholarships available to students studying in Gujarat.",
    application_deadline: null,
    deadline_status: "not_published",
    official_scheme_url: "https://scholarships.gov.in/",
    official_application_url: "https://scholarships.gov.in/",
    source_reference: "https://scholarships.gov.in/",
    verification_status: "draft",
    is_stale: false,
    staleness_warning: "Preview placeholder record — not curated or verified.",
    last_verified_at: "2026-12-01T00:00:00Z",
    is_demo_sample: true,
    eligibility_overview: [
      "Annual family income within officially published ceiling (illustrative condition).",
      "Admission to a recognized UG or PG institution (illustrative condition).",
    ],
    required_profile_fields: [
      "study_state",
      "education_level",
      "course_name",
      "annual_family_income",
      "income_band",
    ],
    application_steps: [
      {
        step_no: 1,
        title: "Verify scheme details on National Scholarship Portal",
        description: "Always validate eligibility and dates directly on scholarships.gov.in.",
        official_ref: "https://scholarships.gov.in/",
      },
    ],
    documents: [
      {
        document_code: "sample_income_cert",
        document_name: "Competent Authority Income Certificate",
        is_mandatory: true,
        condition_note: "Required for means-based evaluation (illustrative).",
        purpose: "Official income verification during government portal submission.",
        official_instruction_ref: "https://scholarships.gov.in/",
        source_reference: "https://scholarships.gov.in/",
        last_verified_at: "2026-12-01T00:00:00Z",
      },
    ],
  },
];
