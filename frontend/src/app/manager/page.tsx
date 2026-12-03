"use client";

import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { formatMoney, formatTime } from "@/lib/format";
import { useOrderUpdates } from "@/lib/realtime";
import { DELIVERY_LABELS, PAYMENT_LABELS, type ManagedRestaurant, type ManagerOrder, type OrderStatus } from "@/lib/types";

type Action = { path: string; label: string; primary?: boolean; confirm?: string };

/** Buttons follow the order's state; the server checks the same rules. */
function actionsFor(order: ManagerOrder): Action[] {
  switch (order.status) {
    case "new":
      return [
        { path: "accept", label: "Прийняти", primary: true },
        { path: "reject", label: "Відхилити", confirm: `Відхилити замовлення №${order.id}?` },
      ];
    case "accepted":
      return [{ path: "prepare", label: "Почати готувати", primary: true }];
    case "preparing":
      return [{ path: "ready", label: "Готово", primary: true }];
    case "ready":
      return order.delivery_type === "pickup" ? [{ path: "hand-over", label: "Видати клієнту", primary: true }] : [];
    default:
      return [];
  }
}

const COLUMNS: { title: string; statuses: OrderStatus[] }[] = [
  { title: "Нові", statuses: ["new"] },
  { title: "В роботі", statuses: ["accepted", "preparing"] },
  { title: "Готові", statuses: ["ready"] },
];

function OrderCard({ order, busy, onAction }: { order: ManagerOrder; busy: boolean; onAction: (a: Action) => void }) {
  return (
    <article className="space-y-3 rounded-lg border border-neutral-200 bg-white p-4 text-sm shadow-sm">
      <header className="flex items-baseline justify-between">
        <span className="font-semibold">№{order.id}</span>
        <span className="text-neutral-500">{formatTime(order.created_at)}</span>
      </header>
      {order.status === "preparing" && <p className="text-xs font-medium text-orange-700">Готується</p>}
      <ul className="space-y-0.5">
        {order.items.map((item) => (
          <li key={item.dish_id}>
            {item.name} × {item.quantity}
          </li>
        ))}
      </ul>
      <div className="space-y-0.5 text-neutral-600">
        <p>
          {order.client_name} · {order.client_phone}
        </p>
        <p>{DELIVERY_LABELS[order.delivery_type]}</p>
        <p>
          {formatMoney(order.total)} · {PAYMENT_LABELS[order.payment.method]}
        </p>
      </div>
      {order.status === "ready" && order.delivery_type !== "pickup" && (
        <p className="rounded bg-neutral-100 px-2 py-1 text-xs text-neutral-600">Чекає на кур’єра</p>
      )}
      <div className="flex gap-2">
        {actionsFor(order).map((action) => (
          <button
            key={action.path}
            disabled={busy}
            onClick={() => onAction(action)}
            className={
              action.primary
                ? "flex-1 rounded-md bg-orange-600 px-3 py-1.5 font-medium text-white hover:bg-orange-700 disabled:opacity-60"
                : "rounded-md border border-neutral-300 px-3 py-1.5 hover:bg-neutral-50 disabled:opacity-60"
            }
          >
            {action.label}
          </button>
        ))}
      </div>
    </article>
  );
}

export default function ManagerOrdersPage() {
  const [restaurant, setRestaurant] = useState<ManagedRestaurant | null>(null);
  const [orders, setOrders] = useState<ManagerOrder[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<number | null>(null);

  const load = useCallback(async () => {
    try {
      setOrders(await api<ManagerOrder[]>("/manager/orders"));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Не вдалося завантажити замовлення.");
    }
  }, []);

  useEffect(() => {
    api<ManagedRestaurant>("/manager/restaurant")
      .then((r) => {
        setRestaurant(r);
        void load();
      })
      .catch((e) => setError(e instanceof ApiError ? e.message : "Не вдалося завантажити заклад."));
  }, [load]);

  // Any pushed change (or a reconnect) may affect the queue: re-read it.
  useOrderUpdates(() => {
    if (restaurant) void load();
  });

  async function perform(order: ManagerOrder, action: Action) {
    if (action.confirm && !window.confirm(action.confirm)) return;
    setBusyId(order.id);
    setError(null);
    try {
      await api(`/manager/orders/${order.id}/${action.path}`, { method: "POST" });
    } catch (e) {
      // Someone else may have changed the order (e.g. the client cancelled it): show it and refresh.
      setError(e instanceof ApiError ? e.message : "Немає зв'язку з сервером.");
    }
    await load();
    setBusyId(null);
  }

  return (
    <main className="mx-auto max-w-5xl space-y-6 p-6">
      <div>
        <h1 className="text-2xl font-bold">Замовлення</h1>
        {restaurant && <p className="text-neutral-600">{restaurant.name}</p>}
      </div>
      {error && (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      )}
      {orders === null ? (
        !error && <p className="text-neutral-500">Завантаження…</p>
      ) : (
        <div className="grid gap-4 md:grid-cols-3">
          {COLUMNS.map((column) => {
            const items = orders.filter((o) => column.statuses.includes(o.status));
            return (
              <section key={column.title} className="space-y-3 rounded-lg bg-neutral-100 p-3">
                <h2 className="font-semibold">
                  {column.title} <span className="font-normal text-neutral-500">{items.length}</span>
                </h2>
                {items.length === 0 && <p className="text-sm text-neutral-500">Немає замовлень</p>}
                {items.map((order) => (
                  <OrderCard
                    key={order.id}
                    order={order}
                    busy={busyId === order.id}
                    onAction={(action) => void perform(order, action)}
                  />
                ))}
              </section>
            );
          })}
        </div>
      )}
    </main>
  );
}
