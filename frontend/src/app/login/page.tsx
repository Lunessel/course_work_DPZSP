"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Field, FormError, SubmitButton } from "@/components/forms";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { HOME_BY_ROLE } from "@/lib/types";

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    try {
      const user = await login(String(form.get("email")), String(form.get("password")));
      router.push(HOME_BY_ROLE[user.role]);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Не вдалося увійти. Спробуйте ще раз.");
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto max-w-sm space-y-6 p-6">
      <h1 className="text-2xl font-bold">Вхід</h1>
      <form onSubmit={handleSubmit} className="space-y-4">
        <Field label="Email" name="email" type="email" autoComplete="email" required />
        <Field label="Пароль" name="password" type="password" autoComplete="current-password" required />
        <FormError message={error} />
        <SubmitButton busy={busy}>Увійти</SubmitButton>
      </form>
      <p className="text-sm text-neutral-600">
        Немає акаунта?{" "}
        <Link href="/register" className="text-orange-600 hover:underline">
          Зареєструватися
        </Link>
      </p>
    </main>
  );
}
