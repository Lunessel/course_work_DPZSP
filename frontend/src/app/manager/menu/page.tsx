"use client";

import { useEffect, useState } from "react";
import { Field, FormError } from "@/components/forms";
import { api, ApiError } from "@/lib/api";
import { formatMoney } from "@/lib/format";
import type { Dish } from "@/lib/types";

type Draft = { name: string; description: string; price: string; category: string; image_url: string; is_available: boolean };

const EMPTY: Draft = { name: "", description: "", price: "", category: "", image_url: "", is_available: true };

function toDraft(dish: Dish): Draft {
  const { name, description, price, category, image_url, is_available } = dish;
  return { name, description, price, category, image_url: image_url ?? "", is_available };
}

function toBody(draft: Draft) {
  return JSON.stringify({ ...draft, price: draft.price.replace(",", "."), image_url: draft.image_url.trim() || null });
}

function DishForm({
  initial,
  onSaved,
  onCancel,
  dishId,
}: {
  initial: Draft;
  dishId: number | null;
  onSaved: () => void;
  onCancel: () => void;
}) {
  const [draft, setDraft] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (key: keyof Draft) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setDraft({ ...draft, [key]: key === "is_available" ? e.target.checked : e.target.value });

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const path = dishId === null ? "/manager/dishes" : `/manager/dishes/${dishId}`;
      await api<Dish>(path, { method: dishId === null ? "POST" : "PUT", body: toBody(draft) });
      onSaved();
    } catch (e) {
      setError(e instanceof ApiError && e.status === 422 ? "Перевірте поля: назва, категорія й ціна більше нуля (до 2 знаків після коми)." : e instanceof ApiError ? e.message : "Немає зв'язку з сервером.");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-3 rounded-lg border border-neutral-200 bg-white p-5">
      <h2 className="font-semibold">{dishId === null ? "Нова страва" : "Редагування страви"}</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Назва" value={draft.name} onChange={set("name")} required maxLength={120} />
        <Field label="Категорія" value={draft.category} onChange={set("category")} required maxLength={50} placeholder="Піца, Супи…" />
        <Field label="Ціна, ₴" value={draft.price} onChange={set("price")} required inputMode="decimal" placeholder="120.00" />
        <Field label="Посилання на фото (необов’язково)" value={draft.image_url} onChange={set("image_url")} type="url" maxLength={500} />
      </div>
      <Field label="Опис" value={draft.description} onChange={set("description")} maxLength={1000} />
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={draft.is_available} onChange={set("is_available")} />
        Доступна для замовлення
      </label>
      <FormError message={error} />
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={busy}
          className="rounded-md bg-orange-600 px-4 py-2 font-medium text-white hover:bg-orange-700 disabled:opacity-60"
        >
          {busy ? "Зачекайте…" : "Зберегти"}
        </button>
        <button type="button" onClick={onCancel} className="rounded-md border border-neutral-300 px-4 py-2 hover:bg-neutral-50">
          Скасувати
        </button>
      </div>
    </form>
  );
}

export default function ManagerMenuPage() {
  const [dishes, setDishes] = useState<Dish[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [editing, setEditing] = useState<{ id: number | null; draft: Draft } | null>(null);

  async function load() {
    try {
      setDishes(await api<Dish[]>("/manager/dishes"));
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Не вдалося завантажити меню.");
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function remove(dish: Dish) {
    if (!window.confirm(`Видалити «${dish.name}»?`)) return;
    setError(null);
    try {
      const { deleted } = await api<{ deleted: boolean }>(`/manager/dishes/${dish.id}`, { method: "DELETE" });
      setNotice(deleted ? `«${dish.name}» видалено.` : `«${dish.name}» є в замовленнях, тому її приховано з меню.`);
      await load();
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Немає зв'язку з сервером.");
    }
  }

  function saved() {
    setNotice(editing?.id === null ? "Страву додано." : "Зміни збережено.");
    setEditing(null);
    void load();
  }

  return (
    <main className="mx-auto max-w-5xl space-y-6 p-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Меню</h1>
        {!editing && (
          <button
            onClick={() => {
              setNotice(null);
              setEditing({ id: null, draft: EMPTY });
            }}
            className="rounded-md bg-orange-600 px-4 py-2 text-sm font-medium text-white hover:bg-orange-700"
          >
            Додати страву
          </button>
        )}
      </div>
      {error && (
        <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
          {error}
        </p>
      )}
      {notice && <p className="rounded-md bg-green-50 px-3 py-2 text-sm text-green-800">{notice}</p>}
      {editing && (
        <DishForm
          key={editing.id ?? "new"}
          initial={editing.draft}
          dishId={editing.id}
          onSaved={saved}
          onCancel={() => setEditing(null)}
        />
      )}
      {dishes === null ? (
        !error && <p className="text-neutral-500">Завантаження…</p>
      ) : dishes.length === 0 ? (
        <p className="text-neutral-500">У меню ще немає страв.</p>
      ) : (
        <table className="w-full overflow-hidden rounded-lg bg-white text-sm shadow-sm">
          <thead className="bg-neutral-100 text-left text-neutral-600">
            <tr>
              <th className="px-4 py-2 font-medium">Страва</th>
              <th className="px-4 py-2 font-medium">Категорія</th>
              <th className="px-4 py-2 text-right font-medium">Ціна</th>
              <th className="px-4 py-2 font-medium">Статус</th>
              <th className="px-4 py-2" />
            </tr>
          </thead>
          <tbody>
            {dishes.map((dish) => (
              <tr key={dish.id} className="border-t border-neutral-100">
                <td className="px-4 py-2">{dish.name}</td>
                <td className="px-4 py-2 text-neutral-600">{dish.category}</td>
                <td className="px-4 py-2 text-right">{formatMoney(dish.price)}</td>
                <td className="px-4 py-2">
                  {dish.is_available ? (
                    <span className="text-green-700">У меню</span>
                  ) : (
                    <span className="text-neutral-500">Приховано</span>
                  )}
                </td>
                <td className="space-x-3 px-4 py-2 text-right whitespace-nowrap">
                  <button
                    onClick={() => {
                      setNotice(null);
                      setEditing({ id: dish.id, draft: toDraft(dish) });
                    }}
                    className="text-orange-600 hover:underline"
                  >
                    Змінити
                  </button>
                  <button onClick={() => void remove(dish)} className="text-red-600 hover:underline">
                    Видалити
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </main>
  );
}
