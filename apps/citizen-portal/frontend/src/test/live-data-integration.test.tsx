import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactElement } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import DocumentsPage from "@/app/documents/page";
import EligibilityAssessmentPage from "@/app/eligibility/[id]/page";
import ScholarshipDetailPage from "@/app/scholarships/[id]/page";
import ScholarshipsPage from "@/app/scholarships/page";
import { AuthProvider } from "@/components/providers/auth-provider";
import {
  extractFinancialBenefitLines,
  formatFinancialBenefitsSummary,
  getScholarshipDetail,
  incomeBandToMinCeiling,
  listScholarships,
} from "@/lib/api/scholarships";
import { LanguageProvider } from "@/lib/i18n/language-provider";

let mockedRouteId = "GJ-MYSY-UG";

vi.mock("next/navigation", () => ({
  usePathname: () => "/scholarships",
  useParams: () => ({ id: mockedRouteId }),
  useRouter: () => ({
    push: vi.fn(),
    replace: vi.fn(),
    prefetch: vi.fn(),
  }),
}));

function renderPage(ui: ReactElement) {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <LanguageProvider>
        <AuthProvider>{ui}</AuthProvider>
      </LanguageProvider>
    </QueryClientProvider>
  );
}

const SAMPLE_BACKEND_MYSY_SUMMARY = {
  scholarship_id: "GJ-MYSY-UG",
  scheme_code: "GJ-MYSY-UG",
  name: "Mukhyamantri Yuva Swavalamban Yojana (MYSY)",
  summary: "Flagship Gujarat merit-cum-means scholarship for undergraduate students.",
  provider: "Government of Gujarat",
  coverage: "gujarat_state",
  categories: ["merit", "means"],
  education_levels: ["ug"],
  financial_benefits: {
    currency: "INR",
    period: "annual",
    tuition_support: {
      medical_dental: "Up to INR 2,00,000/year",
      engineering_tech: "Up to INR 50,000/year",
    },
    hostel_assistance: "INR 12,000/year",
  },
  income_ceiling_inr: 600_000,
  application_deadline: null,
  deadline_status: "needs_reverification",
  official_scheme_url: "https://mysy.guj.nic.in",
  official_application_url: "https://mysy.guj.nic.in",
  source_reference: "https://mysy.guj.nic.in",
  verification_status: "verified",
  is_stale: false,
  staleness_warning: null,
  last_verified_at: "2026-12-01T00:00:00Z",
  eligibility_evaluation_endpoint: "/api/v1/scholarships/GJ-MYSY-UG/eligibility/evaluate",
};

const SAMPLE_BACKEND_MYSY_DETAIL = {
  scholarship_id: "GJ-MYSY-UG",
  scheme_code: "GJ-MYSY-UG",
  name: "Mukhyamantri Yuva Swavalamban Yojana (MYSY)",
  description: "Flagship Gujarat merit-cum-means scholarship for undergraduate students.",
  provider: "Government of Gujarat",
  coverage: "gujarat_state",
  categories: ["merit", "means"],
  education_levels: ["ug"],
  financial_benefits: SAMPLE_BACKEND_MYSY_SUMMARY.financial_benefits,
  income_ceiling_inr: 600_000,
  income_ceiling_operator: "lte",
  application_start: null,
  application_deadline: null,
  deadline_status: "needs_reverification",
  official_scheme_url: "https://mysy.guj.nic.in",
  official_application_url: "https://mysy.guj.nic.in",
  primary_source: {
    portal_name: "MYSY Official Portal",
    authority: "Government of Gujarat",
    official_url: "https://mysy.guj.nic.in",
    source_type: "portal_page",
    last_verified_at: "2026-12-01T00:00:00Z",
  },
  official_sources: [
    {
      portal_name: "MYSY Official Portal",
      authority: "Government of Gujarat",
      official_url: "https://mysy.guj.nic.in",
      source_type: "portal_page",
      last_verified_at: "2026-12-01T00:00:00Z",
    },
  ],
  eligibility_criteria: [
    {
      group_code: "core_eligibility",
      condition_type: "all_of",
      is_mandatory: true,
      display_order: 1,
      description: "Core mandatory criteria for fresh UG MYSY applicants.",
      rules: [
        {
          rule_code: "mysy_income_cap",
          profile_field: "annual_family_income",
          operator: "lte",
          expected_value: 600_000,
          is_mandatory: true,
          description: "Annual family income must not exceed INR 6,00,000.",
          exception_notes: null,
          source_reference: "https://mysy.guj.nic.in",
          last_verified_at: "2026-12-01T00:00:00Z",
        },
        {
          rule_code: "mysy_percentile",
          profile_field: "extra_scheme_attributes.class12_percentile",
          operator: "gte",
          expected_value: 80,
          is_mandatory: true,
          description: "Fresh degree applicants must score at least the 80th percentile in Class 12.",
          exception_notes: "Renewals require 50% marks.",
          source_reference: "https://mysy.guj.nic.in",
          last_verified_at: "2026-12-01T00:00:00Z",
        },
      ],
    },
  ],
  required_documents: [
    {
      document_code: "income_certificate",
      document_name: "Annual Family Income Certificate",
      is_mandatory: true,
      condition_note: null,
      purpose: "Verify annual family income <= INR 6,00,000.",
      official_instruction_ref: null,
      source_reference: "https://mysy.guj.nic.in",
      last_verified_at: "2026-12-01T00:00:00Z",
    },
  ],
  verification_status: "verified",
  is_stale: false,
  staleness_warning: null,
  last_verified_at: "2026-12-01T00:00:00Z",
  eligibility_evaluation_endpoint: "/api/v1/scholarships/GJ-MYSY-UG/eligibility/evaluate",
  disclaimer: "Guidance only — verify current rules on the official portal.",
};

const SAMPLE_BACKEND_DOCUMENTS = {
  scholarship_id: "GJ-MYSY-UG",
  scheme_name: "Mukhyamantri Yuva Swavalamban Yojana (MYSY)",
  official_application_url: "https://mysy.guj.nic.in",
  application_steps: [],
  documents: [
    {
      document_code: "income_certificate",
      document_name: "Annual Family Income Certificate",
      description: "Verify annual family income <= INR 6,00,000.",
      is_mandatory: true,
      condition_note: null,
      issuing_authority: null,
      accepted_formats: null,
      instructions: null,
      official_instruction_ref: null,
      source_reference: "https://mysy.guj.nic.in",
      last_verified_at: "2026-12-01T00:00:00Z",
      translation_fallback: false,
    },
    {
      document_code: "hostel_fee_receipt",
      document_name: "Hostel Admission Letter & Fee Receipt",
      description: "Verify hostel assistance eligibility.",
      is_mandatory: false,
      condition_note: "Required only if claiming hostel assistance.",
      issuing_authority: null,
      accepted_formats: null,
      instructions: null,
      official_instruction_ref: null,
      source_reference: "https://mysy.guj.nic.in",
      last_verified_at: "2026-12-01T00:00:00Z",
      translation_fallback: true,
    },
  ],
  total_documents: 2,
  mandatory_count: 1,
  optional_count: 1,
  official_sources: SAMPLE_BACKEND_MYSY_DETAIL.official_sources,
  verification_status: "verified",
  is_stale: false,
  staleness_warning: null,
  last_verified_at: "2026-12-01T00:00:00Z",
  language: "en",
  disclaimer: "Document guidance is compiled from cited official sources for preparation only.",
};

describe("Citizen Portal live Scholarship Services data integration", () => {
  beforeEach(() => {
    mockedRouteId = "GJ-MYSY-UG";
    window.history.replaceState({}, "", "/scholarships");
  });

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("maps nested financial_benefits safely and maps income bands to conservative lower bounds", () => {
    const lines = extractFinancialBenefitLines(SAMPLE_BACKEND_MYSY_SUMMARY.financial_benefits);
    expect(lines).toEqual([
      {
        label: "Tuition support",
        value:
          "Medical dental: Up to INR 2,00,000/year · Engineering tech: Up to INR 50,000/year",
      },
      { label: "Hostel assistance", value: "INR 12,000/year" },
    ]);
    expect(
      formatFinancialBenefitsSummary(SAMPLE_BACKEND_MYSY_SUMMARY.financial_benefits)
    ).toContain("Tuition support:");
    expect(incomeBandToMinCeiling("below_1_lakh")).toBeUndefined();
    expect(incomeBandToMinCeiling("2_to_3_lakh")).toBe(200_000);
    expect(incomeBandToMinCeiling("6_to_8_lakh")).toBe(600_000);
  });

  it("defensively excludes draft schemes from listScholarships and getScholarshipDetail", async () => {
    const draftSummary = {
      ...SAMPLE_BACKEND_MYSY_SUMMARY,
      scholarship_id: "GJ-PMS-SEBC",
      scheme_code: "GJ-PMS-SEBC",
      name: "Draft SEBC Scheme",
      verification_status: "draft",
    };

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: string | URL | Request) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/me")) {
          return new Response(JSON.stringify({ error: { code: "UNAUTHENTICATED", message: "No session", request_id: "1", retryable: false } }), {
            status: 401,
            headers: { "Content-Type": "application/json" },
          });
        }
        if (url === "/api/scholarships") {
          return new Response(
            JSON.stringify({
              items: [SAMPLE_BACKEND_MYSY_SUMMARY, draftSummary],
              pagination: { page: 1, page_size: 20, total_items: 1, total_pages: 1 },
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }
        if (url === "/api/scholarships/GJ-PMS-SEBC") {
          return new Response(
            JSON.stringify({ ...SAMPLE_BACKEND_MYSY_DETAIL, verification_status: "draft" }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }
        throw new Error(`Unexpected URL: ${url}`);
      })
    );

    const list = await listScholarships();
    expect(list.items.map((s) => s.scheme_code)).toEqual(["GJ-MYSY-UG"]);

    await expect(getScholarshipDetail("GJ-PMS-SEBC")).rejects.toMatchObject({
      status: 404,
      code: "SCHOLARSHIP_NOT_FOUND",
    });
  });

  it("loads /scholarships from live API, applies search/filters, and handles empty & error states", async () => {
    const requestedUrls: string[] = [];
    let shouldFail = false;
    let returnEmpty = false;

    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: string | URL | Request) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/me")) {
          return new Response(JSON.stringify({}), { status: 401 });
        }
        requestedUrls.push(url);
        if (shouldFail) {
          return new Response(
            JSON.stringify({
              error: {
                code: "UPSTREAM_UNAVAILABLE",
                message: "Backend down",
                request_id: "r1",
                retryable: true,
              },
            }),
            { status: 502, headers: { "Content-Type": "application/json" } }
          );
        }
        return new Response(
          JSON.stringify({
            items: returnEmpty ? [] : [SAMPLE_BACKEND_MYSY_SUMMARY],
            pagination: {
              page: 1,
              page_size: 10,
              total_items: returnEmpty ? 0 : 1,
              total_pages: returnEmpty ? 0 : 1,
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      })
    );

    const { unmount } = renderPage(<ScholarshipsPage />);

    await waitFor(() => {
      expect(
        screen.getByText("Mukhyamantri Yuva Swavalamban Yojana (MYSY)")
      ).toBeInTheDocument();
    });
    expect(screen.getByText(/Income cap: ₹6,00,000\/yr/i)).toBeInTheDocument();

    // Apply search + filters
    returnEmpty = true;
    fireEvent.change(screen.getByLabelText("Search scholarships"), {
      target: { value: "Saksham" },
    });
    fireEvent.change(screen.getByLabelText("Coverage"), {
      target: { value: "central" },
    });

    await waitFor(() => {
      expect(
        screen.getByText("No verified scholarships match your filters")
      ).toBeInTheDocument();
    });
    expect(
      requestedUrls.some((u) => u.includes("q=Saksham") && u.includes("coverage=central"))
    ).toBe(true);

    unmount();

    // Error state check
    shouldFail = true;
    renderPage(<ScholarshipsPage />);
    await waitFor(() => {
      expect(screen.getByText("Unable to load scholarships")).toBeInTheDocument();
      expect(screen.getByText("Backend down")).toBeInTheDocument();
    });
  });

  it("renders /scholarships/[id] detail criteria, benefits, and official sources from live API", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: string | URL | Request) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/me")) {
          return new Response(JSON.stringify({}), { status: 401 });
        }
        if (url === "/api/scholarships/GJ-MYSY-UG") {
          return new Response(JSON.stringify(SAMPLE_BACKEND_MYSY_DETAIL), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        if (url.startsWith("/api/scholarships/GJ-MYSY-UG/documents")) {
          return new Response(JSON.stringify(SAMPLE_BACKEND_DOCUMENTS), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        throw new Error(`Unexpected URL: ${url}`);
      })
    );

    renderPage(<ScholarshipDetailPage />);

    await waitFor(() => {
      expect(
        screen.getByText("Mukhyamantri Yuva Swavalamban Yojana (MYSY)")
      ).toBeInTheDocument();
    });
    expect(
      screen.getByText("Annual family income must not exceed INR 6,00,000.")
    ).toBeInTheDocument();
    expect(screen.getByText(/Renewals require 50% marks/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText("Hostel Admission Letter & Fee Receipt")).toBeInTheDocument();
    });
  });

  it("submits /eligibility/[id] to deterministic C1 endpoint and renders satisfied, unmet, and missing criteria", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/me")) {
          return new Response(JSON.stringify({}), { status: 401 });
        }
        if (url === "/api/scholarships/GJ-MYSY-UG") {
          return new Response(JSON.stringify(SAMPLE_BACKEND_MYSY_DETAIL), {
            status: 200,
            headers: { "Content-Type": "application/json" },
          });
        }
        if (
          url === "/api/scholarships/GJ-MYSY-UG/eligibility/evaluate" &&
          init?.method === "POST"
        ) {
          return new Response(
            JSON.stringify({
              scholarship_id: "GJ-MYSY-UG",
              eligibility_status: "not_eligible",
              status_label: "Not eligible based on known criteria",
              evaluated_at: "2026-12-24T06:00:00Z",
              satisfied_criteria: [
                {
                  rule_code: "mysy_study_state",
                  group_code: "core_eligibility",
                  profile_field: "study_state",
                  operator: "eq",
                  outcome: "satisfied",
                  is_mandatory: true,
                  description: "Student must be pursuing eligible studies in Gujarat.",
                  reason: "Study state matches Gujarat.",
                  source_reference: "https://mysy.guj.nic.in",
                  provided_value_present: true,
                },
              ],
              unmet_criteria: [
                {
                  rule_code: "mysy_income_cap",
                  group_code: "core_eligibility",
                  profile_field: "annual_family_income",
                  operator: "lte",
                  outcome: "unmet",
                  is_mandatory: true,
                  description: "Annual family income must not exceed INR 6,00,000.",
                  reason: "Provided income 9,00,000 exceeds cap 6,00,000.",
                  source_reference: "https://mysy.guj.nic.in",
                  provided_value_present: true,
                },
              ],
              missing_information: [
                {
                  rule_code: "mysy_percentile",
                  group_code: "core_eligibility",
                  profile_field: "extra_scheme_attributes.class12_percentile",
                  operator: "gte",
                  outcome: "missing",
                  is_mandatory: true,
                  description: "Fresh degree applicants must score at least the 80th percentile in Class 12.",
                  reason: "Class 12 percentile was not provided.",
                  source_reference: "https://mysy.guj.nic.in",
                  provided_value_present: false,
                },
              ],
              warnings: [],
              explanation: "Mandatory income cap is not met.",
              profile_fields_used: ["study_state", "annual_family_income"],
              disclaimer: "Guidance only — never official approval.",
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }
        throw new Error(`Unexpected URL: ${url}`);
      })
    );

    renderPage(<EligibilityAssessmentPage />);

    await waitFor(() => {
      expect(screen.getByText("Deterministic eligibility check")).toBeInTheDocument();
    });

    // Step 1 -> Step 2
    fireEvent.click(screen.getByRole("button", { name: /Next/i }));
    await waitFor(() => {
      expect(screen.getByLabelText(/Exact annual family income/i)).toBeInTheDocument();
    });

    // Confirm dynamic extra scheme attribute input was rendered from real scheme rules
    expect(screen.getByLabelText(/Class 12 percentile/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/Exact annual family income/i), {
      target: { value: "900000" },
    });

    // Step 2 -> Step 3
    fireEvent.click(screen.getByRole("button", { name: /Next/i }));
    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: /Evaluate deterministic eligibility/i })
      ).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Evaluate deterministic eligibility/i }));

    await waitFor(() => {
      expect(screen.getByTestId("c1-assessment-result")).toBeInTheDocument();
    });
    const card = screen.getByTestId("c1-assessment-result");
    expect(card).toHaveTextContent("Not eligible based on known criteria");
    expect(card).toHaveTextContent("Criteria satisfied (1)");
    expect(card).toHaveTextContent("Criteria not satisfied (1)");
    expect(card).toHaveTextContent("Missing information (1)");
    expect(card).toHaveTextContent("Provided income 9,00,000 exceeds cap 6,00,000.");
  });

  it("loads /documents from live API, filters mandatory items, and renders cleanly at 390x844 mobile viewport", async () => {
    Object.defineProperty(window, "innerWidth", { writable: true, configurable: true, value: 390 });
    Object.defineProperty(window, "innerHeight", { writable: true, configurable: true, value: 844 });
    window.dispatchEvent(new Event("resize"));

    const docUrls: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: string | URL | Request) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/me")) {
          return new Response(JSON.stringify({}), { status: 401 });
        }
        if (url.startsWith("/api/scholarships?")) {
          return new Response(
            JSON.stringify({
              items: [SAMPLE_BACKEND_MYSY_SUMMARY],
              pagination: { page: 1, page_size: 50, total_items: 1, total_pages: 1 },
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }
        if (url.startsWith("/api/scholarships/GJ-MYSY-UG/documents")) {
          docUrls.push(url);
          const onlyMandatory = url.includes("is_mandatory=true");
          const filtered = onlyMandatory
            ? SAMPLE_BACKEND_DOCUMENTS.documents.filter((d) => d.is_mandatory)
            : SAMPLE_BACKEND_DOCUMENTS.documents;
          return new Response(
            JSON.stringify({
              ...SAMPLE_BACKEND_DOCUMENTS,
              documents: filtered,
              total_documents: filtered.length,
            }),
            { status: 200, headers: { "Content-Type": "application/json" } }
          );
        }
        throw new Error(`Unexpected URL: ${url}`);
      })
    );

    renderPage(<DocumentsPage />);

    await waitFor(() => {
      expect(screen.getByText("Annual Family Income Certificate")).toBeInTheDocument();
    });
    expect(screen.getByText("Hostel Admission Letter & Fee Receipt")).toBeInTheDocument();

    // Toggle checklist readiness
    fireEvent.click(
      screen.getByRole("button", { name: /Mark Annual Family Income Certificate as ready/i })
    );
    expect(
      screen.getByText(/1 of 2 documents marked ready in this session/i)
    ).toBeInTheDocument();

    // Filter mandatory only
    fireEvent.change(screen.getByLabelText("Requirement type"), {
      target: { value: "mandatory" },
    });
    await waitFor(() => {
      expect(
        screen.queryByText("Hostel Admission Letter & Fee Receipt")
      ).not.toBeInTheDocument();
    });
    expect(docUrls.some((u) => u.includes("is_mandatory=true"))).toBe(true);
  });

  it("renders pagination controls when >10 schemes span multiple pages and navigates to page 2", async () => {
    const requestedPages: string[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: string | URL | Request) => {
        const url = String(input);
        if (url.includes("/api/v1/auth/me")) {
          return new Response(JSON.stringify({}), { status: 401 });
        }
        requestedPages.push(url);
        const isPage2 = url.includes("page=2");
        return new Response(
          JSON.stringify({
            items: [
              {
                ...SAMPLE_BACKEND_MYSY_SUMMARY,
                scheme_code: isPage2 ? "SCH-PAGE-2" : "GJ-MYSY-UG",
                scholarship_id: isPage2 ? "SCH-PAGE-2" : "GJ-MYSY-UG",
                name: isPage2 ? "Page Two Scholarship" : "Mukhyamantri Yuva Swavalamban Yojana (MYSY)",
              },
            ],
            pagination: {
              page: isPage2 ? 2 : 1,
              page_size: 10,
              total_items: 12,
              total_pages: 2,
            },
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        );
      })
    );

    renderPage(<ScholarshipsPage />);

    await waitFor(() => {
      expect(screen.getByText(/Page 1 of 2 \(12 total\)/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Next/i }));

    await waitFor(() => {
      expect(screen.getByText("Page Two Scholarship")).toBeInTheDocument();
      expect(screen.getByText(/Page 2 of 2 \(12 total\)/i)).toBeInTheDocument();
    });
    expect(requestedPages.some((u) => u.includes("page=2"))).toBe(true);
  });
});
