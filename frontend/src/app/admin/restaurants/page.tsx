"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useState } from "react";
import { Field, FormError, Notice, inputClass, primaryButton, secondaryButton } from "@/components/forms";
import type { LatLng } from "@/components/MapPicker";
import { api, errorMessage } from "@/lib/api";
import type { AdminCuisine, AdminRestaurant, AdminUser } from "@/lib/types";

const MapPicker = dynamic(() => import("@/components/MapPicker"), {
  ssr: false,
  loading: () => <div className="h-64 w-full animate-pulse rounded-md bg-neutral-100" />,
});

type Draft = {
  name: string;
  description: string;
  image_url: string;
  cuisine_id: string;
  manager_id: string;
  address: string;
  point: LatLng | null;
  prep_minutes: string;
  is_active: boolean;
};

const EMPTY: Draft = {
  name: "",
  description: "",
  image_url: "",
  cuisine_id: "",
  manager_id: "",
  address: "",
  point: null,
  prep_minutes: "20",
  is_active: true,
};

function toDraft(r: AdminRestaurant): Draft {
  return {
    name: r.name,
    description: r.description,
    image_url: r.image_url ?? "",
    cuisine_id: String(r.cuisine.id),
    manager_id: r.manager ? String(r.manager.id) : "",
    address: r.address,
    point: { lat: r.lat, lng: r.lng },
    prep_minutes: String(r.prep_minutes),
    is_active: r.is_active,
  };
}

function RestaurantForm({
  id,
  initial,
  cuisines,
  managers,
  onSaved,
  onCancel,
}: {
  id: number | null;
  initial: Draft;
  cuisines: AdminCuisine[];
  managers: AdminUser[];
  onSaved: () => void;
  onCancel: () => void;
}) {
  const [draft, setDraft] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (key: keyof Draft) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setDraft({ ...draft, [key]: e.target.value });
  // Free managers, plus the one this restaurant already has.
  const choices = managers.filter((m) => !m.restaurant || m.restaurant.id === id);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!draft.point) {
      setError("Позначте заклад на карті.");
      return;
    }
    setBusy(true);
    setError(null);
    const body = {
      name: draft.name,
      description: draft.description,
      image_url: draft.image_url.trim() || null,
      cuisine_id: Number(draft.cuisine_id),
      manager_id: draft.manager_id ? Number(draft.manager_id) : null,
      address: draft.address,
      lat: draft.point.lat,
      lng: draft.point.lng,
      prep_minutes: Number(draft.prep_minutes),
      is_active: draft.is_active,
    };
    try {
      await api(id === null ? "/admin/restaurants" : `/admin/restaurants/${id}`, {
        method: id === null ? "POST" : "PUT",
        body: JSON.stringify(body),
      });
      onSaved();
    } catch (e) {
      setError(errorMessage(e));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3 rounded-lg border border-neutral-200 bg-white p-5">
      <h2 className="font-semibold">{id === null ? "Новий заклад" : "Редагування закладу"}</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Назва" value={draft.name} onChange={set("name")} required maxLength={120} />
        <label className="block space-y-1 text-sm">
          <span className="font-medium">Кухня</span>
          <select value={draft.cuisine_id} onChange={set("cuisine_id")} required className={inputClass}>
            <option value="" disabled>
              Оберіть кухню
            </option>
            {cuisines.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
        <label className="block space-y-1 text-sm">
          <span className="font-medium">Менеджер</span>
          <select value={draft.manager_id} onChange={set("manager_id")} className={inputClass}>
            <option value="">Без менеджера</option>
            {choices.map((m) => (
              <option key={m.id} value={m.id}>
                {m.full_name} · {m.email}
              </option>
            ))}
          </select>
        </label>
        <Field label="Час приготування, хв" value={draft.prep_minutes} onChange={set("prep_minutes")} type="number" min={1} max={240} required />
        <Field label="Адреса" value={draft.address} onChange={set("address")} required maxLength={255} />
        <Field label="Посилання на фото (необов’язково)" value={draft.image_url} onChange={set("image_url")} type="url" maxLength={500} />
      </div>
      <Field label="Опис" value={draft.description} onChange={set("description")} maxLength={1000} />
      <div className="space-y-1 text-sm">
        <span className="font-medium">Розташування на карті</span>
        <MapPicker value={draft.point} onPick={(point) => setDraft({ ...draft, point })} />
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={draft.is_active} onChange={(e) => setDraft({ ...draft, is_active: e.target.checked })} />
        Працює (видно в каталозі)
      </label>
      <FormError message={error} />
      <div className="flex gap-2">
        <button type="submit" disabled={busy} className={primaryButton}>
          {busy ? "Зачекайте…" : "Зберегти"}
        </button>
        <button type="button" onClick={onCancel} className={secondaryButton}>
          Скасувати
        </button>
      </div>
    </form>
  );
}

export default function AdminRestaurantsPage() {
  const [restaurants, setRestaurants] = useState<AdminRestaurant[] | null>(null);
  const [cuisines, setCuisines] = useState<AdminCuisine[]>([]);
  const [managers, setManagers] = useState<AdminUser[]>([]);
  const [editing, setEditing] = useState<{ id: number | null; draft: Draft } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(() => {
    Promise.all([
      api<AdminRestaurant[]>("/admin/restaurants"),
      api<AdminCuisine[]>("/admin/cuisines"),
      api<AdminUser[]>("/admin/users?role=manager"),
    ])
      .then(([r, c, m]) => {
        setRestaurants(r);
        setCuisines(c);
        setManagers(m);
      })
      .catch((e) => setError(errorMessage(e)));
  }, []);
  useEffect(load, [load]);

  async function remove(r: AdminRestaurant) {
    if (!window.confirm(`Видалити заклад «${r.name}»?`)) return;
    setError(null);
    try {
      const { deleted } = await api<{ deleted: boolean }>(`/admin/restaurants/${r.id}`, { method: "DELETE" });
      setNotice(deleted ? `«${r.name}» видалено.` : `«${r.name}» має замовлення, тому його лише вимкнено.`);
      load();
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  return (
    <main className="mx-auto max-w-5xl space-y-4 p-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Заклади</h1>
        {!editing && (
          <button
            onClick={() => {
              setNotice(null);
              setEditing({ id: null, draft: EMPTY });
            }}
            className={primaryButton}
          >
            Додати заклад
          </button>
        )}
      </div>
      <FormError message={error} />
      <Notice message={notice} />
      {editing && (
        <RestaurantForm
          key={editing.id ?? "new"}
          id={editing.id}
          initial={editing.draft}
          cuisines={cuisines}
          managers={managers}
          onCancel={() => setEditing(null)}
          onSaved={() => {
            setNotice(editing.id === null ? "Заклад додано." : "Зміни збережено.");
            setEditing(null);
            load();
          }}
        />
      )}
      {restaurants === null ? (
        !error && <p className="text-neutral-500">Завантаження…</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full overflow-hidden rounded-lg bg-white text-sm shadow-sm">
            <thead className="bg-neutral-100 text-left text-neutral-600">
              <tr>
                <th className="px-4 py-2 font-medium">Заклад</th>
                <th className="px-4 py-2 font-medium">Кухня</th>
                <th className="px-4 py-2 font-medium">Менеджер</th>
                <th className="px-4 py-2 font-medium">Статус</th>
                <th className="px-4 py-2" />
              </tr>
            </thead>
            <tbody>
              {restaurants.map((r) => (
                <tr key={r.id} className="border-t border-neutral-100">
                  <td className="px-4 py-2">
                    <div className="font-medium">{r.name}</div>
                    <div className="text-neutral-500">{r.address}</div>
                  </td>
                  <td className="px-4 py-2 text-neutral-600">{r.cuisine.name}</td>
                  <td className="px-4 py-2 text-neutral-600">{r.manager?.full_name ?? <span className="text-amber-700">не призначено</span>}</td>
                  <td className="px-4 py-2">
                    {r.is_active ? <span className="text-green-700">Працює</span> : <span className="text-neutral-500">Вимкнено</span>}
                  </td>
                  <td className="space-x-3 px-4 py-2 text-right whitespace-nowrap">
                    <button
                      onClick={() => {
                        setNotice(null);
                        setEditing({ id: r.id, draft: toDraft(r) });
                      }}
                      className="text-orange-600 hover:underline"
                    >
                      Змінити
                    </button>
                    <button onClick={() => void remove(r)} className="text-red-600 hover:underline">
                      Видалити
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </main>
  );
}
