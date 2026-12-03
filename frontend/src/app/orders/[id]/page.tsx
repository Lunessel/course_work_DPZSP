"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { PriceLines } from "@/components/PriceLines";
import { RequireRole } from "@/components/RequireRole";
import { api, ApiError } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import { DELIVERY_LABELS, ORDER_STATUS_LABELS, PAYMENT_LABELS, type Order } from "@/lib/types";

type State = { status: "loading" } | { status: "missing" } | { status: "error" } | { status: "ready"; order: Order };

function OrderDetails() {
  const { id } = useParams<{ id: string }>();
  const [state, setState] = useState<State>({ status: "loading" });

  useEffect(() => {
    api<Order>(`/orders/${id}`)
      .then((order) => setState({ status: "ready", order }))
      .catch((e) => setState({ status: e instanceof ApiError && e.status === 404 ? "missing" : "error" }));
  }, [id]);

  if (state.status === "loading") return <p className="text-neutral-500">Завантаження…</p>;
  if (state.status !== "ready") {
    return (
      <p role="alert" className="text-red-600">
        {state.status === "missing" ? "Замовлення не знайдено." : "Не вдалося завантажити замовлення."}
      </p>
    );
  }

  const { order } = state;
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
