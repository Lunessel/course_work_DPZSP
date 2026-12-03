"use client";

import Link from "next/link";
import { formatMoney } from "@/lib/format";
import { MAX_QUANTITY, useCart } from "@/lib/cart";

export default function CartPage() {
  const { cart, setQuantity, clear } = useCart();

  if (!cart) {
    return (
      <main className="mx-auto max-w-2xl space-y-3 p-6">
        <h1 className="text-2xl font-bold">Кошик</h1>
        <p className="text-neutral-600">Кошик порожній.</p>
        <Link href="/" className="text-orange-600 hover:underline">
          Обрати заклад
        </Link>
      </main>
    );
  }

  const approximate = cart.lines.reduce((sum, l) => sum + Number(l.price) * l.quantity, 0);

  return (
    <main className="mx-auto max-w-2xl space-y-6 p-6">
      <div className="flex items-baseline justify-between">
        <h1 className="text-2xl font-bold">Кошик</h1>
        <button onClick={clear} className="text-sm text-neutral-500 hover:text-red-600">
          Очистити
        </button>
      </div>
      <p>
        Заклад:{" "}
        <Link href={`/restaurants/${cart.restaurantId}`} className="font-medium text-orange-600 hover:underline">
          {cart.restaurantName}
        </Link>
      </p>
      <ul className="divide-y divide-neutral-200 rounded-lg border border-neutral-200 bg-white">
        {cart.lines.map((line) => (
          <li key={line.dishId} className="flex items-center justify-between gap-4 p-4">
            <div>
              <p className="font-medium">{line.name}</p>
              <p className="text-sm text-neutral-500">{formatMoney(line.price)}</p>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setQuantity(line.dishId, line.quantity - 1)}
                aria-label={`Менше: ${line.name}`}
                className="h-8 w-8 rounded-md border border-neutral-300 hover:bg-neutral-100"
              >
                −
              </button>
              <span className="w-6 text-center">{line.quantity}</span>
              <button
                onClick={() => setQuantity(line.dishId, line.quantity + 1)}
                disabled={line.quantity >= MAX_QUANTITY}
                aria-label={`Більше: ${line.name}`}
                className="h-8 w-8 rounded-md border border-neutral-300 hover:bg-neutral-100 disabled:opacity-40"
              >
                +
              </button>
            </div>
          </li>
        ))}
      </ul>
      <div className="flex items-center justify-between">
        <p className="text-neutral-600">
          Страви: <span className="font-semibold text-neutral-900">{formatMoney(approximate)}</span>
          <span className="block text-xs">Остаточна сума з доставкою буде на наступному кроці.</span>
        </p>
        <Link href="/checkout" className="rounded-md bg-orange-600 px-5 py-2 font-medium text-white hover:bg-orange-700">
          Оформити
        </Link>
      </div>
    </main>
  );
}
