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
import { useLanguage } from "@/lib/i18n/language-provider";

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
    <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs">
      <span className="font-medium text-slate-700">{label}</span>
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

  return (
    <PortalShell title={t.nav.dashboard}>
      <div className="space-y-6">
        {/* Welcome banner */}
        <section className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-xl font-bold tracking-tight text-navy-950">
              Welcome back, {user.email}
            </h2>
            <p className="mt-1 text-sm text-slate-600">
              Your server-managed session is active (preferred language:{" "}
              <span className="font-medium uppercase">{user.preferred_language}</span>). Explore scholarships or continue completing your minimal profile.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              href="/scholarships"
              className="inline-flex items-center gap-2 rounded-lg bg-navy-900 px-4 py-2 text-sm font-medium text-white hover:bg-navy-800"
            >
              <Search className="h-4 w-4" aria-hidden="true" />
              {t.common.exploreScholarships}
            </Link>
            <Link
              href="/assistant"
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50"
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
                Real-time check against the two independently deployed Phase A FastAPI health endpoints.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              <ServiceHealthPill
                label="Citizen Portal API (/api/v1/health/live)"
                isPending={portalHealth.isPending}
                isSuccess={portalHealth.isSuccess}
              />
              <ServiceHealthPill
                label="Scholarship Services API (/api/v1/health/live)"
                isPending={scholarshipsHealth.isPending}
                isSuccess={scholarshipsHealth.isSuccess}
              />
              <p className="pt-1 text-xs text-slate-500">
                Authentication and DB-backed opaque sessions are active (Phase B). Scholarship search, eligibility evaluation, and AI runtime endpoints connect in later phases.
              </p>
            </CardContent>
          </Card>
        </div>

        {/* Saved, Deadlines, Checklist, Recently Viewed */}
        <div className="grid gap-6 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Bookmark className="h-4 w-4 text-navy-800" aria-hidden="true" />
                Saved scholarships
              </CardTitle>
              <CardDescription>
                Powered by snapshot records in Citizen Portal PostgreSQL once Phase B connects.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <EmptyState
                title="No saved scholarships yet"
                description="Saved scholarship bookmarking connects in the next Phase B slice."
                action={
                  <Link
                    href="/scholarships"
                    className="inline-flex items-center gap-1.5 text-sm font-medium text-teal-700 hover:text-teal-800"
                  >
                    Browse discovery preview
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
                Only officially published, verified deadlines appear here.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <EmptyState
                title="No published deadlines loaded"
                description="CivicBridge never fabricates countdowns or copies deadlines from previous academic cycles."
              />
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
                title="No active document checklists"
                description="Open a scholarship or visit Documents to preview how mandatory and conditional document checklists work."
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
                Recently viewed scholarships
              </CardTitle>
            </CardHeader>
            <CardContent>
              <EmptyState
                title="Nothing viewed yet"
                description="Schemes you open during your session will appear here without storing sensitive profile data in localStorage."
              />
            </CardContent>
          </Card>
        </div>
      </div>
    </PortalShell>
  );
}
