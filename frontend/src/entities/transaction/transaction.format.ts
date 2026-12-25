export function formatMoney(
  amount: string | number | null,
  currency: string | null,
  decimals = typeof amount === "string" ? 4 : 2,
): string {
  if (amount === null) return "—";

  const format = new Intl.NumberFormat("ru-RU", {
    style: currency ? "currency" : "decimal",
    currency: currency ?? undefined,
    minimumFractionDigits: 0,
    maximumFractionDigits: decimals,
  });

  // Передаём NUMERIC напрямую. Преобразование в Number теряет копейки
  // у больших сумм ещё до форматирования.
  return format.format(amount as number | `${number}`);
}

export function currencyLabel(currency: string | null) {
  return currency || "Без валюты";
}

export function formatDay(date: string, interval: string) {
  return new Date(date + "T00:00:00").toLocaleDateString("ru-RU",
    interval === "year" ? { year: "numeric" }
      : interval === "month" ? { month: "short", year: "2-digit" }
      : { day: "numeric", month: "short" },
  );
}
