"""Запускать с FINSIGHT_TEST_DB, указывающей на отдельную БД PostgreSQL."""

import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.database.base import Base
from backend.app.database.session import get_session
from backend.app.datasets import service
from backend.app.main import app
from backend.app.processing import reports


@pytest.fixture
def client(tmp_path, monkeypatch):
    database = os.getenv("FINSIGHT_TEST_DB")
    if not database:
        pytest.skip("Не задана FINSIGHT_TEST_DB")
    engine = create_engine(settings.db_url().set(database=database))
    monkeypatch.setattr(service, "RAW_DIRECTORY", tmp_path)
    monkeypatch.setattr(reports, "REPORT_DIRECTORY", tmp_path / "reports")
    monkeypatch.setattr(settings, "worker_enabled", False)

    # Схема живёт только до rollback. Даже commit внутри сервиса закрывает
    # лишь savepoint и не затрагивает существующие таблицы.
    with engine.connect() as connection:
        transaction = connection.begin()
        schema = "test_" + uuid4().hex
        connection.execute(text(f"CREATE SCHEMA {schema}"))
        connection.execute(text(f"SET LOCAL search_path TO {schema}"))
        Base.metadata.create_all(connection)

        def test_session():
            with Session(bind=connection, expire_on_commit=False, autoflush=False,
                         join_transaction_mode="create_savepoint") as session:
                yield session

        app.dependency_overrides[get_session] = test_session
        try:
            with TestClient(app) as test_client:
                yield test_client
        finally:
            app.dependency_overrides.pop(get_session)
            transaction.rollback()
    engine.dispose()
