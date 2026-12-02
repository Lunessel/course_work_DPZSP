"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { useAuth } from "@/lib/auth";
import type { Role } from "@/lib/types";

/** Hides a section from other roles. The API checks roles too; this only guides the user. */
export function RequireRole({ role, children }: { role: Role; children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  if (loading || !user) return <p className="mx-auto max-w-5xl p-6 text-neutral-500">Завантаження…</p>;
  if (user.role !== role) {
    return <p className="mx-auto max-w-5xl p-6 text-red-600">Цей розділ недоступний для вашої ролі.</p>;
  }
  return <>{children}</>;
}
