from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.health.router import router as health_router
from backend.app.users.router import router as user_router
from backend.app.auth.router import router as auth_router
from backend.app.organizations.router import router as organization_router
from backend.app.datasets.router import router as dataset_router
from backend.app.users.errors import AppError


app = FastAPI(title="API")

app.add_middleware(
    # Разрешает frontend обращаться к backend
    CORSMiddleware,
    # Адреса, которым разрешено обращаться к API
    allow_origins=["http://localhost:5173"],
    # Разрешает передачу cookie и данных авторизации
    allow_credentials=True,
    # Разрешает GET, POST, PUT, PATCH, DELETE и другие методы
    allow_methods=["*"],
    # Разрешает заголовки
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    print("Запрос:", request.method, request.url.path)

    # Передаём запрос нужному роуту и получаем ответ
    response = await call_next(request)

    print("Статус:", response.status_code)
    return response


app.include_router(health_router)
app.include_router(user_router)
app.include_router(auth_router)
app.include_router(organization_router)
app.include_router(dataset_router)


@app.exception_handler(AppError) # если возникает эта ошибка, то вызываем обработчик
async def handle_app_error(
    request: Request, 
    exc: AppError
):
    print(
        "Ошибка:",
        request.method,
        request.url.path,
        exc.detail,
    )
    
    return JSONResponse(
        status_code = exc.status_code,
        content={"detail": exc.detail}
    )
    

@app.exception_handler(Exception)
async def handle_unexpected_error(
    exc: Exception,
):
    print("Неожиданная ошибка:", repr(exc))

    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )