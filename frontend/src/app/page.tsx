"use client";

import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { CatalogFilters, FILTER_KEYS } from "@/components/CatalogFilters";
import { RestaurantCard } from "@/components/RestaurantCard";
import { api } from "@/lib/api";
import type { Cuisine, Restaurant } from "@/lib/types";

type State = { status: "loading" } | { status: "error" } | { status: "ready"; items: Restaurant[] };

function Catalog() {
  const params = useSearchParams();
  const [cuisines, setCuisines] = useState<Cuisine[]>([]);
  const [state, setState] = useState<State>({ status: "loading" });

  const query = new URLSearchParams();
  for (const key of FILTER_KEYS) {
    const value = params.get(key);
    if (value) query.set(key, value);
  }
  const queryString = query.toString();

  useEffect(() => {
    api<Cuisine[]>("/cuisines").then(setCuisines).catch(() => setCuisines([]));
  }, []);

  useEffect(() => {
    let cancelled = false;
    setState({ status: "loading" });
    api<Restaurant[]>(`/restaurants${queryString ? `?${queryString}` : ""}`)
      .then((items) => !cancelled && setState({ status: "ready", items }))
      .catch(() => !cancelled && setState({ status: "error" }));
    return () => {
      cancelled = true;
    };
  }, [queryString]);

  return (
    <div className="space-y-6">
      <CatalogFilters cuisines={cuisines} />
      {state.status === "loading" && <p className="text-neutral-500">Завантаження закладів…</p>}
      {state.status === "error" && (
        <p role="alert" className="text-red-600">
          Не вдалося завантажити заклади. Оновіть сторінку.
        </p>
      )}
      {state.status === "ready" && state.items.length === 0 && (
        <p className="text-neutral-600">Нічого не знайдено. Спробуйте змінити фільтри.</p>
      )}
      {state.status === "ready" && state.items.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {state.items.map((restaurant) => (
            <RestaurantCard key={restaurant.id} restaurant={restaurant} />
          ))}
        </div>
      )}
    </div>
  );
}

export default function Home() {
  return (
    <main className="mx-auto max-w-5xl space-y-6 p-6">
      <h1 className="text-3xl font-bold">Заклади</h1>
      <Suspense fallback={<p className="text-neutral-500">Завантаження…</p>}>
        <Catalog />
      </Suspense>
    </main>
  );
}
