"use client";

import { CheckCircle2, HelpCircle, XCircle } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { useLanguage } from "@/lib/i18n/language-provider";
import type { EligibilityStatus } from "@/types";

export function EligibilityBadge({ status }: { status: EligibilityStatus }) {
  const { t } = useLanguage();

  if (status === "potentially_eligible") {
    return (
      <Badge variant="success">
        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
        {t.eligibility.potentially_eligible}
      </Badge>
    );
  }

  if (status === "not_eligible") {
    return (
      <Badge variant="danger">
        <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
        {t.eligibility.not_eligible}
      </Badge>
    );
  }

  return (
    <Badge variant="warning">
      <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
      {t.eligibility.insufficient_information}
    </Badge>
  );
}
