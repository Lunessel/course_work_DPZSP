"use client";

import { useState } from "react";
import { FormError } from "@/components/forms";
import { api, ApiError } from "@/lib/api";
import type { Order } from "@/lib/types";

/** Star rating and an optional comment for a completed order. */
export function ReviewForm({ orderId, onSaved }: { orderId: number; onSaved: (order: Order) => void }) {
  const [rating, setRating] = useState(0);
  const [hover, setHover] = useState(0);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (rating === 0) return setError("Оберіть оцінку від 1 до 5.");
    setBusy(true);
    setError(null);
    try {
      onSaved(await api<Order>(`/orders/${orderId}/review`, { method: "POST", body: JSON.stringify({ rating, text }) }));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Немає зв'язку з сервером.");
      setBusy(false);
    }
  }

  const shown = hover || rating;
  return (
    <form onSubmit={submit} className="space-y-3 rounded-lg border border-neutral-200 bg-white p-4 text-sm">
      <h2 className="font-semibold">Як вам замовлення?</h2>
      <div className="flex gap-1" onMouseLeave={() => setHover(0)} role="radiogroup" aria-label="Оцінка">
        {[1, 2, 3, 4, 5].map((n) => (
          <button
            key={n}
            type="button"
            role="radio"
            aria-checked={rating === n}
            aria-label={`${n} з 5`}
            onMouseEnter={() => setHover(n)}
            onClick={() => setRating(n)}
            className={`text-2xl leading-none ${n <= shown ? "text-amber-400" : "text-neutral-300"}`}
          >
            ★
          </button>
        ))}
      </div>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        maxLength={1000}
        rows={3}
        placeholder="Коментар (необов’язково)"
        className="w-full rounded-md border border-neutral-300 px-3 py-2 outline-none focus:border-orange-500"
      />
      <FormError message={error} />
      <button
        type="submit"
        disabled={busy}
        className="rounded-md bg-orange-600 px-4 py-2 font-medium text-white hover:bg-orange-700 disabled:opacity-60"
      >
        {busy ? "Зачекайте…" : "Надіслати відгук"}
      </button>
    </form>
  );
}
