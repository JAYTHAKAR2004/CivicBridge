"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { ArrowLeft, ArrowRight, CheckCircle2 } from "lucide-react";

import { PortalShell } from "@/components/layout/portal-shell";
import { EligibilityBadge } from "@/components/shared/eligibility-badge";
import { ProgressIndicator } from "@/components/shared/progress-indicator";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import {
  DisclaimerBanner,
  ErrorState,
  ServiceNotConnectedNotice,
} from "@/components/ui/status-states";
import { PROVISIONAL_INCOME_BANDS } from "@/config/app";
import { evaluateEligibility } from "@/lib/api/eligibility";
import { SAMPLE_PREVIEW_SCHEMES } from "@/lib/demo/sample-preview";
import { useLanguage } from "@/lib/i18n/language-provider";
import {
  eligibilityAnswersSchema,
  type EligibilityAnswersInput,
} from "@/lib/validation/schemas";
import type { EligibilityResult } from "@/types";

export default function EligibilityAssessmentPage() {
  const { id } = useParams<{ id: string }>();
  const { t, locale } = useLanguage();
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [result, setResult] = useState<EligibilityResult | null>(null);

  const scheme = SAMPLE_PREVIEW_SCHEMES.find((s) => s.scheme_code === id);
  const needsIncome =
    !scheme ||
    Boolean(scheme.required_profile_fields?.includes("annual_family_income")) ||
    Boolean(scheme.required_profile_fields?.includes("income_band"));
  const needsAcademicPct =
    !scheme || Boolean(scheme.required_profile_fields?.includes("academic_percentage"));

  const {
    register,
    handleSubmit,
    getValues,
    trigger,
    formState: { errors, isSubmitting },
  } = useForm<EligibilityAnswersInput>({
    resolver: zodResolver(eligibilityAnswersSchema),
    defaultValues: {
      study_state: "Gujarat",
      education_level: "ug",
      course_name: "",
      institution_type: "",
      income_band: "",
      reservation_category: "",
      gender: "",
      has_disability: false,
    },
  });

  const handleNext = async () => {
    if (step === 1) {
      const ok = await trigger(["study_state", "education_level", "course_name"]);
      if (ok) setStep(2);
    } else if (step === 2) {
      const ok = await trigger(["academic_percentage", "annual_family_income", "income_band"]);
      if (ok) setStep(3);
    }
  };

  const onSubmit = async (values: EligibilityAnswersInput) => {
    setSubmitError(null);
    setResult(null);
    try {
      // Eligibility MUST be evaluated strictly by the backend deterministic rule engine.
      const response = await evaluateEligibility({
        scheme_codes: [id],
        student_attributes: {
          study_state: values.study_state,
          education_level: values.education_level,
          course_name: values.course_name,
          institution_type: values.institution_type || undefined,
          academic_percentage: values.academic_percentage,
          annual_family_income: values.annual_family_income,
          income_band: values.income_band || undefined,
          reservation_category: values.reservation_category || undefined,
          gender: values.gender || undefined,
          has_disability: values.has_disability,
        },
        lang: locale,
      });
      if (response.results[0]) {
        setResult(response.results[0]);
      }
    } catch (err) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : "Eligibility service is currently unavailable. No client-side guess was made."
      );
    }
  };

  const values = getValues();

  return (
    <PortalShell title="Eligibility assessment">
      <div className="mx-auto max-w-3xl space-y-6">
        <Link
          href={`/scholarships/${id}`}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-navy-900"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to scholarship details
        </Link>

        <div>
          <h2 className="text-2xl font-bold tracking-tight text-navy-950">
            Progressive eligibility check
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            {scheme ? scheme.name : `Scheme identifier: ${id}`}
          </p>
        </div>

        <ProgressIndicator
          value={step}
          max={3}
          label={`${t.eligibility.stepOf} ${step} of 3`}
        />

        <DisclaimerBanner />

        <ServiceNotConnectedNotice
          endpoint="POST /api/v1/eligibility/evaluate"
          phase="Phase E"
          detail={t.eligibility.noClientCalcNotice}
        />

        <Card>
          <CardHeader>
            <CardTitle>
              {step === 1
                ? "Step 1: Study & enrollment details"
                : step === 2
                  ? "Step 2: Scheme-relevant criteria"
                  : `Step 3: ${t.eligibility.reviewAnswers}`}
            </CardTitle>
            <CardDescription>{t.eligibility.guidanceNote}</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
              {step === 1 ? (
                <div className="space-y-4">
                  <div className="space-y-1.5">
                    <Label htmlFor="elig-state">State of study</Label>
                    <Input id="elig-state" {...register("study_state")} />
                    {errors.study_state ? (
                      <p role="alert" className="text-xs text-red-700">
                        {errors.study_state.message}
                      </p>
                    ) : null}
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="elig-level">Education level</Label>
                    <Select id="elig-level" {...register("education_level")}>
                      <option value="ug">Undergraduate (UG)</option>
                      <option value="pg">Postgraduate (PG)</option>
                    </Select>
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="elig-course">Current course (e.g., B.Tech, MBA, B.Sc.)</Label>
                    <Input id="elig-course" placeholder="B.Tech" {...register("course_name")} />
                    {errors.course_name ? (
                      <p role="alert" className="text-xs text-red-700">
                        {errors.course_name.message}
                      </p>
                    ) : null}
                  </div>
                </div>
              ) : null}

              {step === 2 ? (
                <div className="space-y-4">
                  {needsAcademicPct ? (
                    <div className="space-y-1.5">
                      <Label htmlFor="elig-pct">Latest qualifying percentage (optional)</Label>
                      <Input
                        id="elig-pct"
                        type="number"
                        step="0.01"
                        min={0}
                        max={100}
                        placeholder="e.g. 78.5"
                        {...register("academic_percentage", {
                          setValueAs: (v) => (v === "" || v === null || v === undefined ? undefined : Number(v)),
                        })}
                      />
                      {errors.academic_percentage ? (
                        <p role="alert" className="text-xs text-red-700">
                          {errors.academic_percentage.message}
                        </p>
                      ) : null}
                    </div>
                  ) : null}

                  {needsIncome ? (
                    <div className="space-y-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
                      <p className="text-xs text-slate-600">{t.eligibility.incomeBandNote}</p>
                      <div className="space-y-1.5">
                        <Label htmlFor="elig-income">{t.eligibility.exactIncomeLabel}</Label>
                        <Input
                          id="elig-income"
                          type="number"
                          min={0}
                          placeholder="e.g. 250000"
                          {...register("annual_family_income", {
                            setValueAs: (v) => (v === "" || v === null || v === undefined ? undefined : Number(v)),
                          })}
                        />
                        {errors.annual_family_income ? (
                          <p role="alert" className="text-xs text-red-700">
                            {errors.annual_family_income.message}
                          </p>
                        ) : null}
                      </div>
                      <div className="space-y-1.5">
                        <Label htmlFor="elig-band">{t.eligibility.incomeBandLabel}</Label>
                        <Select id="elig-band" {...register("income_band")}>
                          <option value="">Prefer not to specify / skip</option>
                          {PROVISIONAL_INCOME_BANDS.map((band) => (
                            <option key={band.value} value={band.value}>
                              {band.label}
                            </option>
                          ))}
                        </Select>
                        {errors.income_band ? (
                          <p role="alert" className="text-xs text-red-700">
                            {errors.income_band.message}
                          </p>
                        ) : null}
                      </div>
                    </div>
                  ) : null}
                </div>
              ) : null}

              {step === 3 ? (
                <div className="space-y-4">
                  <dl className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-slate-50 text-sm">
                    <div className="flex justify-between px-4 py-2.5">
                      <dt className="text-slate-600">State of study</dt>
                      <dd className="font-medium text-slate-900">{values.study_state || "—"}</dd>
                    </div>
                    <div className="flex justify-between px-4 py-2.5">
                      <dt className="text-slate-600">Education level</dt>
                      <dd className="font-medium uppercase text-slate-900">
                        {values.education_level || "—"}
                      </dd>
                    </div>
                    <div className="flex justify-between px-4 py-2.5">
                      <dt className="text-slate-600">Course</dt>
                      <dd className="font-medium text-slate-900">{values.course_name || "—"}</dd>
                    </div>
                    {values.academic_percentage !== undefined ? (
                      <div className="flex justify-between px-4 py-2.5">
                        <dt className="text-slate-600">Qualifying percentage</dt>
                        <dd className="font-medium text-slate-900">{values.academic_percentage}%</dd>
                      </div>
                    ) : null}
                    <div className="flex justify-between px-4 py-2.5">
                      <dt className="text-slate-600">Annual family income</dt>
                      <dd className="font-medium text-slate-900">
                        {values.annual_family_income !== undefined
                          ? `₹${values.annual_family_income.toLocaleString("en-IN")}`
                          : values.income_band || "Not provided (may return Insufficient information)"}
                      </dd>
                    </div>
                  </dl>
                  <p className="text-xs text-slate-600">
                    Submitting sends only these sanitized fields to the Scholarship Services deterministic rule engine. Allowed outcomes are: Potentially eligible, Not eligible based on known criteria, or Insufficient information.
                  </p>
                </div>
              ) : null}

              {submitError ? (
                <ErrorState title="Backend evaluation unavailable" message={submitError} />
              ) : null}

              <div className="flex items-center justify-between border-t border-slate-100 pt-4">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setStep((prev) => (prev > 1 ? ((prev - 1) as 1 | 2 | 3) : 1))}
                  disabled={step === 1}
                >
                  <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                  {t.common.back}
                </Button>
                {step < 3 ? (
                  <Button type="button" onClick={handleNext}>
                    {t.common.next}
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Button>
                ) : (
                  <Button type="submit" variant="accent" disabled={isSubmitting}>
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                    {isSubmitting ? t.common.loading : "Request backend assessment"}
                  </Button>
                )}
              </div>
            </form>
          </CardContent>
        </Card>

        {result ? (
          <Card>
            <CardHeader>
              <CardTitle>Assessment result</CardTitle>
              <div className="pt-1">
                <EligibilityBadge status={result.eligibility_status} />
              </div>
            </CardHeader>
            <CardContent className="space-y-3 text-sm text-slate-700">
              {result.income_evaluation_note ? <p>{result.income_evaluation_note}</p> : null}
              <p className="text-xs text-slate-500">{result.disclaimer}</p>
            </CardContent>
          </Card>
        ) : null}
      </div>
    </PortalShell>
  );
}
