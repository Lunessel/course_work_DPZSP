"use client";

import { useCallback, useEffect, useState } from "react";
import { Field, FormError, Notice, inputClass, primaryButton, secondaryButton } from "@/components/forms";
import { useAuth } from "@/lib/auth";
import { api, errorMessage } from "@/lib/api";
import { ROLE_LABELS, type AdminUser, type Role } from "@/lib/types";

const ROLES = Object.keys(ROLE_LABELS) as Role[];
const EMPTY = { email: "", password: "", full_name: "", phone: "", role: "courier" as Role };

function NewUserForm({ onCreated, onCancel }: { onCreated: (user: AdminUser) => void; onCancel: () => void }) {
  const [draft, setDraft] = useState(EMPTY);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (key: keyof typeof EMPTY) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setDraft({ ...draft, [key]: e.target.value });

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onCreated(await api<AdminUser>("/admin/users", { method: "POST", body: JSON.stringify(draft) }));
    } catch (e) {
      setError(errorMessage(e));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-3 rounded-lg border border-neutral-200 bg-white p-5">
      <h2 className="font-semibold">Новий користувач</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Ім'я" value={draft.full_name} onChange={set("full_name")} required minLength={2} maxLength={120} />
        <Field label="Email" value={draft.email} onChange={set("email")} type="email" required />
        <Field label="Телефон" value={draft.phone} onChange={set("phone")} type="tel" required placeholder="+380501234567" />
        <Field label="Тимчасовий пароль" value={draft.password} onChange={set("password")} required minLength={8} maxLength={128} autoComplete="new-password" />
        <label className="block space-y-1 text-sm">
          <span className="font-medium">Роль</span>
          <select value={draft.role} onChange={set("role")} className={inputClass}>
            {ROLES.map((role) => (
              <option key={role} value={role}>
                {ROLE_LABELS[role]}
              </option>
            ))}
          </select>
        </label>
      </div>
      <FormError message={error} />
      <div className="flex gap-2">
        <button type="submit" disabled={busy} className={primaryButton}>
          {busy ? "Зачекайте…" : "Створити"}
        </button>
        <button type="button" onClick={onCancel} className={secondaryButton}>
          Скасувати
        </button>
      </div>
    </form>
  );
}

function details(user: AdminUser): string {
  if (user.restaurant) return `Заклад: ${user.restaurant.name}`;
  if (user.role === "manager") return "Заклад не призначено";
  if (user.courier?.active_order_id) return `Везе замовлення №${user.courier.active_order_id}`;
  if (user.courier) return user.courier.on_shift ? "На зміні, вільний" : "Не на зміні";
  return "";
}

export default function AdminUsersPage() {
  const { user: me } = useAuth();
  const [users, setUsers] = useState<AdminUser[] | null>(null);
  const [role, setRole] = useState<Role | "">("");
  const [query, setQuery] = useState("");
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(() => {
    const params = new URLSearchParams();
    if (role) params.set("role", role);
    if (query.trim()) params.set("q", query.trim());
    api<AdminUser[]>(`/admin/users?${params}`)
      .then(setUsers)
      .catch((e) => setError(errorMessage(e)));
  }, [role, query]);

  useEffect(() => {
    const timer = setTimeout(load, 250); // wait until the admin stops typing
    return () => clearTimeout(timer);
  }, [load]);

  async function change(user: AdminUser, patch: Partial<Pick<AdminUser, "role" | "is_active">>, done: string) {
    setError(null);
    setNotice(null);
    try {
      const updated = await api<AdminUser>(`/admin/users/${user.id}`, { method: "PATCH", body: JSON.stringify(patch) });
      setUsers((list) => (list ?? []).map((u) => (u.id === updated.id ? updated : u)));
      setNotice(done);
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  return (
    <main className="mx-auto max-w-5xl space-y-4 p-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Користувачі</h1>
        {!adding && (
          <button
            onClick={() => {
              setNotice(null);
              setAdding(true);
            }}
            className={primaryButton}
          >
            Додати користувача
          </button>
        )}
      </div>
      {adding && (
        <NewUserForm
          onCancel={() => setAdding(false)}
          onCreated={(user) => {
            setAdding(false);
            setNotice(`Створено: ${user.full_name} (${ROLE_LABELS[user.role]}).`);
            load();
          }}
        />
      )}
      <div className="flex flex-wrap gap-3">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Пошук за ім'ям або email"
          aria-label="Пошук"
          maxLength={100}
          className={`${inputClass} max-w-xs`}
        />
        <select value={role} onChange={(e) => setRole(e.target.value as Role | "")} aria-label="Роль" className={`${inputClass} max-w-xs`}>
          <option value="">Усі ролі</option>
          {ROLES.map((r) => (
            <option key={r} value={r}>
              {ROLE_LABELS[r]}
            </option>
          ))}
        </select>
      </div>
      <FormError message={error} />
      <Notice message={notice} />
      {users === null ? (
        !error && <p className="text-neutral-500">Завантаження…</p>
      ) : users.length === 0 ? (
        <p className="text-neutral-600">Нікого не знайдено.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full overflow-hidden rounded-lg bg-white text-sm shadow-sm">
            <thead className="bg-neutral-100 text-left text-neutral-600">
              <tr>
                <th className="px-4 py-2 font-medium">Користувач</th>
                <th className="px-4 py-2 font-medium">Роль</th>
                <th className="px-4 py-2 font-medium">Стан</th>
                <th className="px-4 py-2" />
              </tr>
            </thead>
            <tbody>
              {users.map((u) => {
                const self = u.id === me?.id;
                return (
                  <tr key={u.id} className={`border-t border-neutral-100 ${u.is_active ? "" : "text-neutral-400"}`}>
                    <td className="px-4 py-2">
                      <div className="font-medium">
                        {u.full_name}
                        {self && <span className="ml-2 text-xs text-neutral-500">(ви)</span>}
                      </div>
                      <div className="text-neutral-500">
                        {u.email} · {u.phone}
                      </div>
                    </td>
                    <td className="px-4 py-2">
                      <select
                        value={u.role}
                        disabled={self}
                        onChange={(e) => {
                          const next = e.target.value as Role;
                          void change(u, { role: next }, `${u.full_name}: роль «${ROLE_LABELS[next]}».`);
                        }}
                        aria-label={`Роль: ${u.full_name}`}
                        className="rounded-md border border-neutral-300 px-2 py-1"
                      >
                        {ROLES.map((r) => (
                          <option key={r} value={r}>
                            {ROLE_LABELS[r]}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-2 text-neutral-600">
                      {u.is_active ? details(u) : "Вимкнено"}
                    </td>
                    <td className="px-4 py-2 text-right whitespace-nowrap">
                      {!self &&
                        (u.is_active ? (
                          <button
                            onClick={() => void change(u, { is_active: false }, `${u.full_name}: доступ вимкнено.`)}
                            className="text-red-600 hover:underline"
                          >
                            Вимкнути
                          </button>
                        ) : (
                          <button
                            onClick={() => void change(u, { is_active: true }, `${u.full_name}: доступ увімкнено.`)}
                            className="text-orange-600 hover:underline"
                          >
                            Увімкнути
                          </button>
                        ))}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </main>
  );
}
