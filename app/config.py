from pathlib import Path
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="APP_", extra="ignore")

    api_key: str = "dev-secret"
    database_url: str = "postgresql+psycopg2://postgres:postgres@db:5432/postgres"
    redis_url: str = "redis://redis:6379/0"
    storage_dir: Path = Path("/data/storage")
    artifact_dir: Path = Path("/data/storage/artifacts")
    ocr_enabled: bool = False

    @field_validator("storage_dir", "artifact_dir", mode="before")
    @classmethod
    def ensure_path(cls, value: Path | str) -> Path:
        path = Path(value)
        path.mkdir(parents=True, exist_ok=True)
        return path


settings = Settings()
