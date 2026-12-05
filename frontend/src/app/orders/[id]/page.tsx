"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { DeliveryTracking } from "@/components/DeliveryTracking";
import { PriceLines } from "@/components/PriceLines";
import { RepeatButton } from "@/components/RepeatButton";
import { ReviewForm } from "@/components/ReviewForm";
import { RequireRole } from "@/components/RequireRole";
import { api, ApiError } from "@/lib/api";
import { formatMoney, formatTime } from "@/lib/format";
import { useOrderUpdates } from "@/lib/realtime";
import { CANCELLABLE, DELIVERY_LABELS, ORDER_STATUS_LABELS, PAYMENT_LABELS, type Order } from "@/lib/types";

type State = { status: "loading" } | { status: "missing" } | { status: "error" } | { status: "ready"; order: Order };

function OrderDetails() {
  const { id } = useParams<{ id: string }>();
  const [state, setState] = useState<State>({ status: "loading" });
  const [cancelError, setCancelError] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);

  const load = useCallback(() => {
    api<Order>(`/orders/${id}`)
      .then((order) => setState({ status: "ready", order }))
      .catch((e) => setState({ status: e instanceof ApiError && e.status === 404 ? "missing" : "error" }));
  }, [id]);

  useEffect(load, [load]);
  // Status changes arrive live; after a reconnect the order is re-read in case something was missed.
  useOrderUpdates((message) => {
    if (message === null || message.order_id === Number(id)) load();
  });

  if (state.status === "loading") return <p className="text-neutral-500">Завантаження…</p>;
  if (state.status !== "ready") {
    return (
      <p role="alert" className="text-red-600">
        {state.status === "missing" ? "Замовлення не знайдено." : "Не вдалося завантажити замовлення."}
      </p>
    );
  }

  const { order } = state;

  async function cancel() {
    const refund = order.payment.status === "paid" ? " Оплату буде повернено." : "";
    if (!window.confirm(`Скасувати замовлення №${order.id}?${refund}`)) return;
    setCancelling(true);
    setCancelError(null);
    try {
      setState({ status: "ready", order: await api<Order>(`/orders/${order.id}/cancel`, { method: "POST" }) });
    } catch (e) {
      setCancelError(
        e instanceof ApiError && e.code === "invalid_transition"
          ? "Заклад уже почав готувати, тому скасувати замовлення не можна."
          : e instanceof ApiError
            ? e.message
            : "Немає зв'язку з сервером.",
      );
      // The status may have changed meanwhile: show the current one.
      api<Order>(`/orders/${order.id}`).then((fresh) => setState({ status: "ready", order: fresh })).catch(() => {});
    }
    setCancelling(false);
  }
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h1 className="text-2xl font-bold">Замовлення №{order.id}</h1>
        <span className="rounded-full bg-orange-100 px-3 py-1 text-sm font-medium text-orange-800">
          {ORDER_STATUS_LABELS[order.status]}
        </span>
      </div>
      {order.status === "awaiting_payment" && (
        <div className="flex items-center justify-between gap-4 rounded-lg bg-amber-50 p-4 text-sm">
          <span>
            {order.payment.status === "failed"
              ? "Попередню спробу оплати відхилено. Заклад отримає замовлення після оплати."
              : "Заклад отримає замовлення після оплати."}
          </span>
          <Link
            href={`/orders/${order.id}/pay`}
            className="shrink-0 rounded-md bg-orange-600 px-4 py-2 font-medium text-white hover:bg-orange-700"
          >
            Оплатити {formatMoney(order.total)}
          </Link>
        </div>
      )}
      <section className="space-y-1 rounded-lg border border-neutral-200 bg-white p-4 text-sm">
        <p>
          Заклад:{" "}
          <Link href={`/restaurants/${order.restaurant.id}`} className="text-orange-600 hover:underline">
            {order.restaurant.name}
          </Link>
        </p>
        <p>
          {DELIVERY_LABELS[order.delivery_type]}
          {order.address_text && ` · ${order.address_text}`}
        </p>
        <p>Оплата: {PAYMENT_LABELS[order.payment.method]}</p>
        <p>Орієнтовний час: ~{order.eta_minutes} хв</p>
      </section>
      {order.status === "delivering" && <DeliveryTracking key={order.status} orderId={order.id} />}
      {order.history.length > 0 && (
        <section className="rounded-lg border border-neutral-200 bg-white p-4 text-sm">
          <h2 className="mb-2 font-semibold">Хід замовлення</h2>
          <ol className="space-y-1">
            {order.history.map((step, index) => (
              <li key={index} className="flex justify-between">
                <span className={index === order.history.length - 1 ? "font-medium" : "text-neutral-600"}>
                  {ORDER_STATUS_LABELS[step.status]}
                </span>
                <span className="text-neutral-500">{formatTime(step.created_at)}</span>
              </li>
            ))}
          </ol>
        </section>
      )}
      <section className="space-y-3 rounded-lg border border-neutral-200 bg-white p-4">
        <ul className="space-y-1 text-sm">
          {order.items.map((item) => (
            <li key={item.dish_id} className="flex justify-between">
              <span>
                {item.name} × {item.quantity}
              </span>
              <span>{formatMoney(Number(item.unit_price) * item.quantity)}</span>
            </li>
          ))}
        </ul>
        <PriceLines lines={order.lines} total={order.total} />
      </section>
      {order.status === "cancelled" && order.payment.status === "refunded" && (
        <p className="rounded-md bg-neutral-100 p-3 text-sm text-neutral-700">Оплату повернено на картку.</p>
      )}
      {cancelError && (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
          {cancelError}
        </p>
      )}
      {order.status === "completed" &&
        (order.review ? (
          <p className="rounded-lg border border-neutral-200 bg-white p-4 text-sm">
            Ваш відгук: <span className="text-amber-500">{"★".repeat(order.review.rating)}</span>
            {order.review.text && <span className="text-neutral-700"> · {order.review.text}</span>}
          </p>
        ) : (
          <ReviewForm orderId={order.id} onSaved={(saved) => setState({ status: "ready", order: saved })} />
        ))}
      {(order.status === "completed" || order.status === "cancelled") && <RepeatButton orderId={order.id} />}
      {CANCELLABLE.includes(order.status) && (
        <button
          onClick={() => void cancel()}
          disabled={cancelling}
          className="rounded-md border border-red-300 px-4 py-2 text-sm text-red-700 hover:bg-red-50 disabled:opacity-60"
        >
          {cancelling ? "Зачекайте…" : "Скасувати замовлення"}
        </button>
      )}
    </div>
  );
}

export default function OrderPage() {
  return (
    <RequireRole role="client">
      <main className="mx-auto max-w-2xl p-6">
        <OrderDetails />
      </main>
    </RequireRole>
  );
}
