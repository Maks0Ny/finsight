import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.health.router import router as health_router
from backend.app.users.router import router as user_router
from backend.app.auth.router import router as auth_router
from backend.app.organizations.router import router as organization_router
from backend.app.datasets.router import router as dataset_router
from backend.app.processing.router import router as processing_router
from backend.app.core.errors import AppError, ErrorResponse

logger = logging.getLogger(__name__)

app = FastAPI(
    title="FinSight API",
    version="1.1",
    description=(
        "Создайте пользователя и войдите через /auth/login. В Authorize вставьте access_token. "
        "Выберите организацию, загрузите CSV или XML и дождитесь ready. Для экспериментов и отчётов "
        "проверяйте status по полученному id до succeeded или failed."
    ),
    responses={500: {"model": ErrorResponse, "description": "Ошибка сервера"}},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    # Не записываем токены, параметры фильтров и содержимое форм.
    response = await call_next(request)
    logger.info("%s %s %s", request.method, request.url.path, response.status_code)
    return response


# Ответы, общие для маршрутов одного раздела в документации FastAPI.
auth_errors = {401: {"model": ErrorResponse, "description": "Ошибка входа или истёк срок действия токена"}}
user_errors = {
    **auth_errors,
    404: {"model": ErrorResponse, "description": "Запись не найдена"},
    409: {"model": ErrorResponse, "description": "Запись существует или задача ещё не завершена"},
}
org_errors = {
    **user_errors,
    403: {"model": ErrorResponse, "description": "Недостаточно прав в организации"},
}

app.include_router(health_router)
app.include_router(user_router, responses=user_errors)
app.include_router(auth_router, responses=auth_errors)
app.include_router(organization_router, responses=org_errors)
app.include_router(dataset_router, responses=org_errors)
app.include_router(processing_router, responses=org_errors)


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    # FastAPI по умолчанию включает исходные значения полей, в том числе пароли.
    errors = [{key: item[key] for key in ("loc", "type", "msg")} for item in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception):
    logger.error("Ошибка %s на %s", type(exc).__name__, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
