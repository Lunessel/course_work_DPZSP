"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { FormError, SubmitButton } from "@/components/forms";
import { RequireRole } from "@/components/RequireRole";
import { api, ApiError } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/format";
import type { Loyalty, Premium } from "@/lib/types";

const KIND_LABELS = { earn: "Нараховано", spend: "Списано", refund: "Повернено" } as const;

function percent(value: string): string {
  return `${Number(value)}%`;
}

function formatCard(value: string): string {
  return value
    .replace(/\D/g, "")
    .slice(0, 16)
    .replace(/(\d{4})(?=\d)/g, "$1 ");
}

function PremiumCard({ premium, onBought }: { premium: Premium; onBought: () => void }) {
  const [card, setCard] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);

  async function buy(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api<Premium>("/me/premium", { method: "POST", body: JSON.stringify({ card_number: card }) });
      setCard("");
      setOpen(false);
      onBought();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Немає зв'язку з сервером.");
    }
    setBusy(false);
  }

  if (!premium.enabled && !premium.active) return null;
  return (
    <section className="space-y-3 rounded-lg border border-amber-300 bg-gradient-to-br from-amber-50 to-white p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-lg font-semibold">Преміум-картка</h2>
        {premium.active && premium.expires_at && (
          <span className="rounded-full bg-amber-200 px-3 py-1 text-sm font-medium text-amber-900">
            Діє до {formatDate(premium.expires_at)}
          </span>
        )}
      </div>
      <p className="text-sm text-neutral-700">
        Стандартна доставка безкоштовна, а за експрес ви доплачуєте лише різницю. {formatMoney(premium.price)} за{" "}
        {premium.days} днів.
      </p>
      {premium.enabled &&
        (open ? (
          <form onSubmit={buy} className="space-y-3">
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
            <p className="text-xs text-neutral-500">
              Навчальна імітація оплати. Успіх: 4242 4242 4242 4242, відмова: 4000 0000 0000 0002.
            </p>
            <FormError message={error} />
            <SubmitButton busy={busy}>Сплатити {formatMoney(premium.price)}</SubmitButton>
          </form>
        ) : (
          <button
            onClick={() => setOpen(true)}
            className="rounded-md bg-orange-600 px-4 py-2 text-sm font-medium text-white hover:bg-orange-700"
          >
            {premium.active ? `Продовжити на ${premium.days} днів` : "Оформити преміум"}
          </button>
        ))}
    </section>
  );
}

function LoyaltyDetails() {
  const [loyalty, setLoyalty] = useState<Loyalty | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<Loyalty>("/me/loyalty")
      .then(setLoyalty)
      .catch((e) => setError(e instanceof ApiError ? e.message : "Не вдалося завантажити дані."));
  }, []);
  useEffect(load, [load]);

  if (error) return <p role="alert" className="text-red-600">{error}</p>;
  if (!loyalty) return <p className="text-neutral-500">Завантаження…</p>;

  const programmeOn = Number(loyalty.bonus_percent) > 0;
  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2">
        <section className="rounded-lg border border-neutral-200 bg-white p-5">
          <p className="text-sm text-neutral-500">Бонусний рахунок</p>
          <p className="text-3xl font-bold">{loyalty.balance}</p>
          {programmeOn && (
            <p className="mt-2 text-sm text-neutral-600">
              {percent(loyalty.bonus_percent)} від вартості страв повертається бонусами після завершення замовлення. 1 бонус =
              1 ₴, ними можна оплатити до {Math.round(Number(loyalty.bonus_max_share) * 100)}% вартості страв.
            </p>
          )}
        </section>
        <section className="rounded-lg border border-neutral-200 bg-white p-5">
          <p className="text-sm text-neutral-500">Знижка постійного клієнта</p>
          <p className="text-3xl font-bold">{percent(loyalty.discount_percent)}</p>
          <p className="mt-2 text-sm text-neutral-600">
            Завершених замовлень: {loyalty.completed_orders}.{" "}
            {loyalty.next_tier
              ? `Ще ${loyalty.next_tier.orders - loyalty.completed_orders} до знижки ${percent(loyalty.next_tier.percent)}.`
              : loyalty.tiers.length > 0 && "У вас найвищий рівень."}
          </p>
        </section>
      </div>

      <PremiumCard premium={loyalty.premium} onBought={load} />

      <section className="rounded-lg border border-neutral-200 bg-white p-5">
        <h2 className="mb-3 font-semibold">Історія бонусів</h2>
        {loyalty.transactions.length === 0 ? (
          <p className="text-sm text-neutral-500">Бонусів ще не було. Вони нараховуються після завершення замовлення.</p>
        ) : (
          <ul className="divide-y divide-neutral-100 text-sm">
            {loyalty.transactions.map((t, index) => (
              <li key={index} className="flex justify-between gap-3 py-2">
                <span>
                  {KIND_LABELS[t.kind]}
                  {t.order_id && (
                    <>
                      {" · "}
                      <Link href={`/orders/${t.order_id}`} className="text-orange-600 hover:underline">
                        замовлення №{t.order_id}
                      </Link>
                    </>
                  )}
                  <span className="ml-2 text-neutral-500">{formatDate(t.created_at)}</span>
                </span>
                <span className={t.amount > 0 ? "font-medium text-green-700" : "font-medium text-neutral-700"}>
                  {t.amount > 0 ? `+${t.amount}` : t.amount}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

export default function LoyaltyPage() {
  return (
    <RequireRole role="client">
      <main className="mx-auto max-w-3xl space-y-6 p-6">
        <h1 className="text-2xl font-bold">Бонуси й преміум</h1>
        <LoyaltyDetails />
      </main>
    </RequireRole>
  );
}
