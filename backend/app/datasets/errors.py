from ..core.errors import AppError


class InvalidDatasetFileError(AppError):
    status_code = 422
    detail = "Проверьте название датасета и выберите непустой файл CSV или XML."


class DatasetFileTooLargeError(AppError):
    status_code = 413
    detail = "Размер файла превышает ограничение сервера."
    
    
class DatasetNotFoundError(AppError):
    status_code = 404
    detail = "Dataset not found"


class DatasetBusyError(AppError):
    status_code = 409
    detail = "Дождитесь окончания обработки, чтобы отправить датасет в архив."
