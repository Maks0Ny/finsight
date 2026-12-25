import { ApiError } from "../../../shared/api/ApiError";

export const ORGANIZATION_CREATE_ERRORS = {
    unauthorized:
        "Сессия завершена. Войдите в аккаунт снова",

    forbidden:
        "У вас недостаточно прав для создания организаций",

    slugExists:
        "Такой короткий адрес уже занят. Выберите другой.",

    invalidData:
        "Проверьте название и короткий адрес организации.",

    serverUnavailable:
        "Сервер временно недоступен",

    unknown:
        "Не удалось создать организацию",
} as const


export function getOrganizationCreateError(
    error: unknown,
): string {
    if (error instanceof TypeError) return ORGANIZATION_CREATE_ERRORS.serverUnavailable;
    if (!(error instanceof ApiError)) {
        return ORGANIZATION_CREATE_ERRORS.unknown;
    }

    if (error.status === 401) {
        return ORGANIZATION_CREATE_ERRORS.unauthorized;
    }

    if (error.status === 403) {
        return ORGANIZATION_CREATE_ERRORS.forbidden;
    }

    if (error.status === 409) {
        return ORGANIZATION_CREATE_ERRORS.slugExists;
    }

    if (error.status === 422) {
        return ORGANIZATION_CREATE_ERRORS.invalidData;
    }

    if (error.status >= 500) {
        return ORGANIZATION_CREATE_ERRORS.serverUnavailable;
    }

    return ORGANIZATION_CREATE_ERRORS.unknown;
}
