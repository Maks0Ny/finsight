import { ApiError } from "../../../shared/api/ApiError";

export const ORGANIZATION_LIST_ERRORS = {
  unauthorized:
    "Сессия завершена. Войдите в аккаунт снова",

  forbidden:
    "У вас недостаточно прав для просмотра организаций",

  serverUnavailable:
    "Сервер временно недоступен",

  unknown:
    "Не удалось получить список организаций",
} as const


export function getOrganizationListError(
  error: unknown,
): string {
  if (error instanceof TypeError) return ORGANIZATION_LIST_ERRORS.serverUnavailable;
  if (!(error instanceof ApiError)) {
    return ORGANIZATION_LIST_ERRORS.unknown;
  }

  if (error.status === 401) {
    return ORGANIZATION_LIST_ERRORS.unauthorized;
  }

  if (error.status === 403) {
    return ORGANIZATION_LIST_ERRORS.forbidden;
  }

  if (error.status >= 500) {
    return ORGANIZATION_LIST_ERRORS.serverUnavailable;
  }

  return ORGANIZATION_LIST_ERRORS.unknown;
}
