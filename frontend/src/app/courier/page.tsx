"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useState } from "react";
import type { LatLng } from "@/components/MapPicker";
import { api, ApiError } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import { useOrderUpdates } from "@/lib/realtime";
import { DELIVERY_LABELS, ORDER_STATUS_LABELS, type CourierOrder, type CourierState } from "@/lib/types";

const MapPicker = dynamic(() => import("@/components/MapPicker"), {
  ssr: false,
  loading: () => <div className="h-64 animate-pulse rounded-md bg-neutral-100" />,
});

const primary =
  "rounded-md bg-orange-600 px-4 py-2 font-medium text-white hover:bg-orange-700 disabled:cursor-not-allowed disabled:opacity-60";
const secondary = "rounded-md border border-neutral-300 px-4 py-2 hover:bg-neutral-50 disabled:opacity-60";

function message(error: unknown): string {
  return error instanceof ApiError ? error.message : "Немає зв'язку з сервером.";
}

function OrderCard({ order, busy, onAction }: { order: CourierOrder; busy: boolean; onAction: (path: string) => void }) {
  const cash = order.payment.method === "cash";
  return (
    <section className="space-y-4 rounded-lg border border-neutral-200 bg-white p-5">
      <div className="flex items-baseline justify-between">
        <h2 className="text-lg font-semibold">Замовлення №{order.id}</h2>
        <span className="rounded-full bg-orange-100 px-3 py-1 text-sm font-medium text-orange-800">
          {ORDER_STATUS_LABELS[order.status]}
        </span>
      </div>
      <div className="grid gap-4 text-sm sm:grid-cols-2">
        <div>
          <p className="text-neutral-500">Забрати в закладі</p>
          <p className="font-medium">{order.restaurant.name}</p>
          <p>{order.restaurant.address}</p>
        </div>
        <div>
          <p className="text-neutral-500">Доставити ({DELIVERY_LABELS[order.delivery_type].toLowerCase()})</p>
          <p className="font-medium">{order.client.name}</p>
          <p>{order.client.address}</p>
          <a href={`tel:${order.client_phone}`} className="text-orange-600 hover:underline">
            {order.client_phone}
          </a>
        </div>
      </div>
      <ul className="space-y-0.5 text-sm">
        {order.items.map((item) => (
          <li key={item.dish_id}>
            {item.name} × {item.quantity}
          </li>
        ))}
      </ul>
      <p className={`rounded-md p-3 text-sm ${cash ? "bg-amber-50" : "bg-neutral-100"}`}>
        {cash ? (
          <>
            Отримати готівкою: <span className="font-semibold">{formatMoney(order.total)}</span>
          </>
        ) : (
          "Оплачено онлайн, гроші брати не потрібно."
        )}
      </p>
      {order.status === "ready" && (
        <button disabled={busy} onClick={() => onAction("pick-up")} className={primary}>
          Забрав замовлення
        </button>
      )}
      {order.status === "delivering" && (
        <button disabled={busy} onClick={() => onAction("deliver")} className={primary}>
          Доставлено
        </button>
      )}
      {(order.status === "accepted" || order.status === "preparing") && (
        <p className="text-sm text-neutral-600">Заклад ще готує замовлення. Кнопка з’явиться, коли воно буде готове.</p>
      )}
    </section>
  );
}

export default function CourierPage() {
  const [state, setState] = useState<CourierState | null>(null);
  const [point, setPoint] = useState<LatLng | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    api<CourierState>("/courier/current")
      .then((loaded) => {
        setState(loaded);
        if (loaded.lat !== null && loaded.lng !== null) setPoint((p) => p ?? { lat: loaded.lat!, lng: loaded.lng! });
      })
      .catch((e) => setError(message(e)));
  }, []);

  useEffect(load, [load]);
  // A new assignment, a cancellation or "ready" from the restaurant arrives live.
  useOrderUpdates(() => load());

  async function run(request: () => Promise<CourierState>) {
    setBusy(true);
    setError(null);
    try {
      setState(await request());
    } catch (e) {
      setError(message(e));
      load();
    }
    setBusy(false);
  }

  const setShift = (on_shift: boolean) =>
    run(() => api<CourierState>("/courier/shift", { method: "PUT", body: JSON.stringify({ on_shift, ...point }) }));

  const act = (path: string) =>
    run(() => api<CourierState>(`/courier/orders/${state!.order!.id}/${path}`, { method: "POST" }));

  return (
    <main className="mx-auto max-w-3xl space-y-6 p-6">
      <h1 className="text-2xl font-bold">Кабінет кур’єра</h1>
      {error && (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      )}
      {!state ? (
        !error && <p className="text-neutral-500">Завантаження…</p>
      ) : state.on_shift ? (
        <>
          <section className="flex flex-wrap items-center justify-between gap-3 rounded-lg bg-green-50 p-4 text-sm">
            <span>
              <span className="font-medium text-green-800">Ви на зміні.</span> Доставок за зміну: {state.deliveries_in_shift}
            </span>
            <button
              disabled={busy || state.order !== null}
              title={state.order ? "Спершу завершіть поточну доставку" : undefined}
              onClick={() => void setShift(false)}
              className={secondary}
            >
              Завершити зміну
            </button>
          </section>
          {state.order ? (
            <OrderCard order={state.order} busy={busy} onAction={(path) => void act(path)} />
          ) : (
            <p className="rounded-lg border border-dashed border-neutral-300 p-6 text-center text-neutral-600">
              Нових замовлень поки немає. Щойно заклад прийме замовлення, його буде призначено вам автоматично.
            </p>
          )}
        </>
      ) : (
        <section className="space-y-3 rounded-lg border border-neutral-200 bg-white p-5">
          <h2 className="font-semibold">Почати зміну</h2>
          <p className="text-sm text-neutral-600">
            Позначте на карті, де ви зараз. Замовлення призначаються автоматично за налаштуванням адміністратора:
            найближчому кур’єру або тому, хто має найменше доставок за зміну.
          </p>
          <MapPicker value={point} onPick={setPoint} />
          <button disabled={busy || !point} onClick={() => void setShift(true)} className={primary}>
            Почати зміну
          </button>
        </section>
      )}
    </main>
  );
}
