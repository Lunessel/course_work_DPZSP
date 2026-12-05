"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { FormError } from "@/components/forms";
import { NewAddressForm } from "@/components/NewAddressForm";
import { PriceLines } from "@/components/PriceLines";
import { RequireRole } from "@/components/RequireRole";
import { api, ApiError } from "@/lib/api";
import { useCart } from "@/lib/cart";
import { formatMoney } from "@/lib/format";
import {
  DELIVERY_LABELS,
  PAYMENT_LABELS,
  type Address,
  type DeliveryType,
  type Order,
  type PaymentMethod,
  type Quote,
} from "@/lib/types";

function describe(error: unknown): string {
  if (!(error instanceof ApiError)) return "Немає зв'язку з сервером. Спробуйте ще раз.";
  if (error.code === "dishes_unavailable") {
    const dishes = (error.details.dishes as { name: string }[] | undefined) ?? [];
    return `Зараз недоступні: ${dishes.map((d) => d.name).join(", ")}. Приберіть їх із кошика.`;
  }
  return error.message;
}

function Checkout() {
  const router = useRouter();
  const { cart, clear } = useCart();
  const [delivery, setDelivery] = useState<DeliveryType>("standard");
  const [payment, setPayment] = useState<PaymentMethod>("cash");
  const [addresses, setAddresses] = useState<Address[] | null>(null);
  const [addressId, setAddressId] = useState<number | null>(null);
  const [addingAddress, setAddingAddress] = useState(false);
  const [quote, setQuote] = useState<Quote | null>(null);
  const [bonusBalance, setBonusBalance] = useState(0);
  const [useBonus, setUseBonus] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // One key per attempt: a retry after a lost response cannot create a second order.
  const attemptKey = useRef<string | null>(null);

  useEffect(() => {
    api<Address[]>("/me/addresses")
      .then((list) => {
        setAddresses(list);
        setAddressId(list[0]?.id ?? null);
        setAddingAddress(list.length === 0);
      })
      .catch(() => setAddresses([]));
    api<{ balance: number }>("/me/loyalty")
      .then((loyalty) => setBonusBalance(loyalty.balance))
      .catch(() => setBonusBalance(0));
  }, []);

  const body = useMemo(() => {
    if (!cart) return null;
    return {
      restaurant_id: cart.restaurantId,
      items: cart.lines.map((l) => ({ dish_id: l.dishId, quantity: l.quantity })),
      delivery_type: delivery,
      address_id: delivery === "pickup" ? null : addressId,
      // The server caps this at the allowed share of the food price.
      bonus_points: useBonus ? bonusBalance : 0,
    };
  }, [cart, delivery, addressId, useBonus, bonusBalance]);

  useEffect(() => {
    attemptKey.current = null; // the order changed, so this is a new attempt
  }, [body, payment]);

  useEffect(() => {
    if (!body) return;
    if (body.delivery_type !== "pickup" && body.address_id === null) {
      setQuote(null);
      return;
    }
    let cancelled = false;
    setError(null);
    api<Quote>("/orders/quote", { method: "POST", body: JSON.stringify(body) })
      .then((q) => !cancelled && setQuote(q))
      .catch((e) => {
        if (cancelled) return;
        setQuote(null);
        setError(describe(e));
      });
    return () => {
      cancelled = true;
    };
  }, [body]);

  const onAddressCreated = useCallback((address: Address) => {
    setAddresses((list) => [...(list ?? []), address]);
    setAddressId(address.id);
    setAddingAddress(false);
  }, []);

  async function placeOrder() {
    if (!body) return;
    attemptKey.current ??= crypto.randomUUID();
    setBusy(true);
    setError(null);
    try {
      const order = await api<Order>("/orders", {
        method: "POST",
        headers: { "Idempotency-Key": attemptKey.current },
        body: JSON.stringify({ ...body, payment_method: payment }),
      });
      clear();
      router.push(order.status === "awaiting_payment" ? `/orders/${order.id}/pay` : `/orders/${order.id}`);
    } catch (e) {
      setError(describe(e));
      setBusy(false);
    }
  }

  if (!cart) {
    return (
      <p className="text-neutral-600">
        Кошик порожній.{" "}
        <Link href="/" className="text-orange-600 hover:underline">
          Обрати заклад
        </Link>
      </p>
    );
  }

  const needsAddress = delivery !== "pickup";
  return (
    <div className="grid gap-6 md:grid-cols-[1fr_18rem]">
      <div className="space-y-6">
        <fieldset className="space-y-2">
          <legend className="mb-2 font-semibold">Доставка</legend>
          {(Object.keys(DELIVERY_LABELS) as DeliveryType[]).map((kind) => (
            <label key={kind} className="flex items-center gap-2">
              <input type="radio" name="delivery" checked={delivery === kind} onChange={() => setDelivery(kind)} />
              {DELIVERY_LABELS[kind]}
            </label>
          ))}
        </fieldset>

        {needsAddress && (
          <fieldset className="space-y-2">
            <legend className="mb-2 font-semibold">Адреса</legend>
            {addresses === null && <p className="text-sm text-neutral-500">Завантаження адрес…</p>}
            {addresses?.map((address) => (
              <label key={address.id} className="flex items-center gap-2">
                <input
                  type="radio"
                  name="address"
                  checked={addressId === address.id}
                  onChange={() => setAddressId(address.id)}
                />
                <span>
                  <span className="font-medium">{address.label}</span> · {address.text}
                </span>
              </label>
            ))}
            {addingAddress ? (
              <NewAddressForm onCreated={onAddressCreated} />
            ) : (
              <button type="button" onClick={() => setAddingAddress(true)} className="text-sm text-orange-600 hover:underline">
                + Нова адреса
              </button>
            )}
          </fieldset>
        )}

        {bonusBalance > 0 && (
          <fieldset className="space-y-1">
            <legend className="mb-2 font-semibold">Бонуси</legend>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={useBonus} onChange={(e) => setUseBonus(e.target.checked)} />
              Списати бонуси (на рахунку {bonusBalance})
            </label>
            {useBonus && quote && (
              <p className="text-sm text-neutral-600">
                Буде списано {quote.bonus_spent}: бонусами можна оплатити частину вартості страв.
              </p>
            )}
          </fieldset>
        )}

        <fieldset className="space-y-2">
          <legend className="mb-2 font-semibold">Оплата</legend>
          {(Object.keys(PAYMENT_LABELS) as PaymentMethod[]).map((method) => (
            <label key={method} className="flex items-center gap-2">
              <input type="radio" name="payment" checked={payment === method} onChange={() => setPayment(method)} />
              {PAYMENT_LABELS[method]}
            </label>
          ))}
        </fieldset>
      </div>

      <aside className="h-fit space-y-4 rounded-lg border border-neutral-200 bg-white p-4">
        <h2 className="font-semibold">{cart.restaurantName}</h2>
        <ul className="space-y-1 text-sm">
          {(quote?.items ?? []).map((item) => (
            <li key={item.dish_id} className="flex justify-between gap-2">
              <span>
                {item.name} × {item.quantity}
              </span>
              <span>{formatMoney(item.line_total)}</span>
            </li>
          ))}
        </ul>
        {quote ? (
          <>
            <PriceLines lines={quote.lines} total={quote.total} />
            <p className="text-sm text-neutral-600">Орієнтовно ~{quote.eta_minutes} хв</p>
          </>
        ) : (
          !error && (
            <p className="text-sm text-neutral-500">
              {needsAddress && addressId === null ? "Оберіть адресу, щоб побачити вартість." : "Рахуємо…"}
            </p>
          )
        )}
        <FormError message={error} />
        <button
          onClick={placeOrder}
          disabled={!quote || busy}
          className="w-full rounded-md bg-orange-600 py-2 font-medium text-white hover:bg-orange-700 disabled:opacity-50"
        >
          {busy ? "Оформлюємо…" : "Підтвердити замовлення"}
        </button>
      </aside>
    </div>
  );
}

export default function CheckoutPage() {
  return (
    <RequireRole role="client">
      <main className="mx-auto max-w-5xl space-y-6 p-6">
        <h1 className="text-2xl font-bold">Оформлення замовлення</h1>
        <Checkout />
      </main>
    </RequireRole>
  );
}
