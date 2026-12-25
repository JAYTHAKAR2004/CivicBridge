"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Eye, EyeOff } from "lucide-react";

import { LanguageSwitcher } from "@/components/layout/language-switcher";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CivicBridgeLogo } from "@/components/ui/civic-logo";
import { Input, Label, Select } from "@/components/ui/input";
import { ErrorState } from "@/components/ui/status-states";
import { registerAccount } from "@/lib/api/auth";
import { useLanguage } from "@/lib/i18n/language-provider";
import { registerSchema, type RegisterInput } from "@/lib/validation/schemas";

export default function RegisterPage() {
  const { t, locale } = useLanguage();
  const router = useRouter();
  const [showPassword, setShowPassword] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterInput>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      email: "",
      password: "",
      confirmPassword: "",
      preferred_language: locale,
    },
  });

  const onSubmit = async (values: RegisterInput) => {
    setSubmitError(null);
    try {
      await registerAccount({
        email: values.email,
        password: values.password,
        preferred_language: values.preferred_language,
      });
      router.push("/login?registered=1");
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Unable to create account right now."
      );
    }
  };

  return (
    <div className="civic-jaali-bg flex min-h-screen flex-col">
      <header className="flex h-16 items-center justify-between border-b border-border-subtle bg-ivory/95 px-4 sm:px-6">
        <CivicBridgeLogo />
        <LanguageSwitcher />
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="w-full max-w-md space-y-4">
          <Card className="border-t-4 border-t-navy-900">
            <CardHeader>
              <CardTitle className="text-xl">{t.common.createAccount}</CardTitle>
              <CardDescription>
                Passwords are hashed with Argon2id on the server. No credentials are stored in browser localStorage.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {submitError ? <ErrorState title="Registration failed" message={submitError} /> : null}

              <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
                <div className="space-y-1.5">
                  <Label htmlFor="reg-email">Email address</Label>
                  <Input
                    id="reg-email"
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
                  <Label htmlFor="reg-lang">Preferred language</Label>
                  <Select id="reg-lang" {...register("preferred_language")}>
                    <option value="en">English</option>
                    <option value="gu">ગુજરાતી (Gujarati)</option>
                    <option value="hi">हिन्दी (Hindi)</option>
                  </Select>
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="reg-password">Password (10+ chars, letters & number/symbol)</Label>
                  <div className="relative">
                    <Input
                      id="reg-password"
                      type={showPassword ? "text" : "password"}
                      autoComplete="new-password"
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

                <div className="space-y-1.5">
                  <Label htmlFor="reg-confirm">Confirm password</Label>
                  <Input
                    id="reg-confirm"
                    type={showPassword ? "text" : "password"}
                    autoComplete="new-password"
                    aria-invalid={Boolean(errors.confirmPassword)}
                    {...register("confirmPassword")}
                  />
                  {errors.confirmPassword ? (
                    <p role="alert" className="text-xs text-red-700">
                      {errors.confirmPassword.message}
                    </p>
                  ) : null}
                </div>

                <Button type="submit" className="w-full" disabled={isSubmitting}>
                  {isSubmitting ? t.common.loading : t.common.createAccount}
                </Button>
              </form>

              <p className="text-center text-xs text-slate-600">
                Already have an account?{" "}
                <Link href="/login" className="font-semibold text-teal-700 hover:text-teal-800">
                  {t.common.signIn}
                </Link>
              </p>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}
