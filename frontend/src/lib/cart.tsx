"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

export interface CartLine {
  dishId: number;
  name: string;
  price: string; // shown to the user only; the server always recalculates prices
  quantity: number;
}

export interface Cart {
  restaurantId: number;
  restaurantName: string;
  lines: CartLine[];
}

export const MAX_QUANTITY = 50;
const STORAGE_KEY = "cart";

interface CartState {
  cart: Cart | null;
  count: number;
  /** Returns false when the cart holds dishes from another restaurant. */
  add: (restaurant: { id: number; name: string }, dish: Omit<CartLine, "quantity">) => boolean;
  setQuantity: (dishId: number, quantity: number) => void;
  replaceWith: (restaurant: { id: number; name: string }, dish: Omit<CartLine, "quantity">) => void;
  clear: () => void;
}

const CartContext = createContext<CartState | null>(null);

function load(): Cart | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as Cart) : null;
  } catch {
    return null;
  }
}

export function CartProvider({ children }: { children: React.ReactNode }) {
  const [cart, setCart] = useState<Cart | null>(null);

  useEffect(() => setCart(load()), []);

  const save = useCallback((next: Cart | null) => {
    const value = next && next.lines.length > 0 ? next : null;
    setCart(value);
    if (value) localStorage.setItem(STORAGE_KEY, JSON.stringify(value));
    else localStorage.removeItem(STORAGE_KEY);
  }, []);

  const add = useCallback<CartState["add"]>(
    (restaurant, dish) => {
      if (cart && cart.restaurantId !== restaurant.id) return false;
      const lines = cart?.lines ?? [];
      const existing = lines.find((l) => l.dishId === dish.dishId);
      const next = existing
        ? lines.map((l) =>
            l.dishId === dish.dishId ? { ...l, quantity: Math.min(l.quantity + 1, MAX_QUANTITY) } : l,
          )
        : [...lines, { ...dish, quantity: 1 }];
      save({ restaurantId: restaurant.id, restaurantName: restaurant.name, lines: next });
      return true;
    },
    [cart, save],
  );

  const replaceWith = useCallback<CartState["replaceWith"]>(
    (restaurant, dish) =>
      save({ restaurantId: restaurant.id, restaurantName: restaurant.name, lines: [{ ...dish, quantity: 1 }] }),
    [save],
  );

  const setQuantity = useCallback(
    (dishId: number, quantity: number) => {
      if (!cart) return;
      const clamped = Math.min(Math.max(quantity, 0), MAX_QUANTITY);
      const lines = cart.lines
        .map((l) => (l.dishId === dishId ? { ...l, quantity: clamped } : l))
        .filter((l) => l.quantity > 0);
      save({ ...cart, lines });
    },
    [cart, save],
  );

  const clear = useCallback(() => save(null), [save]);

  const value = useMemo(
    () => ({
      cart,
      count: cart?.lines.reduce((sum, l) => sum + l.quantity, 0) ?? 0,
      add,
      setQuantity,
      replaceWith,
      clear,
    }),
    [cart, add, setQuantity, replaceWith, clear],
  );
  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}

export function useCart(): CartState {
  const context = useContext(CartContext);
  if (!context) throw new Error("useCart must be used inside CartProvider");
  return context;
}
