"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ProgressIndicator } from "@/components/shared/progress-indicator";

export function ProfileCompletionCard({
  completedFields,
  totalFields,
  nextPrompt = "Add study state, education level, and course first — sensitive fields are only requested when a scheme needs them.",
}: {
  completedFields: number;
  totalFields: number;
  nextPrompt?: string;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Profile completion</CardTitle>
        <CardDescription>
          Progressive collection keeps your personal data minimal.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <ProgressIndicator
          value={completedFields}
          max={totalFields}
          label={`${completedFields} of ${totalFields} core fields provided`}
        />
        <p className="text-xs leading-relaxed text-slate-600">{nextPrompt}</p>
        <Link
          href="/profile"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-teal-700 hover:text-teal-800"
        >
          Update profile
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
        </Link>
      </CardContent>
    </Card>
  );
}
