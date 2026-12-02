"""Environment and model configuration for UNKOODA AI backend."""

from __future__ import annotations

import logging
import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]
ROOT_ENV_PATH = REPO_ROOT / ".env"


class Settings(BaseSettings):
    """Typed environment settings loaded from root `.env` or environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_ENV_PATH),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Google AI / Gemini API & Google ADK
    google_api_key: str = Field(default="")
    google_genai_use_vertexai: bool = Field(default=False)
    google_cloud_project: str = Field(default="")
    google_cloud_location: str = Field(default="asia-south1")

    # Gemini Model Identifiers (configurable via root .env)
    gemini_model: str = Field(default="")
    gemini_model_fast: str = Field(default="")
    gemini_model_lite: str = Field(default="")
    gemini_model_live: str = Field(default="")
    gemini_text_model: str = Field(default="gemini-2.5-flash")
    gemini_fallback_text_model: str = Field(default="gemini-2.5-flash")
    gemini_live_model: str = Field(default="gemini-2.0-flash-live-001")
    demo_mode: bool = Field(default=False)

    # Firebase Admin SDK & Local Persistent Vault Store
    firebase_service_account_path: str = Field(default="")
    local_vault_store_path: str = Field(default=str(BACKEND_DIR / "data" / "vaults.json"))

    # Cloud Text-to-Speech & App Settings
    cloud_tts_enabled: bool = Field(default=True)
    cors_origins: str = Field(default="")
    cors_allow_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000")
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)
    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")
    default_vault_id: str = Field(default="demo-family-vault")

    # Security, Upload & Timeout Guardrails
    max_upload_size_bytes: int = Field(default=10 * 1024 * 1024, ge=1024)
    rate_limit_requests_per_minute: int = Field(default=60, ge=1)
    pipeline_timeout_seconds: float = Field(default=45.0, gt=0.0)
    live_connect_timeout_seconds: float = Field(default=15.0, gt=0.0)

    @model_validator(mode="after")
    def _resolve_env_aliases(self) -> "Settings":
        """Map root `.env` keys (`GEMINI_MODEL*`, `CORS_ORIGINS`) cleanly to internal fields."""
        if "gemini_text_model" not in self.model_fields_set:
            resolved_text = (
                self.gemini_model.strip()
                or self.gemini_model_fast.strip()
                or self.gemini_model_lite.strip()
            )
            if resolved_text:
                self.gemini_text_model = resolved_text

        if "gemini_live_model" not in self.model_fields_set:
            resolved_live = self.gemini_model_live.strip()
            if resolved_live:
                self.gemini_live_model = resolved_live

        if "cors_allow_origins" not in self.model_fields_set and self.cors_origins.strip():
            self.cors_allow_origins = self.cors_origins.strip()

        return self

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        raw = self.cors_origins.strip() or self.cors_allow_origins.strip()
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
        if candidate.is_absolute():
            return candidate if candidate.is_file() else None
        for base_dir in (REPO_ROOT, BACKEND_DIR):
            resolved = (base_dir / candidate).resolve()
            if resolved.is_file():
                return resolved
        return None

    @property
    def has_firebase_credentials(self) -> bool:
        """Return True when Firebase service account JSON exists locally."""
        return self.resolved_firebase_credentials_path is not None

    def export_genai_env(self) -> None:
        """Propagate loaded API key settings to process env for ADK/GenAI SDKs."""
        if self.has_google_api_key:
            os.environ["GOOGLE_API_KEY"] = self.google_api_key.strip()
        os.environ.setdefault(
            "GOOGLE_GENAI_USE_VERTEXAI",
            "TRUE" if self.google_genai_use_vertexai else "FALSE",
        )
        if self.google_cloud_project:
            os.environ.setdefault("GOOGLE_CLOUD_PROJECT", self.google_cloud_project)
        if self.google_cloud_location:
            os.environ.setdefault("GOOGLE_CLOUD_LOCATION", self.google_cloud_location)

    def validate_startup(self) -> bool:
        """Validate GOOGLE_API_KEY availability on startup and log clear warning if absent."""
        if not self.has_google_api_key:
            logger.warning(
                "GOOGLE_API_KEY is missing or empty in %s. Live Gemini analysis and WebSocket triage "
                "will reject requests until a valid GOOGLE_API_KEY is configured.",
                ROOT_ENV_PATH,
            )
            return False
        logger.info(
            "Validated GOOGLE_API_KEY from %s (text_model=%s, live_model=%s, fallback_model=%s).",
            ROOT_ENV_PATH,
            self.gemini_text_model,
            self.gemini_live_model,
            self.gemini_fallback_text_model,
        )
        return True


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    cfg = Settings()
    cfg.export_genai_env()
    return cfg
