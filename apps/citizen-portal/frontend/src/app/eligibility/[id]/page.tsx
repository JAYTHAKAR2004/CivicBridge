"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, ArrowLeft, ArrowRight, CheckCircle2, FileText, HelpCircle } from "lucide-react";

import { PortalShell } from "@/components/layout/portal-shell";
import { EligibilityBadge } from "@/components/shared/eligibility-badge";
import { ProgressIndicator } from "@/components/shared/progress-indicator";
import { SourceReference } from "@/components/shared/source-reference";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label, Select } from "@/components/ui/input";
import {
  DisclaimerBanner,
  EmptyState,
  ErrorState,
  LoadingSkeleton,
} from "@/components/ui/status-states";
import { PROVISIONAL_INCOME_BANDS } from "@/config/app";
import { ApiClientError } from "@/lib/api/client";
import {
  evaluateScholarshipEligibility,
  type ExtraSchemeAttributeValue,
} from "@/lib/api/eligibility";
import { getScholarshipDetail } from "@/lib/api/scholarships";
import { useLanguage } from "@/lib/i18n/language-provider";
import {
  eligibilityAnswersSchema,
  type EligibilityAnswersInput,
} from "@/lib/validation/schemas";
import type { DeterministicEligibilityResponse, DiscoveryRuleItem } from "@/types";

interface ExtraAttributeDescriptor {
  key: string;
  label: string;
  description: string;
  isNumeric: boolean;
  isBoolean: boolean;
  options: string[] | null;
}

function extractExtraAttributeDescriptors(rules: DiscoveryRuleItem[]): ExtraAttributeDescriptor[] {
  const map = new Map<string, ExtraAttributeDescriptor>();
  for (const rule of rules) {
    if (!rule.profile_field.startsWith("extra_scheme_attributes.")) continue;
    const key = rule.profile_field.slice("extra_scheme_attributes.".length).trim();
    if (!key || map.has(key)) continue;

    const expected = rule.expected_value;
    const isBoolean = typeof expected === "boolean";
    const isNumeric =
      typeof expected === "number" ||
      (Array.isArray(expected) && expected.length > 0 && typeof expected[0] === "number");
    const options =
      Array.isArray(expected) && expected.every((v) => typeof v === "string")
        ? (expected as string[])
        : typeof expected === "string" && rule.operator === "eq"
          ? [expected]
          : null;

    const readable = key
      .replace(/_/g, " ")
      .replace(/\bclass12\b/i, "Class 12")
      .replace(/^\w/, (c) => c.toUpperCase());

    map.set(key, {
      key,
      label: readable,
      description: rule.description,
      isNumeric,
      isBoolean,
      options,
    });
  }
  return Array.from(map.values());
}

export default function EligibilityAssessmentPage() {
  const params = useParams<{ id: string }>();
  const id = typeof params?.id === "string" ? decodeURIComponent(params.id) : "";
  const { t } = useLanguage();
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [result, setResult] = useState<DeterministicEligibilityResponse | null>(null);
  const [extraValues, setExtraValues] = useState<Record<string, string>>({});

  const schemeQuery = useQuery({
    queryKey: ["scholarships", "detail", id],
    queryFn: () => getScholarshipDetail(id),
    enabled: Boolean(id),
    retry: (failureCount, error) => {
      if (error instanceof ApiClientError && error.status === 404) return false;
      return failureCount < 1;
    },
  });

  const scheme = schemeQuery.data;

  const allRules = useMemo(() => {
    const list: DiscoveryRuleItem[] = [];
    for (const group of scheme?.eligibility_criteria ?? []) {
      for (const rule of group.rules ?? []) {
        list.push(rule);
      }
    }
    return list;
  }, [scheme]);

  const extraDescriptors = useMemo(() => extractExtraAttributeDescriptors(allRules), [allRules]);

  const {
    register,
    handleSubmit,
    watch,
    trigger,
    formState: { errors, isSubmitting },
  } = useForm<EligibilityAnswersInput>({
    resolver: zodResolver(eligibilityAnswersSchema),
    defaultValues: {
      study_state: "Gujarat",
      domicile_state: "Gujarat",
      education_level: "ug",
      course_name: "",
      institution_type: "",
      income_band: "",
      reservation_category: "",
      gender: "",
      has_disability: false,
      is_minority: false,
    },
  });

  const values = watch();

  const handleNext = async () => {
    if (step === 1) {
      const ok = await trigger([
        "study_state",
        "domicile_state",
        "education_level",
        "course_name",
        "current_year_of_study",
      ]);
      if (ok) setStep(2);
    } else if (step === 2) {
      const ok = await trigger(["academic_percentage", "annual_family_income", "income_band"]);
      if (ok) setStep(3);
    }
  };

  const buildExtraAttributesPayload = ():
    | Record<string, ExtraSchemeAttributeValue>
    | undefined => {
    const built: Record<string, ExtraSchemeAttributeValue> = {};
    for (const desc of extraDescriptors) {
      const raw = (extraValues[desc.key] ?? "").trim();
      if (!raw) continue;
      if (desc.isBoolean) {
        if (raw === "true") built[desc.key] = true;
        else if (raw === "false") built[desc.key] = false;
      } else if (desc.isNumeric) {
        const num = Number(raw);
        if (Number.isFinite(num)) built[desc.key] = num;
      } else {
        built[desc.key] = raw;
      }
    }
    return Object.keys(built).length > 0 ? built : undefined;
  };

  const onSubmit = async (formValues: EligibilityAnswersInput) => {
    setSubmitError(null);
    setResult(null);
    try {
      const response = await evaluateScholarshipEligibility(id, {
        study_state: formValues.study_state,
        domicile_state: formValues.domicile_state || undefined,
        education_level: formValues.education_level,
        course_name: formValues.course_name || undefined,
        current_year_of_study: formValues.current_year_of_study,
        institution_type: formValues.institution_type || undefined,
        academic_percentage: formValues.academic_percentage,
        annual_family_income: formValues.annual_family_income,
        income_band: formValues.income_band || undefined,
        reservation_category: formValues.reservation_category || undefined,
        gender: formValues.gender || undefined,
        has_disability: formValues.has_disability,
        is_minority: formValues.is_minority,
        extra_scheme_attributes: buildExtraAttributesPayload(),
      });
      setResult(response);
    } catch (err) {
      setSubmitError(
        err instanceof Error
          ? err.message
          : "Eligibility service is currently unavailable. No client-side guess was made."
      );
    }
  };

  const isNotFound =
    schemeQuery.error instanceof ApiClientError && schemeQuery.error.status === 404;

  if (schemeQuery.isPending) {
    return (
      <PortalShell title="Eligibility assessment">
        <div className="mx-auto max-w-3xl space-y-5">
          <LoadingSkeleton rows={3} />
        </div>
      </PortalShell>
    );
  }

  if (schemeQuery.isError || !scheme) {
    return (
      <PortalShell title="Eligibility assessment">
        <div className="mx-auto max-w-3xl space-y-5">
          <Link
            href="/scholarships"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-navy-900"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to scholarships
          </Link>
          {isNotFound ? (
            <EmptyState
              title="Scholarship not available for assessment"
              description="Only verified scholarships in Scholarship Services can be evaluated."
              action={
                <Link
                  href="/scholarships"
                  className="rounded-lg bg-navy-900 px-4 py-2 text-sm font-medium text-white hover:bg-navy-800"
                >
                  Browse verified scholarships
                </Link>
              }
            />
          ) : (
            <ErrorState
              title="Unable to load scholarship criteria"
              message={
                schemeQuery.error instanceof Error
                  ? schemeQuery.error.message
                  : "Scholarship Services could not be reached."
              }
              onRetry={() => {
                void schemeQuery.refetch();
              }}
            />
          )}
        </div>
      </PortalShell>
    );
  }

  return (
    <PortalShell title="Eligibility assessment">
      <div className="mx-auto max-w-3xl space-y-6">
        <Link
          href={`/scholarships/${encodeURIComponent(scheme.scheme_code)}`}
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-navy-900"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to scholarship details
        </Link>

        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="text-2xl font-bold tracking-tight text-navy-950">
              Deterministic eligibility check
            </h2>
            <Badge variant="teal">Phase C1 rule engine</Badge>
          </div>
          <p className="text-sm font-medium text-slate-800">{scheme.name}</p>
          <p className="text-xs text-slate-600">
            {scheme.provider} · <span className="font-mono">{scheme.scheme_code}</span>
          </p>
        </div>

        <ProgressIndicator
          value={step}
          max={3}
          label={`${t.eligibility.stepOf} ${step} of 3`}
        />

        <DisclaimerBanner />

        <Card>
          <CardHeader>
            <CardTitle>
              {step === 1
                ? "Step 1: Study, domicile & enrollment details"
                : step === 2
                  ? "Step 2: Financial & scheme-specific criteria"
                  : `Step 3: ${t.eligibility.reviewAnswers}`}
            </CardTitle>
            <CardDescription>{t.eligibility.guidanceNote}</CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-5" noValidate>
              {step === 1 ? (
                <div className="grid gap-4 sm:grid-cols-2">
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
                    <Label htmlFor="elig-domicile">Domicile state (optional)</Label>
                    <Input id="elig-domicile" placeholder="Gujarat" {...register("domicile_state")} />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="elig-level">Education level</Label>
                    <Select id="elig-level" {...register("education_level")}>
                      <option value="ug">Undergraduate (UG)</option>
                      <option value="pg">Postgraduate (PG)</option>
                    </Select>
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="elig-year">Current year of study (1–6, optional)</Label>
                    <Input
                      id="elig-year"
                      type="number"
                      min={1}
                      max={6}
                      placeholder="e.g. 1"
                      {...register("current_year_of_study", {
                        setValueAs: (v) =>
                          v === "" || v === null || v === undefined ? undefined : Number(v),
                      })}
                    />
                    {errors.current_year_of_study ? (
                      <p role="alert" className="text-xs text-red-700">
                        {errors.current_year_of_study.message}
                      </p>
                    ) : null}
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="elig-course">Current course (optional, e.g. B.Tech)</Label>
                    <Input id="elig-course" placeholder="B.Tech" {...register("course_name")} />
                  </div>
                  <div className="space-y-1.5">
                    <Label htmlFor="elig-inst">Institution type (optional)</Label>
                    <Select id="elig-inst" {...register("institution_type")}>
                      <option value="">Not specified</option>
                      <option value="government">Government</option>
                      <option value="grant_in_aid">Grant-in-aid</option>
                      <option value="self_financed">Self-financed</option>
                      <option value="private">Private</option>
                      <option value="central">Central</option>
                    </Select>
                  </div>
                </div>
              ) : null}

              {step === 2 ? (
                <div className="space-y-4">
                  <div className="space-y-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
                    <p className="text-xs text-slate-600">{t.eligibility.incomeBandNote}</p>
                    <div className="grid gap-4 sm:grid-cols-2">
                      <div className="space-y-1.5">
                        <Label htmlFor="elig-income">{t.eligibility.exactIncomeLabel}</Label>
                        <Input
                          id="elig-income"
                          type="number"
                          min={0}
                          placeholder="e.g. 250000"
                          {...register("annual_family_income", {
                            setValueAs: (v) =>
                              v === "" || v === null || v === undefined ? undefined : Number(v),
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
                  </div>

                  <div className="grid gap-4 sm:grid-cols-3">
                    <div className="space-y-1.5">
                      <Label htmlFor="elig-pct">Qualifying percentage (optional)</Label>
                      <Input
                        id="elig-pct"
                        type="number"
                        step="0.01"
                        min={0}
                        max={100}
                        placeholder="e.g. 78.5"
                        {...register("academic_percentage", {
                          setValueAs: (v) =>
                            v === "" || v === null || v === undefined ? undefined : Number(v),
                        })}
                      />
                      {errors.academic_percentage ? (
                        <p role="alert" className="text-xs text-red-700">
                          {errors.academic_percentage.message}
                        </p>
                      ) : null}
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="elig-category">Reservation category (optional)</Label>
                      <Select id="elig-category" {...register("reservation_category")}>
                        <option value="">Not specified</option>
                        <option value="GENERAL">General</option>
                        <option value="SC">SC</option>
                        <option value="ST">ST</option>
                        <option value="OBC">OBC / SEBC</option>
                        <option value="EWS">EWS</option>
                      </Select>
                    </div>
                    <div className="space-y-1.5">
                      <Label htmlFor="elig-gender">Gender (optional)</Label>
                      <Select id="elig-gender" {...register("gender")}>
                        <option value="">Not specified</option>
                        <option value="female">Female</option>
                        <option value="male">Male</option>
                        <option value="other">Other</option>
                      </Select>
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-6 text-sm text-slate-700">
                    <label className="inline-flex items-center gap-2">
                      <input
                        type="checkbox"
                        className="h-4 w-4 rounded border-slate-300"
                        {...register("has_disability")}
                      />
                      Person with disability (PwD)
                    </label>
                    <label className="inline-flex items-center gap-2">
                      <input
                        type="checkbox"
                        className="h-4 w-4 rounded border-slate-300"
                        {...register("is_minority")}
                      />
                      Notified minority community
                    </label>
                  </div>

                  {extraDescriptors.length > 0 ? (
                    <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
                      <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                        Additional scheme-specific rules ({scheme.scheme_code})
                      </p>
                      <div className="grid gap-4 sm:grid-cols-2">
                        {extraDescriptors.map((desc) => (
                          <div key={desc.key} className="space-y-1.5">
                            <Label htmlFor={`extra-${desc.key}`}>{desc.label} (optional)</Label>
                            {desc.isBoolean ? (
                              <Select
                                id={`extra-${desc.key}`}
                                value={extraValues[desc.key] ?? ""}
                                onChange={(e) =>
                                  setExtraValues((prev) => ({
                                    ...prev,
                                    [desc.key]: e.target.value,
                                  }))
                                }
                              >
                                <option value="">Not specified</option>
                                <option value="true">Yes</option>
                                <option value="false">No</option>
                              </Select>
                            ) : desc.options ? (
                              <Select
                                id={`extra-${desc.key}`}
                                value={extraValues[desc.key] ?? ""}
                                onChange={(e) =>
                                  setExtraValues((prev) => ({
                                    ...prev,
                                    [desc.key]: e.target.value,
                                  }))
                                }
                              >
                                <option value="">Not specified</option>
                                {desc.options.map((opt) => (
                                  <option key={opt} value={opt}>
                                    {opt}
                                  </option>
                                ))}
                              </Select>
                            ) : (
                              <Input
                                id={`extra-${desc.key}`}
                                type={desc.isNumeric ? "number" : "text"}
                                step={desc.isNumeric ? "0.01" : undefined}
                                value={extraValues[desc.key] ?? ""}
                                onChange={(e) =>
                                  setExtraValues((prev) => ({
                                    ...prev,
                                    [desc.key]: e.target.value,
                                  }))
                                }
                              />
                            )}
                            <p className="text-[11px] text-slate-500">{desc.description}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : null}
                </div>
              ) : null}

              {step === 3 ? (
                <div className="space-y-4">
                  <dl className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-slate-50 text-sm">
                    <div className="flex justify-between px-4 py-2.5">
                      <dt className="text-slate-600">State of study / domicile</dt>
                      <dd className="font-medium text-slate-900">
                        {values.study_state || "—"} / {values.domicile_state || "Not specified"}
                      </dd>
                    </div>
                    <div className="flex justify-between px-4 py-2.5">
                      <dt className="text-slate-600">Education level</dt>
                      <dd className="font-medium uppercase text-slate-900">
                        {values.education_level || "—"}
                        {values.current_year_of_study
                          ? ` (Year ${values.current_year_of_study})`
                          : ""}
                      </dd>
                    </div>
                    <div className="flex justify-between px-4 py-2.5">
                      <dt className="text-slate-600">Annual family income</dt>
                      <dd className="font-medium text-slate-900">
                        {values.annual_family_income !== undefined
                          ? `₹${values.annual_family_income.toLocaleString("en-IN")}`
                          : values.income_band || "Not provided (may return Insufficient information)"}
                      </dd>
                    </div>
                    {values.reservation_category ? (
                      <div className="flex justify-between px-4 py-2.5">
                        <dt className="text-slate-600">Reservation category</dt>
                        <dd className="font-medium text-slate-900">
                          {values.reservation_category}
                        </dd>
                      </div>
                    ) : null}
                  </dl>
                  <p className="text-xs text-slate-600">
                    Submitting sends only these non-PII attributes to the Scholarship Services deterministic Python rule engine. No AI/LLM prose is used to decide eligibility.
                  </p>
                </div>
              ) : null}

              {submitError ? (
                <ErrorState title="Eligibility evaluation error" message={submitError} />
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
                    {isSubmitting ? t.common.loading : "Evaluate deterministic eligibility"}
                  </Button>
                )}
              </div>
            </form>
          </CardContent>
        </Card>

        {result ? (
          <Card data-testid="c1-assessment-result">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle>Deterministic C1 assessment result</CardTitle>
                <EligibilityBadge status={result.eligibility_status} />
              </div>
              <CardDescription>{result.explanation}</CardDescription>
            </CardHeader>
            <CardContent className="space-y-4 text-sm text-slate-700">
              {result.warnings.length > 0 ? (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
                  {result.warnings.map((w) => (
                    <p key={w}>{w}</p>
                  ))}
                </div>
              ) : null}

              {result.satisfied_criteria.length > 0 ? (
                <section className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-emerald-800">
                    Criteria satisfied ({result.satisfied_criteria.length})
                  </h3>
                  <ul className="space-y-2">
                    {result.satisfied_criteria.map((crit) => (
                      <li
                        key={crit.rule_code}
                        className="rounded-lg border border-emerald-200 bg-emerald-50/60 p-3 text-xs"
                      >
                        <div className="flex items-start gap-2 font-medium text-emerald-950">
                          <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-700" />
                          <span>{crit.description}</span>
                        </div>
                        <p className="mt-1 pl-5 text-emerald-900">{crit.reason}</p>
                        <div className="mt-1.5 pl-5">
                          <SourceReference
                            label="Rule source"
                            url={crit.source_reference}
                            lastVerifiedAt={crit.last_verified_at}
                          />
                        </div>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}

              {result.unmet_criteria.length > 0 ? (
                <section className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-red-800">
                    Criteria not satisfied ({result.unmet_criteria.length})
                  </h3>
                  <ul className="space-y-2">
                    {result.unmet_criteria.map((crit) => (
                      <li
                        key={crit.rule_code}
                        className="rounded-lg border border-red-200 bg-red-50/60 p-3 text-xs"
                      >
                        <div className="flex items-start gap-2 font-medium text-red-950">
                          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-700" />
                          <span>{crit.description}</span>
                        </div>
                        <p className="mt-1 pl-5 text-red-900">{crit.reason}</p>
                        {crit.exception_notes ? (
                          <p className="mt-1 pl-5 text-slate-700">
                            Exception note: {crit.exception_notes}
                          </p>
                        ) : null}
                        <div className="mt-1.5 pl-5">
                          <SourceReference
                            label="Rule source"
                            url={crit.source_reference}
                            lastVerifiedAt={crit.last_verified_at}
                          />
                        </div>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}

              {result.missing_information.length > 0 ? (
                <section className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-amber-800">
                    Missing information ({result.missing_information.length})
                  </h3>
                  <ul className="space-y-2">
                    {result.missing_information.map((crit) => (
                      <li
                        key={crit.rule_code}
                        className="rounded-lg border border-amber-200 bg-amber-50/60 p-3 text-xs"
                      >
                        <div className="flex items-start gap-2 font-medium text-amber-950">
                          <HelpCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-700" />
                          <span>{crit.description}</span>
                        </div>
                        <p className="mt-1 pl-5 text-amber-900">{crit.reason}</p>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
                <Link
                  href={`/documents?scheme=${encodeURIComponent(scheme.scheme_code)}`}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-teal-700 hover:text-teal-800"
                >
                  <FileText className="h-3.5 w-3.5" aria-hidden="true" />
                  View required documents for {scheme.scheme_code}
                </Link>
                <p className="text-xs text-slate-500">{result.disclaimer}</p>
              </div>
            </CardContent>
          </Card>
        ) : null}
      </div>
    </PortalShell>
  );
}
