import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { LanguageSwitcher } from "@/components/layout/language-switcher";
import { EligibilityBadge } from "@/components/shared/eligibility-badge";
import { ProgressIndicator } from "@/components/shared/progress-indicator";
import { DisclaimerBanner } from "@/components/ui/status-states";
import { EndpointUnavailableError } from "@/lib/api/client";
import { evaluateEligibility } from "@/lib/api/eligibility";
import { LanguageProvider } from "@/lib/i18n/language-provider";

function renderWithLanguage(ui: React.ReactElement) {
  return render(<LanguageProvider>{ui}</LanguageProvider>);
}

describe("core UI components and API boundaries", () => {
  it("renders all three approved eligibility badges", () => {
    const { rerender } = renderWithLanguage(<EligibilityBadge status="potentially_eligible" />);
    expect(screen.getByText("Potentially eligible")).toBeInTheDocument();

    rerender(
      <LanguageProvider>
        <EligibilityBadge status="not_eligible" />
      </LanguageProvider>
    );
    expect(screen.getByText("Not eligible based on known criteria")).toBeInTheDocument();

    rerender(
      <LanguageProvider>
        <EligibilityBadge status="insufficient_information" />
      </LanguageProvider>
    );
    expect(screen.getByText("Insufficient information")).toBeInTheDocument();
  });

  it("switches UI copy across English, Gujarati, and Hindi", () => {
    renderWithLanguage(
      <div>
        <LanguageSwitcher />
        <DisclaimerBanner />
      </div>
    );

    const select = screen.getByLabelText("Language");
    expect(screen.getByText(/Guidance only/i)).toBeInTheDocument();

    fireEvent.change(select, { target: { value: "gu" } });
    expect(screen.getByRole("note")).toHaveTextContent("માત્ર માર્ગદર્શન — સત્તાવાર મંજૂરી નથી");

    fireEvent.change(select, { target: { value: "hi" } });
    expect(screen.getByRole("note")).toHaveTextContent("केवल मार्गदर्शन — आधिकारिक स्वीकृति नहीं");
  });

  it("renders accessible progress indicator percentages", () => {
    render(<ProgressIndicator value={2} max={4} label="Checklist progress" />);
    const bar = screen.getByRole("progressbar");
    expect(bar).toHaveAttribute("aria-valuenow", "50");
    expect(screen.getByText("50%")).toBeInTheDocument();
  });

  it("never calculates eligibility in the browser when backend endpoint is unavailable", async () => {
    await expect(
      evaluateEligibility({
        scheme_codes: ["sample_scheme"],
        student_attributes: { study_state: "Gujarat", education_level: "ug" },
        lang: "en",
      })
    ).rejects.toBeInstanceOf(EndpointUnavailableError);
  });
});
