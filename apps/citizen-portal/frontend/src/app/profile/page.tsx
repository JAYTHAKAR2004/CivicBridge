"use client";

import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Trash2 } from "lucide-react";

import { PortalShell } from "@/components/layout/portal-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmationDialog } from "@/components/ui/confirmation-dialog";
import { Input, Label, Select } from "@/components/ui/input";
import { ErrorState, ServiceNotConnectedNotice } from "@/components/ui/status-states";
import { PROVISIONAL_INCOME_BANDS } from "@/config/app";
import { clearProfile, updateProfile } from "@/lib/api/profile";
import { useLanguage } from "@/lib/i18n/language-provider";
import { studentProfileSchema, type StudentProfileInput } from "@/lib/validation/schemas";

export default function ProfilePage() {
  const { t, locale, setLocale } = useLanguage();
  const [statusError, setStatusError] = useState<string | null>(null);
  const [clearDialogOpen, setClearDialogOpen] = useState(false);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<StudentProfileInput>({
    resolver: zodResolver(studentProfileSchema),
    defaultValues: {
      study_state: "Gujarat",
      education_level: "",
      institution_type: "",
      income_band: "",
      preferred_language: locale,
      has_disability: false,
      is_minority: false,
    },
  });

  const onSubmit = async (values: StudentProfileInput) => {
    setStatusError(null);
    if (values.preferred_language) {
      setLocale(values.preferred_language);
    }
    try {
      await updateProfile({
        study_state: values.study_state || null,
        study_district: values.study_district || null,
        education_level: values.education_level || null,
        course_name: values.course_name || null,
        institution_type: values.institution_type || null,
        academic_percentage: values.academic_percentage ?? null,
        current_year_of_study: values.current_year_of_study ?? null,
        domicile_state: values.domicile_state || null,
        annual_family_income: values.annual_family_income ?? null,
        income_band: values.income_band || null,
        reservation_category: values.reservation_category || null,
        gender: values.gender || null,
        has_disability: values.has_disability ?? null,
        is_minority: values.is_minority ?? null,
        preferred_language: values.preferred_language,
      });
    } catch (err) {
      setStatusError(
        err instanceof Error ? err.message : "Unable to save profile right now."
      );
    }
  };

  const handleClear = async () => {
    setClearDialogOpen(false);
    setStatusError(null);
    try {
      await clearProfile();
      reset();
    } catch (err) {
      setStatusError(
        err instanceof Error ? err.message : "Unable to clear profile right now."
      );
    }
  };

  return (
    <PortalShell title={t.nav.profile}>
      <div className="mx-auto max-w-4xl space-y-6">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
          <div>
            <h2 className="text-2xl font-bold tracking-tight text-navy-950">
              Progressive student profile
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Every field is optional. CivicBridge never asks for Aadhaar, PAN, bank details, or document scans.
            </p>
          </div>
          <Button variant="outline" size="sm" onClick={() => setClearDialogOpen(true)}>
            <Trash2 className="h-4 w-4 text-red-700" aria-hidden="true" />
            Clear profile
          </Button>
        </div>

        <ServiceNotConnectedNotice
          endpoint="GET/PATCH/DELETE /api/v1/profile"
          phase="Phase B"
          detail="Profile persistence and single-field deletion require Phase B authenticated sessions. Nothing is saved to browser localStorage."
        />

        {statusError ? <ErrorState title="Profile API unavailable" message={statusError} /> : null}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-6" noValidate>
          <Card>
            <CardHeader>
              <CardTitle>Education & institution details</CardTitle>
              <CardDescription>
                Core attributes used to filter UG and PG schemes in Gujarat.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="prof-state">State of study</Label>
                <Input id="prof-state" {...register("study_state")} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="prof-district">District of study (optional)</Label>
                <Input id="prof-district" placeholder="e.g., Ahmedabad" {...register("study_district")} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="prof-level">Education level</Label>
                <Select id="prof-level" {...register("education_level")}>
                  <option value="">Not specified</option>
                  <option value="ug">Undergraduate (UG)</option>
                  <option value="pg">Postgraduate (PG)</option>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="prof-course">Course name</Label>
                <Input id="prof-course" placeholder="e.g., B.Tech, M.Sc., MBA" {...register("course_name")} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="prof-inst">Institution type</Label>
                <Select id="prof-inst" {...register("institution_type")}>
                  <option value="">Not specified</option>
                  <option value="government">Government</option>
                  <option value="grant_in_aid">Grant-in-aid</option>
                  <option value="self_financed">Self-financed</option>
                  <option value="private">Private</option>
                  <option value="central">Central</option>
                  <option value="unknown">Unknown</option>
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="prof-year">Current year of study (1–6)</Label>
                <Input
                  id="prof-year"
                  type="number"
                  min={1}
                  max={6}
                  {...register("current_year_of_study", {
                    setValueAs: (v) => (v === "" || v === null || v === undefined ? undefined : Number(v)),
                  })}
                />
                {errors.current_year_of_study ? (
                  <p role="alert" className="text-xs text-red-700">
                    {errors.current_year_of_study.message}
                  </p>
                ) : null}
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="prof-pct">Latest qualifying percentage (0–100)</Label>
                <Input
                  id="prof-pct"
                  type="number"
                  step="0.01"
                  min={0}
                  max={100}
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
              <div className="space-y-1.5">
                <Label htmlFor="prof-domicile">Domicile state (optional)</Label>
                <Input id="prof-domicile" placeholder="Gujarat" {...register("domicile_state")} />
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Annual family income</CardTitle>
              <CardDescription>
                {t.eligibility.incomeBandNote}
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="prof-income">{t.eligibility.exactIncomeLabel}</Label>
                <Input
                  id="prof-income"
                  type="number"
                  min={0}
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
                <Label htmlFor="prof-band">{t.eligibility.incomeBandLabel}</Label>
                <Select id="prof-band" {...register("income_band")}>
                  <option value="">Not specified</option>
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
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Optional scheme-specific details & preferences</CardTitle>
              <CardDescription>
                Provide only if relevant to category, disability, gender-specific, or minority scholarships.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="prof-cat">Reservation category (optional)</Label>
                <Input id="prof-cat" placeholder="Only if applicable" {...register("reservation_category")} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="prof-gender">Gender (optional)</Label>
                <Input id="prof-gender" placeholder="Only if applicable" {...register("gender")} />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="prof-lang">Preferred language</Label>
                <Select id="prof-lang" {...register("preferred_language")}>
                  <option value="en">English</option>
                  <option value="gu">ગુજરાતી (Gujarati)</option>
                  <option value="hi">हिन्दी (Hindi)</option>
                </Select>
              </div>
              <div className="flex flex-col justify-center gap-2 pt-2 text-sm text-slate-700">
                <label className="inline-flex items-center gap-2">
                  <input type="checkbox" className="h-4 w-4 rounded border-slate-300" {...register("has_disability")} />
                  Applicable disability-related schemes
                </label>
                <label className="inline-flex items-center gap-2">
                  <input type="checkbox" className="h-4 w-4 rounded border-slate-300" {...register("is_minority")} />
                  Applicable minority-related schemes
                </label>
              </div>
            </CardContent>
          </Card>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <Link href="/settings" className="text-sm font-medium text-slate-600 hover:text-navy-900">
              Manage privacy & consent preferences
            </Link>
            <Button type="submit" variant="accent" disabled={isSubmitting}>
              {isSubmitting ? t.common.loading : "Save profile"}
            </Button>
          </div>
        </form>

        <ConfirmationDialog
          open={clearDialogOpen}
          title="Clear entire student profile?"
          description="This calls DELETE /api/v1/profile to clear all optional profile attributes while keeping your account intact."
          confirmLabel="Clear profile"
          destructive
          onConfirm={handleClear}
          onCancel={() => setClearDialogOpen(false)}
        />
      </div>
    </PortalShell>
  );
}
