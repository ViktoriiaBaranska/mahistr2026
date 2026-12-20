"""Settings from environment / .env (pydantic-settings). See backend/.env.example."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(PROJECT_DIR / ".env", BACKEND_DIR / ".env"), extra="ignore")

    app_name: str = "FoodEstimation API"
    environment: str = "dev"                      # dev | prod | test
    database_url: str = "mysql+pymysql://foodest:foodest@localhost:3307/foodest?charset=utf8mb4"

    secret_key: str = "change-me-in-.env"
    access_token_minutes: int = 60 * 24 * 7
    verify_token_hours: int = 48
    require_email_verification: bool = True

    cors_origins: list[str] = ["http://localhost:5173", "http://localhost:3000"]
    frontend_url: str = "http://localhost:5173"

    storage_dir: Path = PROJECT_DIR / "data" / "uploads"
    max_upload_mb: int = 15

    # SMTP (optional). If smtp_host is empty, verification links are only logged (dev).
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""

    # ML pipeline
    ml_enabled: bool = True
    ml_config: Path = PROJECT_DIR / "ml" / "configs" / "default.yaml"
    ml_preload: bool = False                      # load models at startup instead of on the first request
    hf_offline: bool = True                       # use only the local HuggingFace cache (no metadata requests at start);
                                                  # set HF_OFFLINE=false once to download a new model


@lru_cache
def get_settings() -> Settings:
    return Settings()
