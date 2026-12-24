import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ChatMessage } from "@/components/shared/chat-components";
import { LanguageProvider } from "@/lib/i18n/language-provider";
import type { ChatMessageItem } from "@/types";

describe("structured deterministic C1 eligibility rendering in assistant UI", () => {
  it("renders authoritative C1 status independently from contradictory prose", () => {
    const message: ChatMessageItem = {
      id: "asst_1",
      role: "assistant",
      // Deliberately contradictory prose to prove UI never infers eligibility from text.
      content: "Congratulations, you are eligible and guaranteed funding!",
      timestamp: "2026-12-24T06:00:00Z",
      status: "sent",
      llmUsed: true,
      llmStatus: "ok",
      detectedIntent: "eligibility_assessment",
      translationFallback: true,
      eligibilityResults: [
        {
          scholarship_id: "GJ-MYSY-UG",
          eligibility_status: "not_eligible",
          status_label: "Not eligible based on known criteria",
          evaluated_at: "2026-12-24T06:00:00Z",
          satisfied_criteria: [],
          unmet_criteria: [
            {
              rule_code: "MYSY_INCOME",
              group_code: "MAIN",
              profile_field: "annual_family_income",
              operator: "lte",
              outcome: "unmet",
              is_mandatory: true,
              description: "Annual family income must not exceed INR 6,00,000.",
              reason: "Reported income exceeds limit.",
              source_reference: "https://mysy.gujarat.gov.in/",
              provided_value_present: true,
            },
          ],
          missing_information: [],
          warnings: [],
          explanation: "Income exceeds cap.",
          profile_fields_used: ["annual_family_income"],
          disclaimer: "Guidance only.",
        },
      ],
    };

    render(
      <LanguageProvider>
        <ChatMessage message={message} />
      </LanguageProvider>
    );

    const card = screen.getByTestId("c1-eligibility-GJ-MYSY-UG");
    expect(card).toHaveTextContent("Not eligible based on known criteria");
    expect(card).toHaveTextContent("Unmet: 1");
    expect(card).toHaveTextContent("Annual family income must not exceed INR 6,00,000.");
    expect(screen.getByText("Verified C1 Status")).toBeInTheDocument();
    expect(screen.getByText("Generated explanation")).toBeInTheDocument();
    expect(
      screen.getByText(/Showing verified English guidance fallback/i)
    ).toBeInTheDocument();
  });
});
