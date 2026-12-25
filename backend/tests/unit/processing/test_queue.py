import runpy
import sys
from unittest.mock import Mock

import pytest
from redis.exceptions import RedisError

from backend.app import worker
from backend.app.processing import queue


def test_worker_heartbeat_and_queue_status(monkeypatch):
    client = Mock()
    stop = Mock()
    stop.is_set.side_effect = [False, True]
    monkeypatch.setattr(worker, "redis", client)
    monkeypatch.setattr(queue, "redis", client)
    monkeypatch.setattr(queue.settings, "worker_enabled", True)
    worker.heartbeat(stop)
    client.set.assert_called_once_with(queue.HEARTBEAT, "1", ex=30)
    pipeline = Mock()
    pipeline.execute.return_value = [1, 4]
    client.pipeline.return_value.__enter__ = Mock(return_value=pipeline)
    client.pipeline.return_value.__exit__ = Mock(return_value=False)
    assert queue.worker_status() == {"enabled": True, "worker": True, "redis": True, "queued": 4}


def test_worker_ignores_invalid_messages(monkeypatch):
    client = Mock()
    client.blpop.side_effect = [
        ("tasks", "unknown:1"), ("tasks", "report:-1"), ("tasks", "import:abc"),
        None, ("tasks", "report:１２"), ("tasks", "import:1234567890123456789"),
        ("tasks", "experiment:8"), KeyboardInterrupt,
    ]
    run = Mock()
    monkeypatch.setattr(worker.settings, "worker_enabled", True)
    monkeypatch.setattr(worker, "redis", client)
    monkeypatch.setattr(worker, "run_job", run)
    monkeypatch.setattr(worker, "recover_jobs", Mock())
    worker.main()
    run.assert_called_once_with("experiment", 8)


def test_heartbeat_resumes_after_redis_outage(monkeypatch):
    stop = Mock()
    stop.is_set.side_effect = [False, False, True]
    client = Mock()
    client.set.side_effect = [RedisError(), True]
    monkeypatch.setattr(worker, "redis", client)

    worker.heartbeat(stop)

    assert client.set.call_count == 2
    client.set.assert_called_with(queue.HEARTBEAT, "1", ex=30)


def test_worker_retries_after_connection_error(monkeypatch):
    client = Mock()
    client.blpop.side_effect = [RedisError(), ("tasks", "report:7"), KeyboardInterrupt]
    stop = Mock()
    run = Mock()
    monkeypatch.setattr(worker.settings, "worker_enabled", True)
    monkeypatch.setattr(worker, "redis", client)
    monkeypatch.setattr(worker, "Event", Mock(return_value=stop))
    monkeypatch.setattr(worker, "Thread", Mock())
    monkeypatch.setattr(worker, "recover_jobs", Mock())
    monkeypatch.setattr(worker, "run_job", run)

    worker.main()

    stop.wait.assert_called_once_with(3)
    run.assert_called_once_with("report", 7)
    stop.set.assert_called_once()


def test_worker_entrypoint_refuses_synchronous_mode(monkeypatch):
    monkeypatch.setattr(worker.settings, "worker_enabled", False)
    # Как при python -m, модуль загружается заново в роли __main__.
    monkeypatch.delitem(sys.modules, worker.__name__)
    with pytest.raises(SystemExit, match="WORKER_ENABLED=false"):
        runpy.run_module(worker.__name__, run_name="__main__")
