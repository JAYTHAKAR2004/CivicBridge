"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { CheckCircle2, Eye, EyeOff } from "lucide-react";

import { LanguageSwitcher } from "@/components/layout/language-switcher";
import { useAuth } from "@/components/providers/auth-provider";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CivicBridgeLogo } from "@/components/ui/civic-logo";
import { Input, Label } from "@/components/ui/input";
import { ErrorState } from "@/components/ui/status-states";
import { useLanguage } from "@/lib/i18n/language-provider";
import { loginSchema, type LoginInput } from "@/lib/validation/schemas";

function LoginFormContent() {
  const { t } = useLanguage();
  const { login, sessionMessage, clearSessionMessage } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();
  const justRegistered = searchParams.get("registered") === "1";

  const [showPassword, setShowPassword] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginInput>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: "", password: "" },
  });

  const onSubmit = async (values: LoginInput) => {
    setSubmitError(null);
    clearSessionMessage();
    try {
      await login(values);
      router.push("/dashboard");
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Unable to sign in right now. Please try again."
      );
    }
  };

  return (
    <Card className="border-t-4 border-t-navy-900">
      <CardHeader>
        <p className="civic-eyebrow">STUDENT ACCESS</p>
        <CardTitle className="text-xl">{t.common.signIn}</CardTitle>
        <CardDescription>
          Access your account session via a secure HTTP-only cookie. Exploring scholarships also works without signing in.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {justRegistered ? (
          <div
            role="status"
            className="flex items-start gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-xs text-emerald-900"
          >
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" aria-hidden="true" />
            <span>Account created successfully. Please sign in with your email and password.</span>
          </div>
        ) : null}

        {sessionMessage ? (
          <ErrorState title="Session ended" message={sessionMessage} />
        ) : null}

        {submitError ? <ErrorState title="Sign in failed" message={submitError} /> : null}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          <div className="space-y-1.5">
            <Label htmlFor="login-email">Email address</Label>
            <Input
              id="login-email"
              type="email"
              autoComplete="email"
              placeholder="student@example.edu"
              aria-invalid={Boolean(errors.email)}
              {...register("email")}
            />
            {errors.email ? (
              <p role="alert" className="text-xs text-red-700">
                {errors.email.message}
              </p>
            ) : null}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="login-password">Password</Label>
            <div className="relative">
              <Input
                id="login-password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                aria-invalid={Boolean(errors.password)}
                className="pr-10"
                {...register("password")}
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-800"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            {errors.password ? (
              <p role="alert" className="text-xs text-red-700">
                {errors.password.message}
              </p>
            ) : null}
          </div>

          <Button type="submit" className="w-full" disabled={isSubmitting}>
            {isSubmitting ? t.common.loading : t.common.signIn}
          </Button>
        </form>

        <p className="text-center text-xs text-slate-600">
          Don&apos;t have an account?{" "}
          <Link href="/register" className="font-semibold text-teal-700 hover:text-teal-800">
            {t.common.createAccount}
          </Link>
        </p>
        <p className="text-center text-xs text-slate-500">
          <Link href="/scholarships" className="hover:underline">
            Continue as guest to explore scholarships
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}

export default function LoginPage() {
  return (
    <div className="flex min-h-screen flex-col bg-surface-canvas">
      <header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6">
        <CivicBridgeLogo />
        <LanguageSwitcher />
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="w-full max-w-md space-y-4">
          <Suspense fallback={<Card><CardContent className="p-6 text-sm text-slate-500">Loading...</CardContent></Card>}>
            <LoginFormContent />
          </Suspense>
        </div>
      </main>
    </div>
  );
}
