"use client";

import { useState } from "react";
import { useAuth } from "@/lib/auth";
import { useCart } from "@/lib/cart";
import type { Dish, Restaurant } from "@/lib/types";

/** "Add" button. Staff accounts do not order, so they do not see it. */
export function AddToCart({ restaurant, dish }: { restaurant: Restaurant; dish: Dish }) {
  const { user } = useAuth();
  const { cart, add, replaceWith } = useCart();
  const [conflict, setConflict] = useState(false);

  if (!dish.is_available || (user && user.role !== "client")) return null;

  const target = { id: restaurant.id, name: restaurant.name };
  const line = { dishId: dish.id, name: dish.name, price: dish.price };
  const inCart = cart?.restaurantId === restaurant.id ? cart.lines.find((l) => l.dishId === dish.id) : undefined;

  if (conflict) {
    return (
      <div className="max-w-56 space-y-2 text-right text-xs">
        <p>У кошику страви з «{cart?.restaurantName}». Очистити кошик?</p>
        <div className="flex justify-end gap-2">
          <button onClick={() => setConflict(false)} className="rounded px-2 py-1 hover:bg-neutral-100">
            Ні
          </button>
          <button
            onClick={() => {
              replaceWith(target, line);
              setConflict(false);
            }}
            className="rounded bg-orange-600 px-2 py-1 text-white hover:bg-orange-700"
          >
            Так, додати
          </button>
        </div>
      </div>
    );
  }

  return (
    <button
      onClick={() => setConflict(!add(target, line))}
      className="rounded-md bg-orange-600 px-3 py-1 text-sm text-white hover:bg-orange-700"
    >
      {inCart ? `У кошику: ${inCart.quantity} · ще` : "У кошик"}
    </button>
  );
}
