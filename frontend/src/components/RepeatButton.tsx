"use client";

import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { Order } from "@/lib/types";

function describe(error: unknown): string {
  if (!(error instanceof ApiError)) return "Немає зв'язку з сервером.";
  if (error.code === "dishes_unavailable") {
    const dishes = (error.details.dishes as { name: string }[] | undefined) ?? [];
    return `Зараз недоступні: ${dishes.map((d) => d.name).join(", ")}. Зберіть замовлення в меню закладу.`;
  }
  return error.message;
}

/** One click places the same order again at today's prices; online orders go to the payment page. */
export function RepeatButton({ orderId, className = "" }: { orderId: number; className?: string }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Same key for retries of this click: a lost response cannot create two orders.
  const key = useRef<string | null>(null);

  async function repeat() {
    key.current ??= crypto.randomUUID();
    setBusy(true);
    setError(null);
    try {
      const order = await api<Order>(`/orders/${orderId}/repeat`, {
        method: "POST",
        headers: { "Idempotency-Key": key.current },
      });
      router.push(order.status === "awaiting_payment" ? `/orders/${order.id}/pay` : `/orders/${order.id}`);
    } catch (e) {
      if (e instanceof ApiError) key.current = null; // a definite answer: the next click is a new attempt
      setError(describe(e));
      setBusy(false);
    }
  }

  return (
    <div className="space-y-1">
      <button
        onClick={() => void repeat()}
        disabled={busy}
        className={`rounded-md border border-orange-300 px-3 py-1.5 text-sm text-orange-700 hover:bg-orange-50 disabled:opacity-60 ${className}`}
      >
        {busy ? "Оформлюємо…" : "Повторити"}
      </button>
      {error && (
        <p role="alert" className="text-xs text-red-700">
          {error}
        </p>
      )}
    </div>
  );
}
