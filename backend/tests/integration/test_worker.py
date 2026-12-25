from contextlib import contextmanager
from unittest.mock import Mock

import pytest
from redis.exceptions import ConnectionError
from sqlalchemy import func, select, text

from backend.app import worker
from backend.app.core.config import settings
from backend.app.database.session import get_session
from backend.app.main import app
from backend.app.processing import queue
from backend.app.processing.models import Prediction, Transaction
from backend.tests.integration.helpers import new_organization, new_user, upload


def test_recover_queue_after_outage_and_ignore_duplicates(client, monkeypatch):
    _, owner = new_user(client, "jobs")
    org = new_organization(client, owner, "company")
    unavailable = Mock()
    unavailable.rpush.side_effect = unavailable.pipeline.side_effect = ConnectionError("Offline")
    assert client.get("/health/worker").json()["enabled"] is False
    monkeypatch.setattr(settings, "worker_enabled", True)
    monkeypatch.setattr(queue, "redis", unavailable)
    assert not client.get("/health/worker").json()["redis"]

    # Используем ту же временную схему, что и TestClient, без отдельного процесса.
    session_factory = contextmanager(app.dependency_overrides[get_session])
    monkeypatch.setattr(worker, "SessionLocal", session_factory)

    def perform(kind, record_id):
        with session_factory() as session:
            worker.execute(session, kind, record_id)

    monkeypatch.setattr(worker, "run_job", perform)
    dataset = upload(client, org, owner, b"amount,category,is_fraud\n" + b"1,A,0\n50,B,1\n" * 10)
    base = org + f"/datasets/{dataset['id']}"
    unavailable.rpush.assert_called_once_with(queue.QUEUE, f"import:{dataset['id']}")
    assert dataset["status"] == "uploaded"
    assert client.patch(base + "/archive", headers=owner, json={"archived": True}).status_code == 409
    worker.recover_jobs()
    perform("import", dataset["id"])
    assert client.get(base, headers=owner).json()["attempt_number"] == 1
    assert client.get(base, headers=owner).json()["imported_rows"] == 20

    args = {"model_type": "decision_tree"}
    job = client.post(base + "/experiments", headers=owner, json=args).json()
    again = client.post(base + "/experiments", headers=owner, json=args).json()
    assert job["status"] == "pending" and again["id"] == job["id"]
    path = base + f"/experiments/{job['id']}"
    assert client.get(path + "/predictions", headers=owner).status_code == 409
    assert client.patch(base + "/archive", headers=owner, json={"archived": True}).status_code == 409
    worker.recover_jobs()
    perform("experiment", job["id"])
    assert client.get(path, headers=owner).json()["prediction_rows"] == 20
    with session_factory() as session:
        assert session.scalar(select(func.count()).select_from(Transaction)) == 20
        assert session.scalar(select(func.count()).select_from(Prediction)) == 20

    report = client.post(base + "/reports", headers=owner, json={"report_type": "transactions"}).json()
    file = base + f"/reports/{report['id']}/download"
    assert client.get(file, headers=owner).status_code == 409
    worker.recover_jobs()
    assert client.get(file, headers=owner).status_code == 200
    assert unavailable.rpush.call_count == 3


def test_failed_training_and_report_hide_internal_details(client, monkeypatch, tmp_path):
    _, owner = new_user(client, "processing")
    org = new_organization(client, owner, "company")
    data = upload(client, org, owner, b"amount,category\n1,A\n2,B\n")
    base = org + f"/datasets/{data['id']}"
    monkeypatch.setattr(settings, "worker_enabled", True)
    monkeypatch.setattr(queue, "redis", Mock())
    model = client.post(base + "/experiments", headers=owner, json={}).json()
    report = client.post(base + "/reports", headers=owner, json={"report_type": "transactions"}).json()
    failure = OSError("Internal path must be hidden")
    monkeypatch.setattr(worker.service, "export_csv", Mock(side_effect=failure))
    for session in app.dependency_overrides[get_session]():
        worker.execute(session, "experiment", model["id"])
        worker.execute(session, "report", report["id"])
    result = client.get(base + f"/experiments/{model['id']}", headers=owner).json()
    assert result["status"] == "failed" and "10" in result["error_message"]
    result = client.get(base + f"/reports/{report['id']}", headers=owner).json()
    assert result["status"] == "failed" and "Internal path" not in result["error_message"]
    assert not list(tmp_path.rglob("*.part"))

def test_resume_interrupted_import(client, monkeypatch):
    _, owner = new_user(client, "interrupted")
    org = new_organization(client, owner, "company")
    monkeypatch.setattr(settings, "worker_enabled", True)
    monkeypatch.setattr(queue, "redis", Mock())
    dataset = upload(client, org, owner, b"amount,category\n1,A\n2,B\n3,C\n4,D\n")
    base = org + f"/datasets/{dataset['id']}"
    save_batch = worker.service.save_batch

    def stop_after_commit(session, record, rows):
        save_batch(session, record, rows)
        raise KeyboardInterrupt

    # Остановка процесса после первой сохранённой партии из двух строк.
    session_factory = contextmanager(app.dependency_overrides[get_session])
    monkeypatch.setattr(worker.service, "BATCH_SIZE", 2)
    monkeypatch.setattr(worker.service, "save_batch", stop_after_commit)
    with session_factory() as session, pytest.raises(KeyboardInterrupt):
        worker.execute(session, "import", dataset["id"])
    interrupted = client.get(base, headers=owner).json()
    assert interrupted["status"] == "importing" and interrupted["imported_rows"] == 2
    assert client.get(base + "/transactions", headers=owner).status_code == 409

    monkeypatch.setattr(worker.service, "save_batch", save_batch)
    with session_factory() as session:
        worker.execute(session, "import", dataset["id"])
    done = client.get(base, headers=owner).json()
    assert done["status"] == "ready" and done["attempt_number"] == 2
    page = client.get(base + "/transactions", headers=owner).json()
    assert [row["source_row_number"] for row in page["items"]] == [2, 3, 4, 5]

def test_only_one_worker_can_hold_a_task_between_commits(client, monkeypatch):
    # Два независимых соединения к тестовой БД. Данные не записываем.
    session_factory = contextmanager(app.dependency_overrides[get_session])
    calls = []

    def interrupted_by_second_worker(session, kind, record_id):
        calls.append(record_id)
        session.commit()
        if len(calls) == 1:
            worker.run_job(kind, record_id)

    with session_factory() as session:
        monkeypatch.setattr(worker, "engine", session.get_bind().engine)
        monkeypatch.setattr(worker, "execute", interrupted_by_second_worker)
        worker.run_job("experiment", 987654321)
        assert calls == [987654321]
        # После обработки блокировка свободна и для другого соединения.
        assert session.scalar(text(
            "SELECT pg_try_advisory_xact_lock(hashtextextended('finsight:experiment:987654321', 0))"
        ))
