"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Field, FormError, SubmitButton } from "@/components/forms";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const FIELD_LABELS: Record<string, string> = {
  email: "Email",
  password: "Пароль",
  full_name: "Ім'я",
  phone: "Телефон",
};

function describe(error: unknown): string {
  if (!(error instanceof ApiError)) return "Не вдалося зареєструватися. Спробуйте ще раз.";
  const errors = error.details.errors as { loc: string[] }[] | undefined;
  if (error.code === "validation_error" && errors?.length) {
    const fields = errors.map((e) => FIELD_LABELS[e.loc.at(-1) ?? ""] ?? e.loc.at(-1));
    return `Перевірте поля: ${[...new Set(fields)].join(", ")}`;
  }
  return error.message;
}

export default function RegisterPage() {
  const { register } = useAuth();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError(null);
    try {
      await register({
        email: String(form.get("email")),
        password: String(form.get("password")),
        full_name: String(form.get("full_name")),
        phone: String(form.get("phone")),
      });
      router.push("/");
    } catch (e) {
      setError(describe(e));
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto max-w-sm space-y-6 p-6">
      <h1 className="text-2xl font-bold">Реєстрація</h1>
      <form onSubmit={handleSubmit} className="space-y-4">
        <Field label="Ім'я" name="full_name" autoComplete="name" required minLength={2} />
        <Field label="Email" name="email" type="email" autoComplete="email" required />
        <Field label="Телефон" name="phone" type="tel" autoComplete="tel" placeholder="+380501112233" required />
        <Field
          label="Пароль (від 8 символів)"
          name="password"
          type="password"
          autoComplete="new-password"
          required
          minLength={8}
        />
        <FormError message={error} />
        <SubmitButton busy={busy}>Зареєструватися</SubmitButton>
      </form>
      <p className="text-sm text-neutral-600">
        Вже маєте акаунт?{" "}
        <Link href="/login" className="text-orange-600 hover:underline">
          Увійти
        </Link>
      </p>
    </main>
  );
}
