"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { FormError, SubmitButton } from "@/components/forms";
import { RequireRole } from "@/components/RequireRole";
import { api, ApiError } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import type { Order } from "@/lib/types";

/** Groups digits by four while typing: 4242424242424242 -> 4242 4242 4242 4242. */
function formatCard(value: string): string {
  return value
    .replace(/\D/g, "")
    .slice(0, 16)
    .replace(/(\d{4})(?=\d)/g, "$1 ");
}

function PaymentForm() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [order, setOrder] = useState<Order | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [card, setCard] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<Order>(`/orders/${id}`)
      .then((loaded) => {
        if (loaded.status !== "awaiting_payment") router.replace(`/orders/${id}`);
        else setOrder(loaded);
      })
      .catch((e) => setLoadError(e instanceof ApiError && e.status === 404 ? "Замовлення не знайдено." : "Не вдалося завантажити замовлення."));
  }, [id, router]);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api<Order>(`/orders/${id}/pay`, { method: "POST", body: JSON.stringify({ card_number: card }) });
      setCard(""); // the card number is not kept in the page after use
      router.push(`/orders/${id}`);
    } catch (e) {
      if (e instanceof ApiError && e.code === "not_payable") return router.replace(`/orders/${id}`);
      setError(e instanceof ApiError ? e.message : "Немає зв'язку з сервером. Спробуйте ще раз.");
      setBusy(false);
    }
  }

  if (loadError) return <p role="alert" className="text-red-600">{loadError}</p>;
  if (!order) return <p className="text-neutral-500">Завантаження…</p>;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Оплата замовлення №{order.id}</h1>
      <p>
        До сплати: <span className="text-xl font-semibold">{formatMoney(order.total)}</span>
      </p>
      <form onSubmit={handleSubmit} className="space-y-4 rounded-lg border border-neutral-200 bg-white p-5">
        <label className="block space-y-1 text-sm">
          <span className="font-medium">Номер картки</span>
          <input
            value={card}
            onChange={(e) => setCard(formatCard(e.target.value))}
            inputMode="numeric"
            autoComplete="off"
            placeholder="0000 0000 0000 0000"
            required
            className="w-full rounded-md border border-neutral-300 px-3 py-2 font-mono tracking-wider outline-none focus:border-orange-500"
          />
        </label>
        <FormError message={error} />
        <SubmitButton busy={busy}>Сплатити {formatMoney(order.total)}</SubmitButton>
      </form>
      <div className="space-y-1 rounded-md bg-neutral-100 p-4 text-sm text-neutral-600">
        <p className="font-medium text-neutral-800">Це навчальна імітація оплати: гроші не списуються.</p>
        <p>
          Успішна оплата: <code>4242 4242 4242 4242</code> (або будь-які інші 16 цифр)
        </p>
        <p>
          Відмова банку: <code>4000 0000 0000 0002</code>
        </p>
      </div>
      <Link href={`/orders/${order.id}`} className="text-sm text-orange-600 hover:underline">
        Повернутися до замовлення
      </Link>
    </div>
  );
}

export default function PayPage() {
  return (
    <RequireRole role="client">
      <main className="mx-auto max-w-md p-6">
        <PaymentForm />
      </main>
    </RequireRole>
  );
}
