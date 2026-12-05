"use client";

import { useEffect, useState } from "react";
import { Field, FormError, Notice, primaryButton, secondaryButton } from "@/components/forms";
import { api, errorMessage } from "@/lib/api";
import type { AdminSettings, AssignmentAlgorithm } from "@/lib/types";

type NumberKey = Exclude<keyof AdminSettings, "discount_tiers" | "premium_enabled" | "assignment_algorithm">;
type Draft = Record<NumberKey, string> & {
  discount_tiers: [string, string][];
  premium_enabled: boolean;
  assignment_algorithm: AssignmentAlgorithm;
};

const SECTIONS: { title: string; fields: { key: NumberKey; label: string; step: string }[] }[] = [
  {
    title: "Доставка",
    fields: [
      { key: "base_fee", label: "Базовий тариф, ₴", step: "0.01" },
      { key: "per_km", label: "Ціна за км, ₴", step: "0.01" },
      { key: "express_factor", label: "Коефіцієнт ціни експресу", step: "0.01" },
      { key: "minutes_per_km", label: "Хвилин дороги на км", step: "0.1" },
      { key: "express_time_factor", label: "Частка часу дороги для експресу (0–1)", step: "0.05" },
      { key: "default_distance_km", label: "Типова відстань без адреси, км", step: "0.1" },
    ],
  },
  {
    title: "Бонуси",
    fields: [
      { key: "bonus_percent", label: "Нарахування, % від страв", step: "0.01" },
      { key: "bonus_max_share", label: "Бонусами можна сплатити частку (0–1)", step: "0.01" },
    ],
  },
  {
    title: "Преміум",
    fields: [
      { key: "premium_price", label: "Ціна, ₴", step: "0.01" },
      { key: "premium_days", label: "Термін, днів", step: "1" },
    ],
  },
  {
    title: "Відстеження",
    fields: [{ key: "tracking_speed", label: "Прискорення руху кур'єра на карті, разів", step: "0.5" }],
  },
];

function toDraft(s: AdminSettings): Draft {
  const draft = { ...s, discount_tiers: s.discount_tiers.map(([n, p]) => [String(n), String(p)]) } as unknown as Draft;
  for (const section of SECTIONS) for (const { key } of section.fields) draft[key] = String(s[key]);
  return draft;
}

function toBody(d: Draft) {
  const decimal = (v: string) => v.replace(",", ".");
  const body: Record<string, unknown> = {
    ...d,
    discount_tiers: d.discount_tiers.map(([n, p]) => [Number(n), decimal(p)]),
  };
  for (const section of SECTIONS) for (const { key } of section.fields) body[key] = decimal(d[key]);
  return JSON.stringify(body);
}

export default function AdminSettingsPage() {
  const [saved, setSaved] = useState<AdminSettings | null>(null);
  const [draft, setDraft] = useState<Draft | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<AdminSettings>("/admin/settings")
      .then((s) => {
        setSaved(s);
        setDraft(toDraft(s));
      })
      .catch((e) => setError(errorMessage(e)));
  }, []);

  if (!draft) return <main className="mx-auto max-w-5xl p-6">{error ? <FormError message={error} /> : <p className="text-neutral-500">Завантаження…</p>}</main>;

  const setTier = (index: number, part: 0 | 1, value: string) =>
    setDraft({
      ...draft,
      discount_tiers: draft.discount_tiers.map((tier, i) => (i === index ? (part === 0 ? [value, tier[1]] : [tier[0], value]) : tier)),
    });

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!draft) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const s = await api<AdminSettings>("/admin/settings", { method: "PUT", body: toBody(draft) });
      setSaved(s);
      setDraft(toDraft(s));
      setNotice("Налаштування збережено. Вони діють для нових розрахунків і наступних призначень.");
    } catch (e) {
      setError(errorMessage(e));
    }
    setBusy(false);
  }

  return (
    <main className="mx-auto max-w-5xl p-6">
      <form onSubmit={submit} className="space-y-6">
        <h1 className="text-2xl font-bold">Налаштування</h1>
        {SECTIONS.map((section) => (
          <section key={section.title} className="space-y-3 rounded-lg border border-neutral-200 bg-white p-5">
            <h2 className="font-semibold">{section.title}</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              {section.fields.map(({ key, label, step }) => (
                <Field
                  key={key}
                  label={label}
                  value={draft[key]}
                  onChange={(e) => setDraft({ ...draft, [key]: e.target.value })}
                  type="number"
                  step={step}
                  min={0}
                  required
                />
              ))}
            </div>
            {section.title === "Бонуси" && (
              <div className="space-y-2 text-sm">
                <span className="font-medium">Знижка постійного клієнта</span>
                {draft.discount_tiers.map(([orders, percent], index) => (
                  <div key={index} className="flex flex-wrap items-center gap-2">
                    <span>від</span>
                    <input
                      value={orders}
                      onChange={(e) => setTier(index, 0, e.target.value)}
                      type="number"
                      min={1}
                      required
                      aria-label="Кількість замовлень"
                      className="w-24 rounded-md border border-neutral-300 px-3 py-2 outline-none focus:border-orange-500"
                    />
                    <span>замовлень —</span>
                    <input
                      value={percent}
                      onChange={(e) => setTier(index, 1, e.target.value)}
                      type="number"
                      step="0.01"
                      min={0.01}
                      max={100}
                      required
                      aria-label="Знижка, %"
                      className="w-24 rounded-md border border-neutral-300 px-3 py-2 outline-none focus:border-orange-500"
                    />
                    <span>%</span>
                    <button
                      type="button"
                      onClick={() => setDraft({ ...draft, discount_tiers: draft.discount_tiers.filter((_, i) => i !== index) })}
                      className="text-red-600 hover:underline"
                    >
                      Прибрати
                    </button>
                  </div>
                ))}
                {draft.discount_tiers.length < 10 && (
                  <button
                    type="button"
                    onClick={() => setDraft({ ...draft, discount_tiers: [...draft.discount_tiers, ["", ""]] })}
                    className="text-orange-600 hover:underline"
                  >
                    + Додати поріг
                  </button>
                )}
                <p className="text-neutral-500">Пороги мають зростати. Порожній список вимикає знижку.</p>
              </div>
            )}
            {section.title === "Преміум" && (
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={draft.premium_enabled} onChange={(e) => setDraft({ ...draft, premium_enabled: e.target.checked })} />
                Продаж преміум-карток увімкнено
              </label>
            )}
          </section>
        ))}
        <section className="space-y-3 rounded-lg border border-neutral-200 bg-white p-5">
          <h2 className="font-semibold">Призначення кур&apos;єрів</h2>
          {(
            [
              ["nearest", "Найближчий до закладу"],
              ["least_loaded", "З найменшою кількістю доставок за зміну"],
            ] as const
          ).map(([value, label]) => (
            <label key={value} className="flex items-center gap-2 text-sm">
              <input
                type="radio"
                name="assignment_algorithm"
                checked={draft.assignment_algorithm === value}
                onChange={() => setDraft({ ...draft, assignment_algorithm: value })}
              />
              {label}
            </label>
          ))}
        </section>
        <FormError message={error} />
        <Notice message={notice} />
        <div className="flex gap-2">
          <button type="submit" disabled={busy} className={primaryButton}>
            {busy ? "Зачекайте…" : "Зберегти"}
          </button>
          <button
            type="button"
            onClick={() => {
              if (saved) setDraft(toDraft(saved));
              setError(null);
            }}
            className={secondaryButton}
          >
            Скинути зміни
          </button>
        </div>
      </form>
    </main>
  );
}
