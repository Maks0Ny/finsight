import { useCallback, useEffect, useState } from "react";
import { ApiError } from "./ApiError";

export function getRequestError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.status === 403) return "Недостаточно прав для этого действия";
    if (error.status === 404) return "Данные не найдены в этой организации";
    if (error.status === 422 || error.status === 409 || error.status === 503) {
      const details = error.details as { detail?: unknown } | null;
      if (typeof details?.detail === "string") return details.detail;
      return "Проверьте параметры запроса";
    }
  }
  return "Не удалось получить данные. Проверьте подключение к серверу.";
}

// Передавайте функцию загрузки из useCallback. При смене параметров
// отменяем предыдущий запрос, чтобы старый ответ не заменил новый.
export function useRequest<T>(
  load: (signal: AbortSignal) => Promise<T>,
  inProgress?: (data: T) => boolean,
  describeError = getRequestError,
) {
  const [data, setData] = useState<T | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let timer: number | undefined;
    // При фоновом обновлении оставляем данные на экране. Следующий запрос
    // начинаем после ответа, чтобы медленные запросы не накапливались.
    async function update() {
      try {
        const result = await load(controller.signal);
        if (controller.signal.aborted) return;
        setData(result);
        if (inProgress?.(result)) timer = window.setTimeout(update, 2000);
      } catch (error) {
        if (controller.signal.aborted) return;
        setData(null);
        setError(describeError(error));
      } finally {
        if (!controller.signal.aborted) setIsLoading(false);
      }
    }

    setIsLoading(true);
    setError("");
    void update();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [load, revision, inProgress, describeError]);

  const reload = useCallback(() => setRevision(key => key + 1), []);
  return { data, isLoading, error, reload };
}
