"use client";

import { useCallback, useEffect, useState } from "react";
import { FormError, Notice, inputClass, secondaryButton } from "@/components/forms";
import { api, errorMessage } from "@/lib/api";
import { formatDate, formatMoney, formatTime } from "@/lib/format";
import { DELIVERY_LABELS, ORDER_STATUS_LABELS, type AdminOrder, type AdminUser, type OrderStatus } from "@/lib/types";

const STATUSES = Object.keys(ORDER_STATUS_LABELS) as OrderStatus[];
// Until the courier picks the food up, the order can go to someone else.
const REASSIGNABLE: OrderStatus[] = ["accepted", "preparing", "ready"];

function CourierCell({
  order,
  free,
  onAssign,
}: {
  order: AdminOrder;
  free: AdminUser[];
  onAssign: (courierId: number) => void;
}) {
  if (order.delivery_type === "pickup") return <span className="text-neutral-400">—</span>;
  const name = order.courier?.full_name ?? <span className="text-amber-700">чекає кур&apos;єра</span>;
  if (!REASSIGNABLE.includes(order.status)) return <span>{order.courier?.full_name ?? "—"}</span>;
  const options = free.filter((c) => c.id !== order.courier?.id);
  return (
    <div className="space-y-1">
      <div>{name}</div>
      {options.length > 0 && (
        <select
          value=""
          onChange={(e) => onAssign(Number(e.target.value))}
          aria-label={`Кур'єр для замовлення №${order.id}`}
          className="rounded-md border border-neutral-300 px-2 py-1 text-xs"
        >
          <option value="" disabled>
            {order.courier ? "Передати іншому…" : "Призначити…"}
          </option>
          {options.map((c) => (
            <option key={c.id} value={c.id}>
              {c.full_name}
            </option>
          ))}
        </select>
      )}
    </div>
  );
}

export default function AdminOrdersPage() {
  const [orders, setOrders] = useState<AdminOrder[] | null>(null);
  const [couriers, setCouriers] = useState<AdminUser[]>([]);
  const [status, setStatus] = useState<OrderStatus | "">("");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(() => {
    Promise.all([
      api<AdminOrder[]>(`/admin/orders${status ? `?status=${status}` : ""}`),
      api<AdminUser[]>("/admin/users?role=courier"),
    ])
      .then(([o, c]) => {
        setOrders(o);
        setCouriers(c);
      })
      .catch((e) => setError(errorMessage(e)));
  }, [status]);
  useEffect(load, [load]);

  const free = couriers.filter((c) => c.is_active && c.courier?.on_shift && !c.courier.active_order_id);

  async function assign(order: AdminOrder, courierId: number) {
    setError(null);
    setNotice(null);
    try {
      const updated = await api<AdminOrder>(`/admin/orders/${order.id}/courier`, {
        method: "PUT",
        body: JSON.stringify({ courier_id: courierId }),
      });
      setNotice(`Замовлення №${order.id} передано: ${updated.courier?.full_name}.`);
    } catch (e) {
      setError(errorMessage(e));
    }
    load();
  }

  return (
    <main className="mx-auto max-w-5xl space-y-4 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Замовлення</h1>
        <div className="flex gap-2">
          <select
            value={status}
            onChange={(e) => setStatus(e.target.value as OrderStatus | "")}
            aria-label="Статус"
            className={inputClass}
          >
            <option value="">Усі статуси</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {ORDER_STATUS_LABELS[s]}
              </option>
            ))}
          </select>
          <button onClick={load} className={secondaryButton}>
            Оновити
          </button>
        </div>
      </div>
      <p className="text-sm text-neutral-600">
        Вільних кур&apos;єрів на зміні: {free.length}. Передати замовлення можна, поки кур&apos;єр його не забрав.
      </p>
      <FormError message={error} />
      <Notice message={notice} />
      {orders === null ? (
        !error && <p className="text-neutral-500">Завантаження…</p>
      ) : orders.length === 0 ? (
        <p className="text-neutral-600">Замовлень немає.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full overflow-hidden rounded-lg bg-white text-sm shadow-sm">
            <thead className="bg-neutral-100 text-left text-neutral-600">
              <tr>
                <th className="px-4 py-2 font-medium">Замовлення</th>
                <th className="px-4 py-2 font-medium">Клієнт</th>
                <th className="px-4 py-2 font-medium">Статус</th>
                <th className="px-4 py-2 text-right font-medium">Сума</th>
                <th className="px-4 py-2 font-medium">Кур&apos;єр</th>
              </tr>
            </thead>
            <tbody>
              {orders.map((o) => (
                <tr key={o.id} className="border-t border-neutral-100 align-top">
                  <td className="px-4 py-2">
                    <div className="font-medium">
                      №{o.id} · {o.restaurant.name}
                    </div>
                    <div className="text-neutral-500">
                      {formatDate(o.created_at)}, {formatTime(o.created_at)} · {DELIVERY_LABELS[o.delivery_type]}
                    </div>
                  </td>
                  <td className="px-4 py-2">
                    <div>{o.client.full_name}</div>
                    <div className="text-neutral-500">{o.address_text ?? "самовивіз"}</div>
                  </td>
                  <td className="px-4 py-2">{ORDER_STATUS_LABELS[o.status]}</td>
                  <td className="px-4 py-2 text-right whitespace-nowrap">{formatMoney(o.total)}</td>
                  <td className="px-4 py-2">
                    <CourierCell order={o} free={free} onAssign={(id) => void assign(o, id)} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </main>
  );
}
