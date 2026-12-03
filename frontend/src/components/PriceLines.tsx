import { formatMoney } from "@/lib/format";
import type { PriceLine } from "@/lib/types";

export function PriceLines({ lines, total }: { lines: PriceLine[]; total: string }) {
  return (
    <dl className="space-y-1 text-sm">
      {lines.map((line) => (
        <div key={line.kind} className="flex justify-between">
          <dt className="text-neutral-600">{line.label}</dt>
          <dd className={Number(line.amount) < 0 ? "text-emerald-700" : ""}>{formatMoney(line.amount)}</dd>
        </div>
      ))}
      <div className="flex justify-between border-t border-neutral-200 pt-2 text-base font-semibold">
        <dt>Разом</dt>
        <dd>{formatMoney(total)}</dd>
      </div>
    </dl>
  );
}
