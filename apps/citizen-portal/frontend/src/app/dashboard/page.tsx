"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  ArrowRight,
  Bookmark,
  Calendar,
  FileText,
  History,
  MessageSquare,
  Search,
} from "lucide-react";

import { PortalShell } from "@/components/layout/portal-shell";
import { useAuth } from "@/components/providers/auth-provider";
import { ProfileCompletionCard } from "@/components/shared/profile-completion-card";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DisclaimerBanner, EmptyState, LoadingSkeleton } from "@/components/ui/status-states";
import { getPortalHealth, getScholarshipsHealth } from "@/lib/api/health";
import { listScholarships } from "@/lib/api/scholarships";
import { useLanguage } from "@/lib/i18n/language-provider";
import { formatDate } from "@/lib/utils";

function ServiceHealthPill({
  label,
  isPending,
  isSuccess,
}: {
  label: string;
  isPending: boolean;
  isSuccess: boolean;
}) {
  return (
    <div className="flex items-center justify-between rounded-md border border-border-subtle bg-ivory/70 px-3.5 py-2.5 text-xs">
      <span className="font-medium text-ink-primary">{label}</span>
      {isPending ? (
        <Badge variant="neutral">Checking</Badge>
      ) : isSuccess ? (
        <Badge variant="success">Live</Badge>
      ) : (
        <Badge variant="warning">Unreachable</Badge>
      )}
    </div>
  );
}

export default function DashboardPage() {
  const { t } = useLanguage();
  const router = useRouter();
  const { user, isAuthenticated, isLoading } = useAuth();

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.replace("/login");
    }
  }, [isLoading, isAuthenticated, router]);

  const portalHealth = useQuery({
    queryKey: ["health", "portal"],
    queryFn: getPortalHealth,
    retry: false,
    enabled: isAuthenticated,
  });

  const scholarshipsHealth = useQuery({
    queryKey: ["health", "scholarships"],
    queryFn: getScholarshipsHealth,
    retry: false,
    enabled: isAuthenticated,
  });

  const catalogueQuery = useQuery({
    queryKey: ["scholarships", "dashboard-deadlines"],
    queryFn: () => listScholarships({ page: 1, page_size: 20, sort: "deadline_asc" }),
    retry: false,
    enabled: isAuthenticated,
  });

  if (isLoading || !isAuthenticated || !user) {
    return (
      <PortalShell title={t.nav.dashboard}>
        <div className="space-y-4">
          <p className="text-sm text-slate-600">
            {isLoading ? "Checking your session..." : "Redirecting to sign in..."}
          </p>
          <LoadingSkeleton rows={3} />
        </div>
      </PortalShell>
    );
  }

  const publishedDeadlineSchemes = (catalogueQuery.data?.items ?? []).filter(
    (s) => s.deadline_status === "published" && Boolean(s.application_deadline)
  );

  return (
    <PortalShell title={t.nav.dashboard}>
      <div className="space-y-6">
        <section className="flex flex-col justify-between gap-4 rounded-lg border border-border-subtle border-t-4 border-t-navy-900 bg-white p-6 sm:flex-row sm:items-center">
          <div>
            <p className="civic-eyebrow mb-1">STUDENT PORTAL</p>
            <h2 className="text-xl font-bold tracking-tight text-navy-900">
              Welcome back, {user.email}
            </h2>
            <p className="mt-1 text-sm text-ink-secondary">
              Your server-managed session is active (preferred language:{" "}
              <span className="font-semibold uppercase text-navy-900">{user.preferred_language}</span>). Explore verified scholarships, check deterministic eligibility, or review document checklists.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              href="/scholarships"
              className="inline-flex h-10 items-center gap-2 rounded-md bg-navy-900 px-4 text-sm font-semibold text-white transition-colors hover:bg-navy-800"
            >
              <Search className="h-4 w-4" aria-hidden="true" />
              {t.common.exploreScholarships}
            </Link>
            <Link
              href="/assistant"
              className="inline-flex h-10 items-center gap-2 rounded-md border border-border-strong bg-white px-4 text-sm font-semibold text-navy-900 transition-colors hover:bg-ivory"
            >
              <MessageSquare className="h-4 w-4" aria-hidden="true" />
              {t.nav.assistant}
            </Link>
          </div>
        </section>

        <DisclaimerBanner />

        <div className="grid gap-6 lg:grid-cols-3">
          <ProfileCompletionCard completedFields={0} totalFields={8} />

          <Card className="lg:col-span-2">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-teal-700" aria-hidden="true" />
                Live Backend Connectivity
              </CardTitle>
              <CardDescription>
                Real-time check against the Citizen Portal and Scholarship Services FastAPI backends.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              <ServiceHealthPill
                label="Citizen Portal API (via /api/portal/health/live)"
                isPending={portalHealth.isPending}
                isSuccess={portalHealth.isSuccess}
              />
              <ServiceHealthPill
                label="Scholarship Services API (via /api/scholarships/health/live)"
                isPending={scholarshipsHealth.isPending}
                isSuccess={scholarshipsHealth.isSuccess}
              />
              <p className="pt-1 text-xs text-slate-500">
                Authentication, verified scholarship discovery, deterministic C1 eligibility evaluation, document guidance, and the grounded assistant proxy are active.
              </p>
            </CardContent>
          </Card>
        </div>

        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Bookmark className="h-4 w-4 text-navy-800" aria-hidden="true" />
                Saved scholarships
              </CardTitle>
              <CardDescription>
                Powered by snapshot records in Citizen Portal PostgreSQL once saved-scholarships endpoints connect.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <EmptyState
                title="No saved scholarships yet"
                description="Explore verified Gujarat state and central schemes in the live discovery catalogue."
                action={
                  <Link
                    href="/scholarships"
                    className="inline-flex items-center gap-1.5 text-sm font-medium text-teal-700 hover:text-teal-800"
                  >
                    Browse verified scholarships
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                }
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Calendar className="h-4 w-4 text-navy-800" aria-hidden="true" />
                Important deadlines
              </CardTitle>
              <CardDescription>
                Only officially published, verified deadlines from Scholarship Services appear here.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {publishedDeadlineSchemes.length > 0 ? (
                <ul className="divide-y divide-slate-100 text-sm">
                  {publishedDeadlineSchemes.map((scheme) => (
                    <li
                      key={scheme.scheme_code}
                      className="flex items-center justify-between gap-3 py-2.5"
                    >
                      <Link
                        href={`/scholarships/${encodeURIComponent(scheme.scheme_code)}`}
                        className="font-medium text-navy-900 hover:text-teal-700"
                      >
                        {scheme.name}
                      </Link>
                      <Badge variant="teal">{formatDate(scheme.application_deadline)}</Badge>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState
                  title="No published deadlines currently open"
                  description="CivicBridge never fabricates countdowns or copies deadlines from previous academic cycles."
                />
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <FileText className="h-4 w-4 text-navy-800" aria-hidden="true" />
                Application preparation checklist
              </CardTitle>
            </CardHeader>
            <CardContent>
              <EmptyState
                title="Review scheme-specific documents"
                description="Inspect verified mandatory and conditional documents for any Gujarat or central scholarship."
                action={
                  <Link
                    href="/documents"
                    className="inline-flex items-center gap-1.5 text-sm font-medium text-teal-700 hover:text-teal-800"
                  >
                    Open document guidance
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                }
              />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <History className="h-4 w-4 text-navy-800" aria-hidden="true" />
                Scholarship assistant
              </CardTitle>
            </CardHeader>
            <CardContent>
              <EmptyState
                title="Need help narrowing down schemes?"
                description="Ask the grounded Scholarship Assistant for discovery, document checklists, and deterministic C1 assessments."
                action={
                  <Link
                    href="/assistant"
                    className="inline-flex items-center gap-1.5 text-sm font-medium text-teal-700 hover:text-teal-800"
                  >
                    Open assistant
                    <ArrowRight className="h-4 w-4" aria-hidden="true" />
                  </Link>
                }
              />
            </CardContent>
          </Card>
        </div>
      </div>
    </PortalShell>
  );
}
