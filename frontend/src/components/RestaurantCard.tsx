import Link from "next/link";
import { Rating } from "@/components/Rating";
import { formatMoney } from "@/lib/format";
import type { Restaurant } from "@/lib/types";

const CUISINE_COLORS: Record<string, string> = {
  italian: "bg-emerald-100 text-emerald-700",
  japanese: "bg-rose-100 text-rose-700",
  ukrainian: "bg-amber-100 text-amber-700",
};

export function RestaurantCover({ restaurant, className = "" }: { restaurant: Restaurant; className?: string }) {
  const color = CUISINE_COLORS[restaurant.cuisine.slug] ?? "bg-neutral-100 text-neutral-600";
  return (
    <div className={`flex items-center justify-center text-4xl font-bold ${color} ${className}`} aria-hidden>
      {restaurant.name.replace(/[^\p{L}]/gu, "").charAt(0)}
    </div>
  );
}

export function RestaurantCard({ restaurant }: { restaurant: Restaurant }) {
  return (
    <Link
      href={`/restaurants/${restaurant.id}`}
      className="block overflow-hidden rounded-lg border border-neutral-200 bg-white transition hover:shadow-md"
    >
      <RestaurantCover restaurant={restaurant} className="h-28" />
      <div className="space-y-1 p-4">
        <div className="flex items-start justify-between gap-2">
          <h2 className="font-semibold">{restaurant.name}</h2>
          {restaurant.is_favorite && (
            <span className="text-rose-500" aria-label="В улюблених">
              ♥
            </span>
          )}
        </div>
        <p className="text-sm text-neutral-500">{restaurant.cuisine.name} кухня</p>
        <Rating value={restaurant.rating} count={restaurant.reviews_count} />
        <p className="flex gap-3 text-sm text-neutral-700">
          <span>~{restaurant.delivery_minutes} хв</span>
          {restaurant.avg_price && <span>середня ціна {formatMoney(restaurant.avg_price)}</span>}
        </p>
      </div>
    </Link>
  );
}
