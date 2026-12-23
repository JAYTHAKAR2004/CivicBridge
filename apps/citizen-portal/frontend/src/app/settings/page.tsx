"use client";

import { useState } from "react";
import { Shield, Trash2 } from "lucide-react";

import { LanguageSwitcher } from "@/components/layout/language-switcher";
import { PortalShell } from "@/components/layout/portal-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmationDialog } from "@/components/ui/confirmation-dialog";
import { ErrorState, ServiceNotConnectedNotice } from "@/components/ui/status-states";
import { deleteAccount } from "@/lib/api/auth";
import { revokeConsentRecord } from "@/lib/api/consent";
import { useLanguage } from "@/lib/i18n/language-provider";

export default function SettingsPage() {
  const { t } = useLanguage();
  const [deleteDialogOpen, setDeleteDialogOpen] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const handleDeleteAccount = async () => {
    setDeleteDialogOpen(false);
    setActionError(null);
    try {
      await deleteAccount();
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Account deletion is not available yet."
      );
    }
  };

  const handleDemoRevokeAttempt = async () => {
    setActionError(null);
    try {
      await revokeConsentRecord("preview");
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : "Consent revocation API is not yet available."
      );
    }
  };

  return (
    <PortalShell title={t.nav.settings}>
      <div className="mx-auto max-w-4xl space-y-6">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-navy-950">
            Settings, privacy & consent
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Manage language, explicit cross-network consent, sessions, and account lifecycle.
          </p>
        </div>

        {actionError ? <ErrorState title="Backend endpoint unavailable" message={actionError} /> : null}

        <Card>
          <CardHeader>
            <CardTitle>Language preference</CardTitle>
            <CardDescription>
              Switches navigation, form labels, and guidance copy across English, Gujarati, and Hindi.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <LanguageSwitcher />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Shield className="h-4 w-4 text-teal-700" aria-hidden="true" />
              Consent management
            </CardTitle>
            <CardDescription>
              Hiding a UI element never revokes backend consent. Revocation appends an immutable revocation event linked to the original approval in PostgreSQL.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <ServiceNotConnectedNotice
              endpoint="GET /api/v1/consent & POST /api/v1/consent/{consent_id}/revoke"
              phase="Phase B"
              detail="Consent records are append-only with DB-level revocation triggers (ON DELETE RESTRICT, matching session/origin/network/user checks). No approved_fields payload is stored."
            />
            <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm">
              <span className="text-slate-600">No active persisted consent records loaded.</span>
              <Button variant="outline" size="sm" onClick={handleDemoRevokeAttempt}>
                Test revoke call
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Sessions & security</CardTitle>
            <CardDescription>
              Planned authentication uses DB-backed opaque HttpOnly sessions (SHA-256 hashed tokens only) with CSRF synchronizer protection.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-2 text-sm text-slate-600">
            <p>No authentication tokens or sensitive profile attributes are stored in browser localStorage.</p>
            <p>Provider API keys (BYOK) are never sent to CivicBridge backends or partner networks.</p>
          </CardContent>
        </Card>

        <Card className="border-red-200">
          <CardHeader>
            <CardTitle className="text-red-900">Account deletion</CardTitle>
            <CardDescription>
              Deleting an account cascades sessions, student profile, and saved scholarship snapshots, while anonymizing historical audit/consent records (`user_id = NULL`).
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Button variant="danger" onClick={() => setDeleteDialogOpen(true)}>
              <Trash2 className="h-4 w-4" aria-hidden="true" />
              Delete account
            </Button>
          </CardContent>
        </Card>

        <ConfirmationDialog
          open={deleteDialogOpen}
          title="Delete CivicBridge account?"
          description="This calls DELETE /api/v1/auth/me. Your sessions, profile, and saved scholarship snapshots will be removed permanently."
          confirmLabel="Delete account"
          destructive
          onConfirm={handleDeleteAccount}
          onCancel={() => setDeleteDialogOpen(false)}
        />
      </div>
    </PortalShell>
  );
}
