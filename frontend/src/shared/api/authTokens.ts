import type { LoginResponse } from "../../features/auth/login/login.types";

const ACCESS_TOKEN_KEY = "access_token";
const REFRESH_TOKEN_KEY = "refresh_token";

export function saveAuthTokens(
  tokens: LoginResponse,
  remember: boolean,
) {
  const storage = remember ? localStorage : sessionStorage;
  const otherStorage = remember ? sessionStorage : localStorage;

  storage.setItem(ACCESS_TOKEN_KEY, tokens.access_token);
  storage.setItem(REFRESH_TOKEN_KEY, tokens.refresh_token);

  otherStorage.removeItem(ACCESS_TOKEN_KEY);
  otherStorage.removeItem(REFRESH_TOKEN_KEY);
}

export function getAccessToken(): string | null {
  return (
    sessionStorage.getItem(ACCESS_TOKEN_KEY) ??
    localStorage.getItem(ACCESS_TOKEN_KEY)
  );
}

export function getRefreshToken(): string | null {
  const storage = sessionStorage.getItem(ACCESS_TOKEN_KEY) ? sessionStorage : localStorage;
  return storage.getItem(REFRESH_TOKEN_KEY);
}

export function isRemembered(): boolean {
  return !sessionStorage.getItem(ACCESS_TOKEN_KEY) && !!localStorage.getItem(ACCESS_TOKEN_KEY);
}

export function clearAuthTokens() {
  sessionStorage.removeItem(ACCESS_TOKEN_KEY);
  sessionStorage.removeItem(REFRESH_TOKEN_KEY);
  localStorage.removeItem(ACCESS_TOKEN_KEY);
  localStorage.removeItem(REFRESH_TOKEN_KEY);
  localStorage.removeItem("selected_organization_id");
}
