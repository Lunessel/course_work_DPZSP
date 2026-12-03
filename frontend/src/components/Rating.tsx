export function Rating({ value, count }: { value: number | null; count: number }) {
  if (value === null) return <span className="text-sm text-neutral-500">Ще немає відгуків</span>;
  return (
    <span className="text-sm" aria-label={`Рейтинг ${value} з 5, відгуків: ${count}`}>
      <span className="text-amber-500">★</span> <span className="font-medium">{value.toFixed(1)}</span>{" "}
      <span className="text-neutral-500">({count})</span>
    </span>
  );
}
