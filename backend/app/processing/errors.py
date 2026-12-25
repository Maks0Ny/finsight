from ..core.errors import AppError


class DatasetNotReadyError(AppError):
    status_code = 409
    detail = "Импорт датасета ещё не завершён"


class InvalidFiltersError(AppError):
    status_code = 422
    detail = "Начало периода не может быть позже его окончания"


class InvalidDataError(AppError):
    status_code = 422

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class AnalysisNotFoundError(AppError):
    status_code = 404
    detail = "Результат не найден в выбранном датасете."


class AnalysisNotReadyError(AppError):
    status_code = 409
    detail = "Результат пока недоступен. Проверьте статус задачи."


class RateUnavailableError(AppError):
    status_code = 503
    detail = "Не удалось получить официальный курс. Повторите попытку позднее."
