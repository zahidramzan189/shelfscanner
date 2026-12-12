from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../../.env"), extra="ignore", case_sensitive=False)

    # --- application ---
    environment: Literal["development", "test", "production"] = "development"
    app_name: str = "ShelfScanner"
    api_prefix: str = "/api/v1"
    frontend_url: str = "http://localhost:3000"
    cors_origins: Annotated[list[str], NoDecode] = Field(default_factory=lambda: ["http://localhost:3000"])
    log_level: str = "INFO"
    log_json: bool = False

    # --- security ---
    secret_key: str = "dev-only-change-me-dev-only-change-me-0000"
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    session_refresh_hours: int = 24  # refresh lifetime when "remember me" is off
    cookie_secure: bool = False
    cookie_domain: str | None = None
    login_max_failures: int = 5
    login_lockout_minutes: int = 15
    email_token_hours: int = 24
    reset_token_minutes: int = 30

    # --- data stores ---
    database_url: str = "postgresql+psycopg://shelf:shelf@localhost:5432/shelfscanner"
    use_pgvector: bool = False
    redis_url: str | None = None

    # --- storage ---
    storage_backend: Literal["local", "s3"] = "local"
    storage_local_dir: str = "./storage"
    s3_bucket: str | None = None
    s3_endpoint_url: str | None = None
    s3_region: str | None = None
    max_upload_mb: int = 10
    scan_image_retention_days: int = 90

    # --- email ---
    email_backend: Literal["console", "smtp", "brevo", "memory"] = "console"
    brevo_api_key: str | None = None
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool = True
    email_from: str = "ShelfScanner <no-reply@shelfscanner.local>"

    # --- external metadata ---
    metadata_providers: Annotated[list[str], NoDecode] = Field(default_factory=lambda: ["openlibrary", "googlebooks"])
    google_books_api_key: str | None = None
    metadata_timeout_seconds: float = 6.0

    # --- LLM assistant ---
    llm_provider: Literal["none", "anthropic", "openai"] = "none"
    llm_model: str | None = None
    llm_api_key: str | None = None
    llm_base_url: str | None = None  # OpenAI-compatible endpoints (OpenAI, Azure, Ollama, vLLM, ...)
    llm_max_tokens: int = 700
    assistant_daily_message_limit: int = 50

    # --- rate limits (requests / window seconds) ---
    rate_limit_login: str = "10/60"
    rate_limit_register: str = "5/600"
    rate_limit_password_email: str = "5/900"
    rate_limit_scan: str = "30/3600"

    @field_validator("cors_origins", "metadata_providers", mode="before")
    @classmethod
    def _split_csv(cls, v):
        if isinstance(v, str):
            return [s.strip() for s in v.split(",") if s.strip()]
        return v

    @field_validator("cookie_domain", "redis_url", "s3_bucket", "s3_endpoint_url", "s3_region", "smtp_host",
                     "smtp_username", "smtp_password", "google_books_api_key", "llm_model", "llm_api_key",
                     "llm_base_url", mode="before")
    @classmethod
    def _blank_is_none(cls, v):
        # `KEY=` in a .env file means "not set", not "empty string" (an empty cookie domain breaks login).
        return None if isinstance(v, str) and not v.strip() else v

    @field_validator("secret_key")
    @classmethod
    def _secret_len(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters")
        return v

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def frontend_is_local(self) -> bool:
        return any(h in self.frontend_url.lower() for h in ("localhost", "127.0.0.1", "0.0.0.0"))

    def check_production(self) -> None:
        """Fail fast on unsafe production configuration."""
        if self.email_backend in ("smtp", "brevo") and self.frontend_is_local:
            # Real emails would carry links to the developer's own machine, not the deployed site.
            import logging
            logging.getLogger(__name__).warning(
                "FRONTEND_URL is %s but EMAIL_BACKEND=%s sends real emails: verification and reset links "
                "will point to localhost. Set FRONTEND_URL to the public web URL.", self.frontend_url,
                self.email_backend)
        if not self.is_production:
            return
        problems = []
        if self.secret_key.startswith("dev-only"):
            problems.append("SECRET_KEY is the development default")
        if not self.cookie_secure:
            problems.append("COOKIE_SECURE must be true")
        if self.email_backend not in ("smtp", "brevo"):
            problems.append("EMAIL_BACKEND must be smtp or brevo")
        if self.email_backend == "brevo" and not self.brevo_api_key:
            problems.append("BREVO_API_KEY is required when EMAIL_BACKEND=brevo")
        if self.frontend_is_local:
            problems.append("FRONTEND_URL must be the public web URL (email links are built from it)")
        if problems:
            raise RuntimeError("Unsafe production configuration: " + "; ".join(problems))


@lru_cache
def get_settings() -> Settings:
    return Settings()