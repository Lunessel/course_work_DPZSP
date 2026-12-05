"use client";

import dynamic from "next/dynamic";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Tracking } from "@/lib/types";

const TrackingMap = dynamic(() => import("@/components/TrackingMap"), {
  ssr: false,
  loading: () => <div className="h-72 animate-pulse rounded-md bg-neutral-100" />,
});

const POLL_MS = 3_000;

function etaText(seconds: number): string {
  if (seconds < 60) return "менше ніж за хвилину";
  return `приблизно за ${Math.round(seconds / 60)} хв`;
}

/** Live courier position while the order is on the way; polls the server every 3 seconds. */
export function DeliveryTracking({ orderId }: { orderId: number }) {
  const [tracking, setTracking] = useState<Tracking | null>(null);

  useEffect(() => {
    let stopped = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const poll = () => {
      api<Tracking>(`/orders/${orderId}/tracking`)
        .then((t) => {
          if (stopped) return;
          setTracking(t);
          if (t.status === "delivering") timer = setTimeout(poll, POLL_MS);
        })
        .catch(() => {
          if (!stopped) timer = setTimeout(poll, POLL_MS * 2);
        });
    };
    poll();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [orderId]);

  if (!tracking?.route) return null;
  const arrived = tracking.progress === 1;

  return (
    <section className="space-y-3 rounded-lg border border-neutral-200 bg-white p-4 text-sm">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-semibold">
          {arrived ? "Кур’єр на місці" : `Кур’єр прибуде ${etaText(tracking.eta_seconds ?? 0)}`}
        </h2>
        {tracking.approximate && (
          <span className="rounded bg-neutral-100 px-2 py-0.5 text-xs text-neutral-600" title="Сервіс маршрутів недоступний">
            Орієнтовний маршрут
          </span>
        )}
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-neutral-100">
        <div className="h-full bg-orange-500 transition-all duration-1000" style={{ width: `${Math.round((tracking.progress ?? 0) * 100)}%` }} />
      </div>
      <TrackingMap tracking={tracking} />
    </section>
  );
}
