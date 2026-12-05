"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { RestaurantCard } from "@/components/RestaurantCard";
import { api } from "@/lib/api";
import type { Restaurant } from "@/lib/types";

export default function FavoritesPage() {
  const [restaurants, setRestaurants] = useState<Restaurant[] | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api<Restaurant[]>("/me/favorites")
      .then(setRestaurants)
      .catch(() => setError(true));
  }, []);

  return (
    <main className="mx-auto max-w-5xl space-y-4 p-6">
      <h1 className="text-2xl font-bold">Улюблені заклади</h1>
      {error && (
        <p role="alert" className="text-red-600">
          Не вдалося завантажити список.
        </p>
      )}
      {restaurants === null ? (
        !error && <p className="text-neutral-500">Завантаження…</p>
      ) : restaurants.length === 0 ? (
        <p className="text-neutral-600">
          Тут поки порожньо. Натисніть «♡ До улюблених» на сторінці{" "}
          <Link href="/" className="text-orange-600 hover:underline">
            закладу
          </Link>
          .
        </p>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {restaurants.map((r) => (
            <RestaurantCard key={r.id} restaurant={r} />
          ))}
        </div>
      )}
    </main>
  );
}
