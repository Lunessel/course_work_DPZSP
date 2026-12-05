"use client";

import dynamic from "next/dynamic";
import { useState } from "react";
import { FormError } from "@/components/forms";
import type { LatLng } from "@/components/MapPicker";
import { api, ApiError } from "@/lib/api";
import type { Address } from "@/lib/types";

const MapPicker = dynamic(() => import("@/components/MapPicker"), {
  ssr: false,
  loading: () => <div className="h-64 animate-pulse rounded-md bg-neutral-100" />,
});

/** A point on the map plus a label and street address; saved to the client's address book. */
export function NewAddressForm({ onCreated }: { onCreated: (address: Address) => void }) {
  const [point, setPoint] = useState<LatLng | null>(null);
  const [label, setLabel] = useState("Дім");
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function save() {
    if (!point) return setError("Позначте точку на карті.");
    if (text.trim().length < 3) return setError("Вкажіть вулицю та будинок.");
    setBusy(true);
    setError(null);
    try {
      onCreated(
        await api<Address>("/me/addresses", {
          method: "POST",
          body: JSON.stringify({ label, text, lat: point.lat, lng: point.lng }),
        }),
      );
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Немає зв'язку з сервером. Спробуйте ще раз.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3 rounded-md border border-dashed border-neutral-300 p-3">
      <p className="text-sm text-neutral-600">Натисніть на карті, куди привозити замовлення.</p>
      <MapPicker value={point} onPick={setPoint} />
      <div className="grid gap-2 sm:grid-cols-3">
        <input
          value={label}
          onChange={(e) => setLabel(e.target.value)}
          placeholder="Назва"
          aria-label="Назва адреси"
          className="rounded-md border border-neutral-300 px-3 py-2 text-sm"
        />
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Вулиця, будинок, квартира"
          aria-label="Адреса"
          className="rounded-md border border-neutral-300 px-3 py-2 text-sm sm:col-span-2"
        />
      </div>
      <FormError message={error} />
      <button
        type="button"
        onClick={save}
        disabled={busy}
        className="rounded-md border border-orange-600 px-3 py-1.5 text-sm text-orange-700 hover:bg-orange-50 disabled:opacity-60"
      >
        Зберегти адресу
      </button>
    </div>
  );
}
