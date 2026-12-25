from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AGORA_", env_file=".env", extra="ignore")

    env: str = "development"
    database_url: str = "postgresql+psycopg://agora_app:change-me@127.0.0.1:5432/agora"
    migration_database_url: str | None = None
    migration_role: str | None = None
    api_prefix: str = "/api/v1"
    allowed_origins: list[str] = ["http://localhost:5173"]
    report_evidence_dir: Path = Path("var/private/report-evidence")
    school_card_dir: Path = Path("var/private/school-cards")
    setup_secret: str = ""
    attachment_dir: Path = Path("var/private/attachments")
    mobile_update_dir: Path = Path("/var/lib/agora/mobile-updates")
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = "noreply@agora.local"
    smtp_starttls: bool = True
    public_web_url: str = "http://localhost:5173"
    ice_servers_json: str = '[{"urls":"stun:stun.l.google.com:19302"}]'
    two_factor_encryption_key: str = ""
    ip_ban_secret: str = ""
    trusted_proxy_ips: str = "127.0.0.1,::1"


settings = Settings()
