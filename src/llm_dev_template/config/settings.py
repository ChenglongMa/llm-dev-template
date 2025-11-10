"""Environment loading and strongly typed settings."""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Literal, Optional, cast

from dotenv import load_dotenv
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

EnvironmentLiteral = Literal["development", "staging", "production", "test"]
ProviderLiteral = Literal["openai", "azure-openai", "grok", "gemini", "custom"]
MonitoringBackendLiteral = Literal["console", "prometheus", "langsmith"]


def load_env(env_file: str = ".env", *, override: bool | None = None) -> None:
    """Load the local ``.env`` file for development convenience."""

    load_dotenv(dotenv_path=env_file, override=override)


class MonitoringSettings(BaseSettings):
    """Generic LLM token monitoring config shared across providers."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore", env_prefix="MONITORING_")

    backend: MonitoringBackendLiteral = Field(default="console")
    namespace: str = Field(default="llm_template")
    enable_metrics: bool = Field(default=True)
    sampling_ratio: float = Field(default=1.0)


class Settings(BaseSettings):
    """Application settings resolved via environment variables."""

    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    app_env: EnvironmentLiteral = Field(default="development", alias="APP_ENV")
    default_provider: ProviderLiteral = Field(default="openai", alias="DEFAULT_PROVIDER")

    # OpenAI
    openai_api_key: Optional[SecretStr] = Field(default=None, alias="OPENAI_API_KEY")
    openai_api_base: Optional[str] = Field(default=None, alias="OPENAI_API_BASE")
    openai_api_version: Optional[str] = Field(default=None, alias="OPENAI_API_VERSION")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")

    # Azure OpenAI
    azure_openai_api_key: Optional[SecretStr] = Field(default=None, alias="AZURE_OPENAI_API_KEY")
    azure_openai_endpoint: Optional[str] = Field(default=None, alias="AZURE_OPENAI_ENDPOINT")
    azure_openai_deployment: Optional[str] = Field(default=None, alias="AZURE_OPENAI_DEPLOYMENT")
    azure_openai_api_version: str = Field(default="2024-02-15-preview", alias="AZURE_OPENAI_API_VERSION")

    # Grok / xAI
    grok_api_key: Optional[SecretStr] = Field(default=None, alias="GROK_API_KEY")
    grok_model: str = Field(default="grok-beta", alias="GROK_MODEL")

    # Google Gemini
    gemini_api_key: Optional[SecretStr] = Field(default=None, alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-1.5-flash", alias="GEMINI_MODEL")

    # Custom / community endpoints
    custom_api_base: Optional[str] = Field(default=None, alias="CUSTOM_API_BASE")
    custom_api_key: Optional[SecretStr] = Field(default=None, alias="CUSTOM_API_KEY")
    custom_model: Optional[str] = Field(default=None, alias="CUSTOM_MODEL")

    monitoring: MonitoringSettings = Field(default_factory=MonitoringSettings)


@lru_cache(maxsize=1)
def get_settings(*, eager_env: bool = True) -> Settings:
    """Return cached settings, loading ``.env`` only for local dev."""

    if eager_env:
        app_env = load_and_detect_env()
        if app_env == "development":
            load_env()
    return Settings()


VALID_ENVS: tuple[EnvironmentLiteral, ...] = ("development", "staging", "production", "test")


def load_and_detect_env() -> EnvironmentLiteral:
    """Detect current environment without instantiating settings."""

    raw_env = os.environ.get("APP_ENV", "development")
    if raw_env not in VALID_ENVS:
        return "development"
    return cast(EnvironmentLiteral, raw_env)
