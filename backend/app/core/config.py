"""Konfiguracia aplikacie z prostredia / .env (kap. 3.3). Bez FastAPI importov."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from urllib.parse import urlsplit

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/core/config.py -> koren projektu
PROJECT_ROOT = Path(__file__).resolve().parents[3]

SECRET_KEY_PLACEHOLDER = "change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Prazdne = default <data_dir>/meal_planner.db (absolutne, ukotvene na PROJECT_ROOT).
    database_url: str = ""
    app_env: Literal["local", "test", "production"] = "local"
    secret_key: str = SECRET_KEY_PLACEHOLDER
    session_cookie_secure: bool = False
    cors_origins: str = "http://localhost:5173"
    data_dir: str = "./data"
    xml_data_dir: str = "./data/xml"
    ai_provider: str = "none"
    ai_api_key: str = Field(default="", repr=False)
    wolt_automation_enabled: bool = False
    playwright_headless: bool = True
    public_base_url: str = ""
    port: int = 8000
    session_cookie_name: str = "mp_session"
    session_ttl_hours: int = Field(default=168, ge=1, le=720)
    login_max_attempts: int = Field(default=5, ge=1)
    login_window_seconds: int = Field(default=900, ge=1)
    login_lockout_seconds: int = Field(default=900, ge=1)

    @field_validator("session_cookie_name")
    @classmethod
    def _valid_cookie_name(cls, v: str) -> str:
        if not v or any(c.isspace() or c in ';=,"' for c in v) or not v.isascii():
            raise ValueError(
                "SESSION_COOKIE_NAME musi byt neprazdny ASCII retazec bez medzier "
                "a znakov ; = , \"."
            )
        return v

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def allowed_origins(self) -> set[str]:
        """Normalizovane originy (scheme://host[:port]) z CORS_ORIGINS a PUBLIC_BASE_URL."""
        result: set[str] = set()
        for raw in [*self.cors_origins_list, self.public_base_url.strip()]:
            if not raw:
                continue
            parts = urlsplit(raw)
            if parts.scheme in ("http", "https") and parts.netloc:
                result.add(f"{parts.scheme.lower()}://{parts.netloc.lower()}")
        return result

    @property
    def data_dir_path(self) -> Path:
        """Absolutna cesta DATA_DIR; relativna sa vztahuje na PROJECT_ROOT, nie na cwd."""
        p = Path(self.data_dir).expanduser()
        return p if p.is_absolute() else (PROJECT_ROOT / p).resolve()

    @model_validator(mode="after")
    def _default_database_url(self) -> "Settings":
        if not self.database_url.strip():
            self.database_url = f"sqlite:///{(self.data_dir_path / 'meal_planner.db').as_posix()}"
        return self

    @model_validator(mode="after")
    def _reject_placeholder_secret_in_production(self) -> "Settings":
        if self.app_env == "production" and self.secret_key in ("", SECRET_KEY_PLACEHOLDER):
            raise ValueError(
                "SECRET_KEY musi byt v produkcii (APP_ENV=production) nastaveny "
                "na vlastnu nahodnu hodnotu, nie placeholder."
            )
        return self

    @model_validator(mode="after")
    def _require_secure_cookie_in_production(self) -> "Settings":
        if self.app_env == "production" and self.session_cookie_secure is False:
            raise ValueError(
                "SESSION_COOKIE_SECURE musi byt v produkcii (APP_ENV=production) "
                "nastavena na true."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
