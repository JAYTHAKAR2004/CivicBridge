import { z } from "zod";

import { appConfig } from "@/config/app";

const incomeBandEnum = z.enum([
  "below_1_lakh",
  "1_to_2_lakh",
  "2_to_3_lakh",
  "3_to_6_lakh",
  "6_to_8_lakh",
  "8_to_10_lakh",
  "above_10_lakh",
]);

export const loginSchema = z.object({
  email: z.string().trim().email("Enter a valid email address."),
  password: z.string().min(1, "Password is required."),
});

export const registerSchema = z
  .object({
    email: z.string().trim().email("Enter a valid email address."),
    password: z
      .string()
      .min(10, "Password must be at least 10 characters long.")
      .max(128, "Password must not exceed 128 characters.")
      .refine((v) => v.trim().length > 0, "Password cannot be whitespace only.")
      .refine(
        (v) =>
          Array.from(v).some((ch) => /[A-Za-z]/.test(ch)) &&
          Array.from(v).some((ch) => !/[A-Za-z\s]/.test(ch)),
        "Password must include letters and at least one number or symbol."
      ),
    confirmPassword: z.string().min(1, "Please confirm your password."),
    preferred_language: z.enum(["en", "gu", "hi"]),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Passwords do not match.",
    path: ["confirmPassword"],
  });

const INCOME_INTERVALS: Record<z.infer<typeof incomeBandEnum>, [number, number | null]> = {
  below_1_lakh: [0, 100_000],
  "1_to_2_lakh": [100_000, 200_000],
  "2_to_3_lakh": [200_000, 300_000],
  "3_to_6_lakh": [300_000, 600_000],
  "6_to_8_lakh": [600_000, 800_000],
  "8_to_10_lakh": [800_000, 1_000_000],
  above_10_lakh: [1_000_000, null],
};

function isIncomeContradictory(exact: number, band: z.infer<typeof incomeBandEnum>): boolean {
  const [low, high] = INCOME_INTERVALS[band];
  if (exact < low) return true;
  if (high !== null && exact >= high) return true;
  return false;
}

export const studentProfileSchema = z
  .object({
    study_state: z.string().trim().max(80).optional().or(z.literal("")),
    study_district: z.string().trim().max(80).optional().or(z.literal("")),
    education_level: z.enum(["ug", "pg"]).optional().or(z.literal("")),
    course_name: z.string().trim().max(120).optional().or(z.literal("")),
    institution_type: z
      .enum(["government", "grant_in_aid", "self_financed", "private", "central", "unknown"])
      .optional()
      .or(z.literal("")),
    academic_percentage: z
      .number()
      .min(0, "Percentage must be between 0 and 100.")
      .max(100, "Percentage must be between 0 and 100.")
      .optional(),
    current_year_of_study: z
      .number()
      .int()
      .min(1, "Year must be between 1 and 6.")
      .max(6, "Year must be between 1 and 6.")
      .optional(),
    domicile_state: z.string().trim().max(80).optional().or(z.literal("")),
    annual_family_income: z
      .number()
      .min(0, "Income cannot be negative.")
      .max(100_000_000, "Enter a realistic annual income.")
      .optional(),
    income_band: incomeBandEnum.optional().or(z.literal("")),
    reservation_category: z.string().trim().max(60).optional().or(z.literal("")),
    gender: z.string().trim().max(40).optional().or(z.literal("")),
    has_disability: z.boolean().optional(),
    is_minority: z.boolean().optional(),
    preferred_language: z.enum(["en", "gu", "hi"]).optional(),
  })
  .superRefine((data, ctx) => {
    if (
      typeof data.annual_family_income === "number" &&
      data.income_band &&
      isIncomeContradictory(data.annual_family_income, data.income_band)
    ) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ["income_band"],
        message: "Exact annual income falls outside the selected income band.",
      });
    }
  });

export const eligibilityAnswersSchema = z
  .object({
    study_state: z.string().trim().min(1, "Please specify the state where you study."),
    domicile_state: z.string().trim().max(80).optional().or(z.literal("")),
    education_level: z.enum(["ug", "pg"], {
      errorMap: () => ({ message: "Select UG or PG." }),
    }),
    course_name: z.string().trim().max(120).optional().or(z.literal("")),
    current_year_of_study: z
      .number()
      .int("Year must be a whole number between 1 and 6.")
      .min(1, "Year must be between 1 and 6.")
      .max(6, "Year must be between 1 and 6.")
      .optional(),
    institution_type: z
      .enum(["government", "grant_in_aid", "self_financed", "private", "central", "unknown"])
      .optional()
      .or(z.literal("")),
    academic_percentage: z.number().min(0).max(100).optional(),
    annual_family_income: z.number().min(0).optional(),
    income_band: incomeBandEnum.optional().or(z.literal("")),
    reservation_category: z.string().trim().max(60).optional().or(z.literal("")),
    gender: z.string().trim().max(40).optional().or(z.literal("")),
    has_disability: z.boolean().optional(),
    is_minority: z.boolean().optional(),
  })
  .superRefine((data, ctx) => {
    if (
      typeof data.annual_family_income === "number" &&
      data.income_band &&
      isIncomeContradictory(data.annual_family_income, data.income_band)
    ) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ["income_band"],
        message: "Exact annual income does not match the selected income band.",
      });
    }
  });

export const scholarshipSearchSchema = z.object({
  query: z.string().trim().max(appConfig.maxQueryChars),
  top_k: z.number().int().min(1).max(appConfig.maxSearchTopK).default(appConfig.defaultSearchTopK),
});

export type LoginInput = z.infer<typeof loginSchema>;
export type RegisterInput = z.infer<typeof registerSchema>;
export type StudentProfileInput = z.infer<typeof studentProfileSchema>;
export type EligibilityAnswersInput = z.infer<typeof eligibilityAnswersSchema>;
