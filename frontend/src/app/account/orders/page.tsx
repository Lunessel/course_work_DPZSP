"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { RepeatButton } from "@/components/RepeatButton";
import { api } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import { useOrderUpdates } from "@/lib/realtime";
import { DELIVERY_LABELS, ORDER_STATUS_LABELS, type Order, type OrderStatus } from "@/lib/types";

const STATUS_STYLES: Partial<Record<OrderStatus, string>> = {
  completed: "bg-green-100 text-green-800",
  cancelled: "bg-neutral-200 text-neutral-700",
  awaiting_payment: "bg-amber-100 text-amber-800",
};

export default function OrderHistoryPage() {
  const [orders, setOrders] = useState<Order[] | null>(null);
  const [error, setError] = useState(false);

  const load = useCallback(() => {
    api<Order[]>("/orders")
      .then(setOrders)
      .catch(() => setError(true));
  }, []);
  useEffect(load, [load]);
  useOrderUpdates(() => load());

  return (
    <main className="mx-auto max-w-5xl space-y-4 p-6">
      <h1 className="text-2xl font-bold">Мої замовлення</h1>
      {error && (
        <p role="alert" className="text-red-600">
          Не вдалося завантажити замовлення.
        </p>
      )}
      {orders === null ? (
        !error && <p className="text-neutral-500">Завантаження…</p>
      ) : orders.length === 0 ? (
        <p className="text-neutral-600">
          Замовлень ще немає.{" "}
          <Link href="/" className="text-orange-600 hover:underline">
            Обрати заклад
          </Link>
        </p>
      ) : (
        <ul className="space-y-3">
          {orders.map((order) => (
            <li
              key={order.id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-neutral-200 bg-white p-4"
            >
              <div className="space-y-1 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <Link href={`/orders/${order.id}`} className="font-semibold hover:text-orange-600">
                    №{order.id} · {order.restaurant.name}
                  </Link>
                  <span className={`rounded-full px-2 py-0.5 text-xs font-medium ${STATUS_STYLES[order.status] ?? "bg-orange-100 text-orange-800"}`}>
                    {ORDER_STATUS_LABELS[order.status]}
                  </span>
                </div>
                <p className="text-neutral-600">
                  {order.items.map((i) => `${i.name} × ${i.quantity}`).join(", ")}
                </p>
                <p className="text-neutral-500">
                  {formatDate(order.created_at)} · {DELIVERY_LABELS[order.delivery_type]} · {formatMoney(order.total)}
                  {order.review && ` · ваша оцінка ${"★".repeat(order.review.rating)}`}
                </p>
              </div>
              {(order.status === "completed" || order.status === "cancelled") && <RepeatButton orderId={order.id} />}
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
