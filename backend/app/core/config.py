from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ROOT = Path(__file__).resolve().parents[3]

# Читает настройки из переменных окружения и .env в корне проекта.
class Settings(BaseSettings):
    dp_host: str = "localhost"
    dp_port: int = 5432
    dp_user: str = "postgres"
    dp_password: str = "postgres"
    dp_name: str = "postgres"

    auth_secret_key: str
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    redis_url: str = "redis://127.0.0.1:6379/0"
    worker_enabled: bool = True
    max_csv_mb: int = 400
    raw_directory: Path = ROOT / "ml" / "data" / "raw"
    report_directory: Path = ROOT / "storage" / "reports"

    model_config = SettingsConfigDict(
        env_file=ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Метод для создания URL подключения к базе данных PostgreSQL
    def db_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.dp_user,
            password=self.dp_password,
            host=self.dp_host,
            port=self.dp_port,
            database=self.dp_name,
        )


settings = Settings()
