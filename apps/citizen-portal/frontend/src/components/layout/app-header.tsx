"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { LogOut, Menu } from "lucide-react";

import { LanguageSwitcher } from "@/components/layout/language-switcher";
import { useAuth } from "@/components/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { CivicBridgeLogo } from "@/components/ui/civic-logo";
import { useLanguage } from "@/lib/i18n/language-provider";

export function AppHeader({
  title,
  onOpenMobileMenu,
}: {
  title?: string;
  onOpenMobileMenu: () => void;
}) {
  const { t } = useLanguage();
  const { user, isAuthenticated, logout } = useAuth();
  const router = useRouter();
  const [signingOut, setSigningOut] = useState(false);

  const handleLogout = async () => {
    setSigningOut(true);
    try {
      await logout();
    } catch {
      // Auth state is always cleared in AuthProvider; redirect user safely to /login.
    } finally {
      setSigningOut(false);
      router.push("/login");
    }
  };

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-border-subtle bg-white/95 px-4 backdrop-blur-xs sm:px-6">
      <div className="flex items-center gap-3">
        <Button
          variant="ghost"
          size="icon"
          onClick={onOpenMobileMenu}
          aria-label={t.nav.menu}
          className="lg:hidden"
        >
          <Menu className="h-5 w-5" />
        </Button>
        <div className="lg:hidden">
          <CivicBridgeLogo compact />
        </div>
        {title ? (
          <h1 className="hidden text-base font-bold tracking-tight text-navy-900 sm:block">
            {title}
          </h1>
        ) : null}
      </div>

      <div className="flex items-center gap-2 sm:gap-3">
        <LanguageSwitcher />
        {isAuthenticated && user ? (
          <div className="flex items-center gap-2">
            <span className="hidden max-w-[180px] truncate text-xs font-medium text-ink-secondary md:inline">
              {user.email}
            </span>
            <Button
              variant="outline"
              size="sm"
              onClick={handleLogout}
              disabled={signingOut}
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              {signingOut ? t.common.loading : t.common.signOut}
            </Button>
          </div>
        ) : (
          <Link
            href="/login"
            className="inline-flex h-9 items-center rounded-md border border-border-strong bg-white px-3 text-xs font-semibold text-navy-900 hover:bg-ivory"
          >
            {t.common.signIn}
          </Link>
        )}
      </div>
    </header>
  );
}
