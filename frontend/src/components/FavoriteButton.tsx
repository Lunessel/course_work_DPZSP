"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

/** Heart toggle for clients; hidden for guests and other roles. */
export function FavoriteButton({ restaurantId, initial }: { restaurantId: number; initial: boolean }) {
  const { user } = useAuth();
  const [favorite, setFavorite] = useState(initial);
  const [busy, setBusy] = useState(false);
  if (user?.role !== "client") return null;

  async function toggle() {
    setBusy(true);
    const next = !favorite;
    setFavorite(next); // optimistic; rolled back if the request fails
    try {
      await api(`/me/favorites/${restaurantId}`, { method: next ? "PUT" : "DELETE" });
    } catch {
      setFavorite(!next);
    }
    setBusy(false);
  }

  return (
    <button
      onClick={() => void toggle()}
      disabled={busy}
      aria-pressed={favorite}
      className={`rounded-full border px-3 py-1 text-sm transition ${
        favorite ? "border-rose-200 bg-rose-50 text-rose-600" : "border-neutral-300 text-neutral-600 hover:bg-neutral-50"
      }`}
    >
      {favorite ? "♥ В улюблених" : "♡ До улюблених"}
    </button>
  );
}
