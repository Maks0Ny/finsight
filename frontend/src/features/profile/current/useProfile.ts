import { useEffect, useState } from "react";
import type { User } from "../../../entities/user/user.types";
import { getCurrentUser } from "./profile.api";

export function useProfile() {
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState("");
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    setError("");
    getCurrentUser(controller.signal)
      .then(result => {
        if (!controller.signal.aborted) setUser(result);
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setError("Не удалось загрузить профиль. Проверьте подключение к серверу.");
        }
      });
    return () => controller.abort();
  }, [refreshKey]);

  return { user, setUser, error, reload: () => setRefreshKey(key => key + 1) };
}
