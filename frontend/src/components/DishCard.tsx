import { formatMoney } from "@/lib/format";
import type { Dish } from "@/lib/types";

export function DishCard({ dish, action }: { dish: Dish; action?: React.ReactNode }) {
  return (
    <article
      className={`flex items-start justify-between gap-4 rounded-lg border border-neutral-200 bg-white p-4 ${
        dish.is_available ? "" : "opacity-60"
      }`}
    >
      <div className="space-y-1">
        <h3 className="font-medium">{dish.name}</h3>
        {dish.description && <p className="text-sm text-neutral-500">{dish.description}</p>}
        {!dish.is_available && <p className="text-sm text-red-600">Тимчасово недоступно</p>}
      </div>
      <div className="flex shrink-0 flex-col items-end gap-2">
        <span className="font-semibold">{formatMoney(dish.price)}</span>
        {action}
      </div>
    </article>
  );
}
