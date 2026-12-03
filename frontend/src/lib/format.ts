const hryvnia = new Intl.NumberFormat("uk-UA", { minimumFractionDigits: 0, maximumFractionDigits: 2 });

export function formatMoney(value: string | number): string {
  return `${hryvnia.format(Number(value))} ₴`;
}

export function formatDate(value: string): string {
  return new Date(value).toLocaleDateString("uk-UA", { day: "numeric", month: "long", year: "numeric" });
}
