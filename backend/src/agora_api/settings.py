from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AGORA_", env_file=".env", extra="ignore")

    env: str = "development"
    database_url: str = "postgresql+psycopg://agora_app:change-me@127.0.0.1:5432/agora"
    api_prefix: str = "/api/v1"
    allowed_origins: list[str] = ["http://localhost:5173"]
    report_evidence_dir: Path = Path("var/private/report-evidence")
    setup_secret: str = ""


settings = Settings()
