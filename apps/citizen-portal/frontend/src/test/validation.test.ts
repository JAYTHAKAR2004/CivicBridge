import { describe, expect, it } from "vitest";

import {
  eligibilityAnswersSchema,
  loginSchema,
  registerSchema,
  scholarshipSearchSchema,
  studentProfileSchema,
} from "@/lib/validation/schemas";

describe("frontend validation schemas", () => {
  it("validates login credentials", () => {
    expect(loginSchema.safeParse({ email: "student@example.edu", password: "secret" }).success).toBe(true);
    expect(loginSchema.safeParse({ email: "not-an-email", password: "" }).success).toBe(false);
  });

  it("enforces password length and confirmation match on register", () => {
    expect(
      registerSchema.safeParse({
        email: "student@example.edu",
        password: "strong-password-123",
        confirmPassword: "strong-password-123",
        preferred_language: "gu",
      }).success
    ).toBe(true);

    expect(
      registerSchema.safeParse({
        email: "student@example.edu",
        password: "strong-password-123",
        confirmPassword: "different-password",
      }).success
    ).toBe(false);
  });

  it("rejects contradictory exact income and canonical income_band", () => {
    const contradictory = studentProfileSchema.safeParse({
      annual_family_income: 500_000,
      income_band: "below_1_lakh",
    });
    expect(contradictory.success).toBe(false);

    const consistent = studentProfileSchema.safeParse({
      annual_family_income: 200_000,
      income_band: "2_to_3_lakh",
    });
    expect(consistent.success).toBe(true);
  });

  it("validates half-open income boundary rules in eligibility schema", () => {
    // Upper bound 200000 is excluded from [100000, 200000).
    const boundaryFail = eligibilityAnswersSchema.safeParse({
      study_state: "Gujarat",
      education_level: "ug",
      course_name: "B.Tech",
      annual_family_income: 200_000,
      income_band: "1_to_2_lakh",
    });
    expect(boundaryFail.success).toBe(false);
  });

  it("bounds search top_k between 1 and 20", () => {
    expect(scholarshipSearchSchema.safeParse({ query: "merit", top_k: 10 }).success).toBe(true);
    expect(scholarshipSearchSchema.safeParse({ query: "merit", top_k: 21 }).success).toBe(false);
    expect(scholarshipSearchSchema.safeParse({ query: "merit", top_k: 0 }).success).toBe(false);
  });
});
