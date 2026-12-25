import os
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from backend.app.core.config import ROOT, settings


def test_upgrade_from_empty_database_matches_models(monkeypatch):
    database = os.getenv("FINSIGHT_TEST_DB")
    if not database:
        pytest.skip("Не задана FINSIGHT_TEST_DB")

    # Одна из ранних миграций обращается к public.users напрямую.
    # Поэтому создаём отдельную одноразовую БД, а не только схему.
    engine = create_engine(settings.db_url().set(database=database), isolation_level="AUTOCOMMIT")
    name = "test_alembic_" + uuid4().hex
    config = Config()
    config.set_main_option("script_location", str(ROOT / "alembic"))
    monkeypatch.setattr(settings, "dp_name", name)

    with engine.connect() as admin:
        if not admin.scalar(text("SELECT rolcreatedb OR rolsuper FROM pg_roles WHERE rolname = current_user")):
            pytest.skip("Для проверки миграций нужна роль PostgreSQL с CREATEDB")
        admin.exec_driver_sql(f"CREATE DATABASE {name} TEMPLATE template0")
        try:
            command.upgrade(config, "head")
            command.check(config)
            command.downgrade(config, "-1")
            command.upgrade(config, "head")
            command.check(config)
        finally:
            admin.exec_driver_sql(f"DROP DATABASE {name}")
