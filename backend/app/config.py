"""Application settings, loaded from environment variables (12-factor)."""
from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration in one place. Defaults make the app run with no .env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # LLM provider: grok | groq | openai | ollama
    llm_provider: str = "ollama"
    llm_model: str = "mistral:latest"
    llm_base_url: str = ""  # blank -> inferred from provider
    llm_timeout_seconds: int = 20

    # API keys (only the one for the chosen provider is needed)
    xai_api_key: str = ""
    groq_api_key: str = ""
    openai_api_key: str = ""
    ollama_api_key: str = "ollama"

    # Logging
    log_level: str = "INFO"
    log_format: str = "json"  # json | console

    # CORS: comma-separated allowed frontend origins
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Deterministic business thresholds
    billing_explain_threshold: float = 0.8
    retention_tenure_months: int = 12
    retention_plan_value: int = 70

    # Where results/audit are written
    output_dir: str = "output"


def get_settings() -> Settings:
    """Build settings from the current environment."""
    return Settings()
