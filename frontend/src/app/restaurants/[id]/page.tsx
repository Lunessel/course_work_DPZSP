"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { AddToCart } from "@/components/AddToCart";
import { DishCard } from "@/components/DishCard";
import { FavoriteButton } from "@/components/FavoriteButton";
import { Rating } from "@/components/Rating";
import { RestaurantCover } from "@/components/RestaurantCard";
import { api, ApiError } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { Dish, Restaurant, Review } from "@/lib/types";

interface Data {
  restaurant: Restaurant;
  menu: Dish[];
  reviews: Review[];
}

type State = { status: "loading" } | { status: "missing" } | { status: "error" } | { status: "ready"; data: Data };

function groupByCategory(dishes: Dish[]): [string, Dish[]][] {
  const groups = new Map<string, Dish[]>();
  for (const dish of dishes) groups.set(dish.category, [...(groups.get(dish.category) ?? []), dish]);
  return [...groups];
}

export default function RestaurantPage() {
  const { id } = useParams<{ id: string }>();
  const [state, setState] = useState<State>({ status: "loading" });

  useEffect(() => {
    Promise.all([
      api<Restaurant>(`/restaurants/${id}`),
      api<Dish[]>(`/restaurants/${id}/menu`),
      api<Review[]>(`/restaurants/${id}/reviews`),
    ])
      .then(([restaurant, menu, reviews]) => setState({ status: "ready", data: { restaurant, menu, reviews } }))
      .catch((error) =>
        setState({ status: error instanceof ApiError && error.status === 404 ? "missing" : "error" }),
      );
  }, [id]);

  if (state.status === "loading") return <main className="mx-auto max-w-5xl p-6 text-neutral-500">Завантаження…</main>;
  if (state.status !== "ready") {
    return (
      <main className="mx-auto max-w-5xl space-y-2 p-6">
        <p role="alert" className="text-red-600">
          {state.status === "missing" ? "Заклад не знайдено." : "Не вдалося завантажити заклад. Оновіть сторінку."}
        </p>
        <Link href="/" className="text-orange-600 hover:underline">
          До каталогу
        </Link>
      </main>
    );
  }

  const { restaurant, menu, reviews } = state.data;
  return (
    <main className="mx-auto max-w-5xl space-y-8 p-6">
      <Link href="/" className="text-sm text-orange-600 hover:underline">
        ← Усі заклади
      </Link>
      <section className="overflow-hidden rounded-lg border border-neutral-200 bg-white sm:flex">
        <RestaurantCover restaurant={restaurant} className="h-32 sm:h-auto sm:w-48" />
        <div className="space-y-2 p-5">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-2xl font-bold">{restaurant.name}</h1>
            <FavoriteButton restaurantId={restaurant.id} initial={restaurant.is_favorite} />
          </div>
          <p className="text-neutral-600">{restaurant.description}</p>
          <p className="text-sm text-neutral-500">
            {restaurant.cuisine.name} кухня · {restaurant.address}
          </p>
          <div className="flex flex-wrap gap-4 text-sm">
            <Rating value={restaurant.rating} count={restaurant.reviews_count} />
            <span>Доставка ~{restaurant.delivery_minutes} хв</span>
          </div>
        </div>
      </section>

      <section className="space-y-6">
        <h2 className="text-xl font-semibold">Меню</h2>
        {menu.length === 0 && <p className="text-neutral-600">Меню поки порожнє.</p>}
        {groupByCategory(menu).map(([category, dishes]) => (
          <div key={category} className="space-y-3">
            <h3 className="font-medium text-neutral-500">{category}</h3>
            <div className="grid gap-3 sm:grid-cols-2">
              {dishes.map((dish) => (
                <DishCard key={dish.id} dish={dish} action={<AddToCart restaurant={restaurant} dish={dish} />} />
              ))}
            </div>
          </div>
        ))}
      </section>

      <section className="space-y-3">
        <h2 className="text-xl font-semibold">Відгуки</h2>
        {reviews.length === 0 && <p className="text-neutral-600">Відгуків ще немає.</p>}
        {reviews.map((review, index) => (
          <article key={index} className="space-y-1 rounded-lg border border-neutral-200 bg-white p-4">
            <p className="flex justify-between text-sm">
              <span className="font-medium">{review.author}</span>
              <span className="text-neutral-500">{formatDate(review.created_at)}</span>
            </p>
            <p className="text-amber-500" aria-label={`Оцінка ${review.rating} з 5`}>
              {"★".repeat(review.rating)}
              <span className="text-neutral-300">{"★".repeat(5 - review.rating)}</span>
            </p>
            {review.text && <p className="text-neutral-700">{review.text}</p>}
          </article>
        ))}
      </section>
    </main>
  );
}
