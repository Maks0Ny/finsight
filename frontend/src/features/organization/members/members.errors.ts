import { ApiError } from "../../../shared/api/ApiError";

export function getMembersError(error: unknown, adding = false) {
  if (error instanceof ApiError) {
    if (error.status === 403) return "Недостаточно прав для этого действия";
    if (error.status === 404) return adding ? "Пользователь или организация не найдены" : "Организация не найдена";
    if (error.status === 409) return "Пользователь уже состоит в организации";
    if (error.status === 422) return "Проверьте ID и роль пользователя";
  }
  return adding ? "Не удалось добавить участника. Повторите попытку." : "Не удалось загрузить список участников.";
}
