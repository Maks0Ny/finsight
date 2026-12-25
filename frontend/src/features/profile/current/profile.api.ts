import type { User } from "../../../entities/user/user.types";
import { httpClient } from "../../../shared/api/httpClient";

export function getCurrentUser(signal?: AbortSignal) {
  return httpClient<User>("/users/read_me", { signal });
}

export function updateProfile(data: Pick<User, "name" | "second_name" | "middle_name">) {
  return httpClient<User>("/users/read_me", { method: "PATCH", body: JSON.stringify(data) });
}

export function changePassword(current_password: string, new_password: string) {
  return httpClient<void>("/users/change-password", {
    method: "POST",
    body: JSON.stringify({ current_password, new_password }),
  });
}
