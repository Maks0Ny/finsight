"""В Redis передаём только тип задачи и ID. Данные и статусы остаются в БД."""

import logging

from redis import Redis
from redis.backoff import NoBackoff
from redis.exceptions import RedisError
from redis.retry import Retry
from sqlalchemy.orm import Session

from ..core.config import settings

logger = logging.getLogger(__name__)
QUEUE = f"finsight:{settings.dp_name}:tasks"
HEARTBEAT = QUEUE + ":worker"
redis = Redis.from_url(
    settings.redis_url, decode_responses=True, socket_connect_timeout=1, socket_timeout=5,
    retry=Retry(NoBackoff(), 0),
)


def submit(session: Session, kind: str, record):
    # Воркер должен видеть задание к моменту получения сообщения.
    session.commit()
    if not settings.worker_enabled:
        from ..worker import execute
        execute(session, kind, record.id)
        return record
    try:
        redis.rpush(QUEUE, f"{kind}:{record.id}")
    except RedisError:
        # После сбоя воркер подберёт незавершённые записи из PostgreSQL.
        logger.warning("Redis недоступен. Задача %s:%s сохранена в БД", kind, record.id)
    return record


def worker_status():
    if not settings.worker_enabled:
        return {"enabled": False, "redis": False, "worker": False, "queued": 0}
    try:
        with redis.pipeline(transaction=False) as requests:
            requests.exists(HEARTBEAT)
            requests.llen(QUEUE)
            alive, queued = requests.execute()
        return {"enabled": True, "redis": True, "worker": bool(alive), "queued": queued}
    except RedisError:
        return {"enabled": True, "redis": False, "worker": False, "queued": None}
