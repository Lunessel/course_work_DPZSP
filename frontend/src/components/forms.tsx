import type { InputHTMLAttributes } from "react";

export function Field({ label, ...props }: { label: string } & InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className="block space-y-1 text-sm">
      <span className="font-medium">{label}</span>
      <input
        {...props}
        className="w-full rounded-md border border-neutral-300 px-3 py-2 outline-none focus:border-orange-500"
      />
    </label>
  );
}

export function FormError({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
      {message}
    </p>
  );
}

export function SubmitButton({ busy, children }: { busy: boolean; children: React.ReactNode }) {
  return (
    <button
      type="submit"
      disabled={busy}
      className="w-full rounded-md bg-orange-600 py-2 font-medium text-white hover:bg-orange-700 disabled:opacity-60"
    >
      {busy ? "Зачекайте…" : children}
    </button>
  );
}

export function Notice({ message }: { message: string | null }) {
  if (!message) return null;
  return <p className="rounded-md bg-green-50 px-3 py-2 text-sm text-green-800">{message}</p>;
}

export const inputClass = "w-full rounded-md border border-neutral-300 px-3 py-2 outline-none focus:border-orange-500";
export const primaryButton =
  "rounded-md bg-orange-600 px-4 py-2 text-sm font-medium text-white hover:bg-orange-700 disabled:opacity-60";
export const secondaryButton = "rounded-md border border-neutral-300 px-4 py-2 text-sm hover:bg-neutral-50";
