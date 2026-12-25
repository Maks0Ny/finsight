"""Запуск из корня проекта через python -m backend.app.worker."""

import logging
from datetime import datetime, timezone
from threading import Event, Thread
from time import monotonic

from redis.exceptions import RedisError
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .core.config import settings
from .core.errors import AppError
from .database.session import SessionLocal, engine
from .datasets.models import Dataset
from .organizations.repository import record_event
from .processing import experiments, reports, repository, service
from .processing.models import Experiment, Report
from .processing.queue import HEARTBEAT, QUEUE, redis
from .users import models as user_models  # регистрирует таблицу users для внешних ключей

logger = logging.getLogger("finsight.worker")
TASKS = {
    "import": (Dataset, ("uploaded", "validating", "importing"), service.import_dataset),
    "experiment": (Experiment, ("pending", "running"), experiments.train_experiment),
    "report": (Report, ("pending", "running"), reports.build_report),
}


def execute(session: Session, kind: str, record_id: int):
    model, unfinished, handler = TASKS[kind]
    record = session.get(model, record_id, populate_existing=True)
    if record is None or record.status not in unfinished:
        return
    try:
        handler(session, record)
    except Exception as exc:
        # При исключении закрываем текущую транзакцию до записи ошибки.
        # Финансовые данные, SQL-параметры и пути в журнал не передаются.
        session.rollback()
        if kind == "import":
            service.reset_import(session, record)
        if kind == "experiment":
            repository.clear_predictions(session, record)
        record.status = "failed"
        record.completed_at = datetime.now(timezone.utc)
        record.error_message = exc.detail if isinstance(exc, AppError) else "Ошибка обработки. Запустите задачу повторно."
        actor = record.uploaded_by_user_id if kind == "import" else record.created_by_user_id
        record_event(session, record.organization_id, actor, kind + ".failed", record.id)
        session.commit()
        logger.error("%s:%s завершилась с ошибкой %s", kind, record_id, type(exc).__name__)
        if not settings.worker_enabled and isinstance(exc, AppError):
            raise


def run_job(kind: str, record_id: int):
    # Блокировка привязана к соединению PostgreSQL и сохраняется между
    # пакетными commit. При аварийном завершении процесса БД снимет её сама.
    key = {"job": f"finsight:{kind}:{record_id}"}
    with engine.connect() as connection:
        with Session(bind=connection, expire_on_commit=False, autoflush=False) as session:
            locked = session.scalar(text("SELECT pg_try_advisory_lock(hashtextextended(:job, 0))"), key)
            if not locked:
                return
            try:
                execute(session, kind, record_id)
            finally:
                session.rollback()
                session.execute(text("SELECT pg_advisory_unlock(hashtextextended(:job, 0))"), key)
                session.commit()


def recover_jobs():
    # Страхует оба случая — сообщение потеряно до RPUSH или после BLPOP.
    for kind, (model, unfinished, _) in TASKS.items():
        with SessionLocal() as session:
            ids = session.scalars(
                select(model.id).where(model.status.in_(unfinished)).order_by(model.id).limit(50)
            ).all()
        for record_id in ids:
            run_job(kind, record_id)


def heartbeat(stop: Event):
    while not stop.is_set():
        try:
            redis.set(HEARTBEAT, "1", ex=30)
        except RedisError:
            pass
        stop.wait(8)


def main():
    if not settings.worker_enabled:
        raise SystemExit("WORKER_ENABLED=false. Задачи выполняются в FastAPI.")
    logging.basicConfig(level=logging.INFO)
    stop = Event()
    thread = Thread(target=heartbeat, args=(stop,), daemon=True)
    thread.start()
    logger.info("Воркер запущен. Очередь %s", QUEUE)
    next_check = 0
    try:
        while True:
            try:
                if monotonic() >= next_check:
                    recover_jobs()
                    next_check = monotonic() + 15
                item = redis.blpop(QUEUE, timeout=2)
                if item:
                    kind, _, value = item[1].partition(":")
                    if kind in TASKS and value.isascii() and value.isdigit() and len(value) <= 18:
                        run_job(kind, int(value))
            except (RedisError, SQLAlchemyError) as exc:
                logger.warning("Нет связи с сервисом (%s), повтор через 3 с", type(exc).__name__)
                stop.wait(3)
    except KeyboardInterrupt:
        logger.info("Воркер остановлен")
    finally:
        stop.set()
        thread.join(timeout=2)


if __name__ == "__main__":
    main()
