"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { FormError } from "@/components/forms";
import { api, errorMessage } from "@/lib/api";
import type { AdminOrder, AdminRestaurant, AdminUser, OrderStatus } from "@/lib/types";

const IN_PROGRESS: OrderStatus[] = ["new", "accepted", "preparing", "ready", "delivering"];

type Summary = { inProgress: number; waiting: number; onShift: number; free: number; restaurants: number; unmanaged: number };

function Card({ href, title, value, hint }: { href: string; title: string; value: number; hint: string }) {
  return (
    <Link href={href} className="block rounded-lg border border-neutral-200 bg-white p-5 hover:border-orange-300">
      <p className="text-sm text-neutral-500">{title}</p>
      <p className="text-3xl font-bold">{value}</p>
      <p className="mt-1 text-sm text-neutral-600">{hint}</p>
    </Link>
  );
}

export default function AdminHomePage() {
  const [summary, setSummary] = useState<Summary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      api<AdminOrder[]>("/admin/orders"),
      api<AdminUser[]>("/admin/users?role=courier"),
      api<AdminRestaurant[]>("/admin/restaurants"),
    ])
      .then(([orders, couriers, restaurants]) => {
        const active = orders.filter((o) => IN_PROGRESS.includes(o.status));
        const onShift = couriers.filter((c) => c.is_active && c.courier?.on_shift);
        setSummary({
          inProgress: active.length,
          waiting: active.filter((o) => o.delivery_type !== "pickup" && !o.courier && o.status !== "new").length,
          onShift: onShift.length,
          free: onShift.filter((c) => !c.courier?.active_order_id).length,
          restaurants: restaurants.filter((r) => r.is_active).length,
          unmanaged: restaurants.filter((r) => r.is_active && !r.manager).length,
        });
      })
      .catch((e) => setError(errorMessage(e)));
  }, []);

  return (
    <main className="mx-auto max-w-5xl space-y-4 p-6">
      <h1 className="text-2xl font-bold">Огляд</h1>
      <FormError message={error} />
      {summary === null ? (
        !error && <p className="text-neutral-500">Завантаження…</p>
      ) : (
        <div className="grid gap-4 sm:grid-cols-3">
          <Card href="/admin/orders" title="Замовлень у роботі" value={summary.inProgress} hint={`Чекають кур'єра: ${summary.waiting}`} />
          <Card href="/admin/users" title="Кур'єрів на зміні" value={summary.onShift} hint={`З них вільних: ${summary.free}`} />
          <Card
            href="/admin/restaurants"
            title="Закладів працює"
            value={summary.restaurants}
            hint={summary.unmanaged ? `Без менеджера: ${summary.unmanaged}` : "У всіх є менеджер"}
          />
        </div>
      )}
    </main>
  );
}
