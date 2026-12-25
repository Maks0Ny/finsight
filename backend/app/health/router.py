from fastapi import APIRouter
from pydantic import BaseModel
from ..core.config import settings
from ..processing.queue import worker_status

router = APIRouter(prefix="/health", tags=["Health"])


# endpoint для проверки работоспособности сервиса
@router.get("")
def health() -> dict[str, str]:
    return {"status": "ok"}


class WorkerStatus(BaseModel):
    enabled: bool
    redis: bool
    worker: bool
    queued: int | None
    max_csv_mb: int


@router.get("/worker", response_model=WorkerStatus)
def worker_health():
    return {**worker_status(), "max_csv_mb": settings.max_csv_mb}
