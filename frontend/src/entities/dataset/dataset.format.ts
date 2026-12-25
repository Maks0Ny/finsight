export const datasetStatuses: Record<string, string> = {
  uploaded: "В очереди",
  validating: "Проверка",
  importing: "Импорт",
  ready: "Готов",
  invalid: "Некорректный файл",
  failed: "Ошибка импорта",
};

export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} Б`;
  const mb = bytes / 1024 / 1024;
  const size = mb >= 1 ? mb : bytes / 1024;
  return size.toLocaleString("ru-RU", { maximumFractionDigits: 2 }) + (mb >= 1 ? " МБ" : " КБ");
}

export function formatDate(value: string | null, timeZone?: string): string {
  if (!value) return "—";
  const date = new Date(value);
  const options: Intl.DateTimeFormatOptions = {
    day: "2-digit", month: "2-digit", year: "numeric",
    hour: "2-digit", minute: "2-digit", timeZone,
  };
  try {
    return date.toLocaleString("ru-RU", options);
  } catch (error) {
    // Как и сервер, для неизвестного часового пояса используем UTC.
    if (!(error instanceof RangeError)) throw error;
    return date.toLocaleString("ru-RU", { ...options, timeZone: "UTC" });
  }
}


export function importing(status: string) {
  return ["uploaded", "validating", "importing"].includes(status);
}
