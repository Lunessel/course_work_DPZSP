"use client";

import { useEffect, useState } from "react";
import { NewAddressForm } from "@/components/NewAddressForm";
import { api } from "@/lib/api";
import type { Address } from "@/lib/types";

export default function AddressesPage() {
  const [addresses, setAddresses] = useState<Address[] | null>(null);
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Address[]>("/me/addresses")
      .then(setAddresses)
      .catch(() => setError("Не вдалося завантажити адреси."));
  }, []);

  async function remove(address: Address) {
    setError(null);
    try {
      await api(`/me/addresses/${address.id}`, { method: "DELETE" });
      setAddresses((list) => (list ?? []).filter((a) => a.id !== address.id));
    } catch {
      setError("Не вдалося видалити адресу.");
    }
  }

  return (
    <main className="mx-auto max-w-5xl space-y-4 p-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Адреси доставки</h1>
        {!adding && (
          <button
            onClick={() => setAdding(true)}
            className="rounded-md bg-orange-600 px-4 py-2 text-sm font-medium text-white hover:bg-orange-700"
          >
            Додати адресу
          </button>
        )}
      </div>
      {error && (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      )}
      {adding && (
        <NewAddressForm
          onCreated={(address) => {
            setAddresses((list) => [...(list ?? []), address]);
            setAdding(false);
          }}
        />
      )}
      {addresses === null ? (
        !error && <p className="text-neutral-500">Завантаження…</p>
      ) : addresses.length === 0 ? (
        !adding && <p className="text-neutral-600">Збережених адрес немає. Їх можна додати й під час оформлення.</p>
      ) : (
        <ul className="divide-y divide-neutral-100 rounded-lg border border-neutral-200 bg-white">
          {addresses.map((address) => (
            <li key={address.id} className="flex items-center justify-between gap-3 px-4 py-3 text-sm">
              <span>
                <span className="font-medium">{address.label}</span> · {address.text}
              </span>
              {/* Past orders keep their own copy of the address, so deleting is always safe. */}
              <button onClick={() => void remove(address)} className="text-red-600 hover:underline">
                Видалити
              </button>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
