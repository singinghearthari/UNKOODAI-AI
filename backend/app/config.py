"""Environment and model configuration for UNKOODA AI backend."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    """Typed environment settings loaded from `.env` or environment variables."""

    model_config = SettingsConfigDict(
        env_file=(
            str(BACKEND_DIR / ".env"),
            str(REPO_ROOT / ".env"),
        ),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Google AI / Gemini API & Google ADK
    google_api_key: str = Field(default="")
    google_genai_use_vertexai: bool = Field(default=False)
    google_cloud_project: str = Field(default="")
    google_cloud_location: str = Field(default="asia-south1")

    # Gemini Model Identifiers (configurable via environment)
    gemini_text_model: str = Field(default="gemini-2.5-flash")
    gemini_live_model: str = Field(default="gemini-2.0-flash-live-001")

    # Firebase Admin SDK
    firebase_service_account_path: str = Field(default="")

    # Cloud Text-to-Speech & App Settings
    cloud_tts_enabled: bool = Field(default=True)
    cors_allow_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000")
    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")
    default_vault_id: str = Field(default="demo-family-vault")

    # Security, Upload & Timeout Guardrails
    max_upload_size_bytes: int = Field(default=10 * 1024 * 1024, ge=1024)
    rate_limit_requests_per_minute: int = Field(default=60, ge=1)
    pipeline_timeout_seconds: float = Field(default=45.0, gt=0.0)
    live_connect_timeout_seconds: float = Field(default=15.0, gt=0.0)

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        raw = self.cors_allow_origins.strip()
        if not raw:
            return ["http://localhost:3000"]
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    @property
    def has_google_api_key(self) -> bool:
        """Return True when a non-empty Google Gemini API key is configured."""
        return bool(self.google_api_key and self.google_api_key.strip())

    @property
    def resolved_firebase_credentials_path(self) -> Path | None:
        """Resolve Firebase service account path if configured and present on disk."""
        raw = self.firebase_service_account_path.strip()
        if not raw:
            return None
        candidate = Path(raw).expanduser()
        if not candidate.is_absolute():
            candidate = (BACKEND_DIR / candidate).resolve()
        return candidate if candidate.is_file() else None

    @property
    def has_firebase_credentials(self) -> bool:
        """Return True when Firebase service account JSON exists locally."""
        return self.resolved_firebase_credentials_path is not None

    def export_genai_env(self) -> None:
        """Propagate loaded API key settings to process env for ADK/GenAI SDKs."""
        if self.has_google_api_key and not os.environ.get("GOOGLE_API_KEY"):
            os.environ["GOOGLE_API_KEY"] = self.google_api_key.strip()
        os.environ.setdefault(
            "GOOGLE_GENAI_USE_VERTEXAI",
            "TRUE" if self.google_genai_use_vertexai else "FALSE",
        )
        if self.google_cloud_project:
            os.environ.setdefault("GOOGLE_CLOUD_PROJECT", self.google_cloud_project)
        if self.google_cloud_location:
            os.environ.setdefault("GOOGLE_CLOUD_LOCATION", self.google_cloud_location)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    cfg = Settings()
    cfg.export_genai_env()
    return cfg
