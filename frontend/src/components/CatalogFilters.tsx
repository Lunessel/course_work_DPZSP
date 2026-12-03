"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import type { Cuisine } from "@/lib/types";

export const FILTER_KEYS = ["q", "cuisine", "max_price", "max_time", "min_rating"] as const;

const inputClass = "w-full rounded-md border border-neutral-300 bg-white px-3 py-2 text-sm";

export function CatalogFilters({ cuisines }: { cuisines: Cuisine[] }) {
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();

  function apply(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const next = new URLSearchParams();
    for (const key of FILTER_KEYS) {
      const value = String(form.get(key) ?? "").trim();
      if (value) next.set(key, value);
    }
    router.replace(next.size ? `${pathname}?${next}` : pathname);
  }

  function reset() {
    router.replace(pathname);
  }

  // key forces the uncontrolled inputs to pick up new URL values (e.g. after "reset").
  return (
    <form
      key={params.toString()}
      onSubmit={apply}
      className="grid gap-3 rounded-lg border border-neutral-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-6"
    >
      <label className="space-y-1 text-sm lg:col-span-2">
        <span className="font-medium">Пошук</span>
        <input name="q" defaultValue={params.get("q") ?? ""} placeholder="Назва закладу" className={inputClass} />
      </label>
      <label className="space-y-1 text-sm">
        <span className="font-medium">Кухня</span>
        <select name="cuisine" defaultValue={params.get("cuisine") ?? ""} className={inputClass}>
          <option value="">Усі</option>
          {cuisines.map((c) => (
            <option key={c.slug} value={c.slug}>
              {c.name}
            </option>
          ))}
        </select>
      </label>
      <label className="space-y-1 text-sm">
        <span className="font-medium">Ціна до, ₴</span>
        <input
          name="max_price"
          type="number"
          min={1}
          defaultValue={params.get("max_price") ?? ""}
          className={inputClass}
        />
      </label>
      <label className="space-y-1 text-sm">
        <span className="font-medium">Доставка до, хв</span>
        <input
          name="max_time"
          type="number"
          min={1}
          defaultValue={params.get("max_time") ?? ""}
          className={inputClass}
        />
      </label>
      <label className="space-y-1 text-sm">
        <span className="font-medium">Рейтинг від</span>
        <select name="min_rating" defaultValue={params.get("min_rating") ?? ""} className={inputClass}>
          <option value="">Будь-який</option>
          {[4.5, 4, 3].map((r) => (
            <option key={r} value={r}>
              {r}+
            </option>
          ))}
        </select>
      </label>
      <div className="flex gap-2 sm:col-span-2 lg:col-span-6">
        <button type="submit" className="rounded-md bg-orange-600 px-4 py-2 text-sm font-medium text-white hover:bg-orange-700">
          Застосувати
        </button>
        <button type="button" onClick={reset} className="rounded-md px-4 py-2 text-sm hover:bg-neutral-100">
          Скинути
        </button>
      </div>
    </form>
  );
}
