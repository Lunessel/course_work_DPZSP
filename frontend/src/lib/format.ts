const wholeHryvnias = new Intl.NumberFormat("uk-UA", { maximumFractionDigits: 0 });
const withKopiykas = new Intl.NumberFormat("uk-UA", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** 185 -> "185 ₴", 632.3 -> "632,30 ₴": kopiykas are shown only when there are some. */
export function formatMoney(value: string | number): string {
  const amount = Number(value);
  const formatter = Number.isInteger(amount) ? wholeHryvnias : withKopiykas;
  return `${formatter.format(amount)} ₴`;
}

export function formatDate(value: string): string {
  return new Date(value).toLocaleDateString("uk-UA", { day: "numeric", month: "long", year: "numeric" });
}

export function formatTime(value: string): string {
  return new Date(value).toLocaleTimeString("uk-UA", { hour: "2-digit", minute: "2-digit" });
}
