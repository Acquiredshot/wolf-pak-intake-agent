"""Runtime configuration. Every secret comes from the environment."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def _env_files() -> tuple[str, ...]:
    here = Path(__file__).resolve()
    candidates = [here.parents[1] / ".env"]
    if len(here.parents) > 2:
        candidates.insert(0, here.parents[2] / ".env")
    return tuple(str(path) for path in candidates if path.is_file())


def default_database_path() -> str:
    here = Path(__file__).resolve()
    repo_root = here.parents[2] if len(here.parents) > 2 else here.parents[1]
    if (repo_root / "frontend").is_dir():
        return str(repo_root / "data" / "intake.db")
    return str(here.parents[1] / "data" / "intake.db")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_env_files(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_path: str = ""
    llm_provider: str = "fallback"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    azure_openai_api_key: str = ""
    azure_openai_endpoint: str = ""
    azure_openai_deployment: str = ""
    azure_openai_api_version: str = "2024-08-01-preview"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-haiku-latest"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2"
    llm_timeout_seconds: float = 45.0

    @property
    def resolved_database_path(self) -> str:
        return self.database_path.strip() or default_database_path()


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings() -> None:
    get_settings.cache_clear()
