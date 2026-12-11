
"""
Core settings configuration for ARGUS AI backend.
Loads environment variables from backend/.env or the root .env.
"""

from pathlib import Path
from typing import List, Union
import json

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


APP_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = APP_DIR.parent
ROOT_DIR = BACKEND_DIR.parent

BACKEND_ENV_FILE = BACKEND_DIR / ".env"
ROOT_ENV_FILE = ROOT_DIR / ".env"


class Settings(BaseSettings):
    PROJECT_NAME: str = "ARGUS AI Business Expansion Advisor API"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"

    # Keep the actual connection string in backend/.env.
    DATABASE_URL: str = ""

    # External APIs Configuration
    GOOGLE_PLACES_API_KEY: str = ""
    OVERPASS_API_URL: str = "https://overpass-api.de/api/interpreter"
    FRANKFURTER_API_URL: str = "https://api.frankfurter.dev/v1"
    WORLD_BANK_API_URL: str = "https://api.worldbank.org/v2"
    HTTP_TIMEOUT_SECONDS: float = 15.0
    CACHE_TTL_COMPETITORS: int = 1800
    CACHE_TTL_ECONOMIC: int = 86400
    CACHE_TTL_FX: int = 3600
    # Fallback/degraded results are cached only briefly so recovery is quick.
    CACHE_TTL_FAILURE: int = 300

    # OpenStreetMap usage policy asks for an identifiable User-Agent with a real contact.
    OSM_CONTACT: str = ""

    # LLM (Gemini) for grounded regulatory answers. Empty key => retrieval-only mode.
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.8-flash"
    GEMINI_FALLBACK_MODEL: str = "gemini-3.5-flash-lite"

    # RAG retrieval
    RAG_MIN_SIMILARITY: float = 0.30

    # Supabase Auth. When SUPABASE_URL is empty, auth runs in "disabled" mode
    # (local development only) and every request acts as an anonymous local user.
    SUPABASE_URL: str = ""
    SUPABASE_JWT_SECRET: str = ""  # only for legacy HS256 projects
    SUPABASE_JWT_AUDIENCE: str = "authenticated"

    # Uploads
    MAX_UPLOAD_MB: int = 15
    UPLOAD_DIR: str = ""

    # Simple in-process rate limit (requests per minute per client IP)
    RATE_LIMIT_PER_MINUTE: int = 240

    # Operations
    LOG_LEVEL: str = "INFO"
    # Background jobs (regulatory source monitoring). Never started when ENVIRONMENT == "test".
    SCHEDULER_ENABLED: bool = True

    ALLOWED_ORIGINS: Union[List[str], str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:8081",
        "http://127.0.0.1:8081",
        "http://localhost:8080",
        "http://127.0.0.1:8080",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    model_config = SettingsConfigDict(
        env_file=[str(BACKEND_ENV_FILE), str(ROOT_ENV_FILE)],
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(
        cls, value: Union[str, List[str]]
    ) -> List[str]:
        if isinstance(value, str):
            value = value.strip()

            if value.startswith("[") and value.endswith("]"):
                try:
                    parsed = json.loads(value)
                    if isinstance(parsed, list):
                        return parsed
                except (json.JSONDecodeError, TypeError):
                    pass

            return [item.strip() for item in value.split(",") if item.strip()]

        if isinstance(value, list):
            return value

        return []

    @property
    def sync_database_url(self) -> str:
        """Normalize PostgreSQL URLs and select the installed psycopg2 driver."""
        url = self.DATABASE_URL.strip() if self.DATABASE_URL else ""

        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://"):]

        if url.startswith("postgresql://"):
            url = (
                "postgresql+psycopg2://"
                + url[len("postgresql://"):]
            )

        return url

    @property
    def is_database_configured(self) -> bool:
        """Check whether a non-placeholder database URL is present."""
        url = self.sync_database_url.lower()

        if not url:
            return False

        placeholders = (
            "your_password_here",
            "your_project_ref",
            "paste_your_actual",
        )

        return not any(item in url for item in placeholders)

    @property
    def auth_enabled(self) -> bool:
        return bool(self.SUPABASE_URL.strip())

    @property
    def upload_path(self) -> Path:
        return Path(self.UPLOAD_DIR) if self.UPLOAD_DIR else BACKEND_DIR / "storage" / "uploads"

    def sanitized_database_url(self) -> str:
        """Mask credentials before displaying a URL in logs."""
        url = self.sync_database_url

        if not url:
            return "(not configured)"

        try:
            from sqlalchemy.engine import make_url

            parsed = make_url(url)
            return parsed.render_as_string(hide_password=True)
        except Exception:
            return "(configured, masked)"


settings = Settings()
