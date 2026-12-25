import { ApiError } from "./ApiError";
import {
  clearAuthTokens,
  getAccessToken,
  getRefreshToken,
  isRemembered,
  saveAuthTokens,
} from "./authTokens";
import type { LoginResponse } from "../../features/auth/login/login.types";

const API_BASE_URL = "/api";

// Сервер заменяет refresh-токен при каждом использовании.
// Одновременные запросы должны дождаться одного и того же обновления.
let refreshRequest: { token: string; result: Promise<string | null> } | null = null;

async function refreshSession(): Promise<string | null> {
  const refreshToken = getRefreshToken();
  if (!refreshToken) return null;

  const remember = isRemembered();
  const response = await fetch(API_BASE_URL + "/auth/refresh", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  });

  if (response.status === 401) return null;
  if (!response.ok) throw new ApiError("Ошибка обновления сессии", response.status);

  const tokens: LoginResponse = await response.json();
  // Не восстанавливаем сессию, если за время запроса пользователь вышел.
  if (getRefreshToken() !== refreshToken) return null;
  saveAuthTokens(tokens, remember);
  return tokens.access_token;
}

async function renewToken(token: string) {
  // Запоздалый 401 может повторить запрос только с обновлением своей сессии.
  // После выхода и входа в другой аккаунт повторять отправку формы нельзя.
  if (refreshRequest?.token !== token) {
    if (getAccessToken() !== token) return null;
    refreshRequest = { token, result: refreshSession() };
  }
  try {
    const updated = await refreshRequest.result;
    return getAccessToken() === updated ? updated : null;
  } catch (error) {
    if (refreshRequest?.token === token) refreshRequest = null;
    throw error;
  }
}

export async function httpClient<T>(
  path: string,
  options: RequestInit = {},
  responseType: "json" | "blob" = "json",
): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const isPublic = path.startsWith("/auth/") || path === "/users/create";
  const token = isPublic ? null : getAccessToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  function send() {
    return fetch(API_BASE_URL + path, { ...options, headers });
  }

  let response = await send();
  if (response.status === 401 && token && !options.signal?.aborted) {
    const renewedToken = await renewToken(token);
    if (renewedToken) {
      headers.set("Authorization", `Bearer ${renewedToken}`);
      response = await send();
    }
    if (response.status === 401 && getAccessToken() === (renewedToken ?? token)) {
      clearAuthTokens();
      window.location.replace("/login?expired=1");
    }
  }

  if (response.ok && responseType === "blob") return await response.blob() as T;
  const data = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError("Ошибка запроса", response.status, data);
  if (response.status !== 204 && data === null) {
    throw new ApiError("Сервер вернул некорректный ответ", 502);
  }
  return data as T;
}
