"use client";

import { useCallback, useEffect, useState } from "react";
import { Field, FormError, Notice, primaryButton, secondaryButton } from "@/components/forms";
import { api, errorMessage } from "@/lib/api";
import type { AdminCuisine } from "@/lib/types";

type Draft = { id: number | null; name: string; slug: string };

function CuisineForm({ initial, onSaved, onCancel }: { initial: Draft; onSaved: () => void; onCancel: () => void }) {
  const [draft, setDraft] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const path = draft.id === null ? "/admin/cuisines" : `/admin/cuisines/${draft.id}`;
      await api(path, { method: draft.id === null ? "POST" : "PUT", body: JSON.stringify({ name: draft.name, slug: draft.slug }) });
      onSaved();
    } catch (e) {
      setError(errorMessage(e));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3 rounded-lg border border-neutral-200 bg-white p-5">
      <h2 className="font-semibold">{draft.id === null ? "Нова кухня" : "Редагування кухні"}</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Назва" value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} required maxLength={50} />
        <Field
          label="Код для посилань (латиницею)"
          value={draft.slug}
          onChange={(e) => setDraft({ ...draft, slug: e.target.value.toLowerCase() })}
          required
          maxLength={50}
          pattern="[a-z0-9]+(-[a-z0-9]+)*"
          title="Малі латинські літери, цифри й дефіс"
          placeholder="georgian"
        />
      </div>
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

export default function AdminCuisinesPage() {
  const [cuisines, setCuisines] = useState<AdminCuisine[] | null>(null);
  const [editing, setEditing] = useState<Draft | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(() => {
    api<AdminCuisine[]>("/admin/cuisines")
      .then(setCuisines)
      .catch((e) => setError(errorMessage(e)));
  }, []);
  useEffect(load, [load]);

  async function remove(cuisine: AdminCuisine) {
    if (!window.confirm(`Видалити кухню «${cuisine.name}»?`)) return;
    setError(null);
    setNotice(null);
    try {
      await api(`/admin/cuisines/${cuisine.id}`, { method: "DELETE" });
      setNotice(`Кухню «${cuisine.name}» видалено.`);
      load();
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  return (
    <main className="mx-auto max-w-5xl space-y-4 p-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Кухні</h1>
        {!editing && (
          <button onClick={() => setEditing({ id: null, name: "", slug: "" })} className={primaryButton}>
            Додати кухню
          </button>
        )}
      </div>
      <FormError message={error} />
      <Notice message={notice} />
      {editing && (
        <CuisineForm
          key={editing.id ?? "new"}
          initial={editing}
          onCancel={() => setEditing(null)}
          onSaved={() => {
            setNotice(editing.id === null ? "Кухню додано." : "Зміни збережено.");
            setEditing(null);
            load();
          }}
        />
      )}
      {cuisines === null ? (
        !error && <p className="text-neutral-500">Завантаження…</p>
      ) : (
        <ul className="divide-y divide-neutral-100 rounded-lg border border-neutral-200 bg-white">
          {cuisines.map((c) => (
            <li key={c.id} className="flex items-center justify-between gap-3 px-4 py-3 text-sm">
              <span>
                <span className="font-medium">{c.name}</span> <span className="text-neutral-500">· {c.slug}</span>
              </span>
              <span className="space-x-3 whitespace-nowrap">
                <button
                  onClick={() => {
                    setNotice(null);
                    setEditing({ id: c.id, name: c.name, slug: c.slug });
                  }}
                  className="text-orange-600 hover:underline"
                >
                  Змінити
                </button>
                <button onClick={() => void remove(c)} className="text-red-600 hover:underline">
                  Видалити
                </button>
              </span>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
