import { clearAuthTokens, getRefreshToken } from "../../../shared/api/authTokens";
import { httpClient } from "../../../shared/api/httpClient";

export async function logoutUser() {
  const refreshToken = getRefreshToken();
  clearAuthTokens();

  if (!refreshToken) return;
  await httpClient<void>("/auth/logout", {
    method: "POST",
    body: JSON.stringify({ refresh_token: refreshToken }),
    signal: AbortSignal.timeout(5000),
  });
}
