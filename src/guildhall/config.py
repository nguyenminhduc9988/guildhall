"""Configuration for Guildhall.

Settings resolve in this order (highest priority first):

1. Explicit arguments passed in code / on the CLI.
2. Environment variables prefixed ``GUILD_`` (e.g. ``GUILD_MODEL``).
3. A ``guildhall.yaml`` file in the current directory or ``~/.guildhall/``.
4. Built-in defaults.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def default_home() -> Path:
    return Path(os.environ.get("GUILD_HOME", Path.home() / ".guildhall"))


class Settings(BaseSettings):
    """Runtime settings for a guild."""

    model_config = SettingsConfigDict(env_prefix="GUILD_", extra="ignore")

    # Which LLM backend to use: "echo" (offline, deterministic) or "litellm".
    provider: str = "echo"
    # litellm model id, e.g. "gpt-4o-mini", "claude-3-5-sonnet", "ollama/llama3".
    model: str = "gpt-4o-mini"
    temperature: float = 0.4
    # Optional explicit key/base for litellm; falls back to provider env vars.
    api_key: str | None = None
    api_base: str | None = None

    # Orchestration knobs.
    max_review_retries: int = 2
    max_parallel: int = 4
    max_members: int = 6

    # Where runs, workspaces and memory live.
    home: Path = Field(default_factory=default_home)

    @property
    def runs_dir(self) -> Path:
        return self.home / "runs"

    @property
    def memory_path(self) -> Path:
        return self.home / "memory.db"

    def ensure_dirs(self) -> None:
        self.runs_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def load(cls, overrides: dict[str, Any] | None = None) -> Settings:
        """Load settings, layering a YAML file under environment/explicit values."""
        file_values: dict[str, Any] = {}
        for candidate in (Path.cwd() / "guildhall.yaml", default_home() / "guildhall.yaml"):
            if candidate.is_file():
                loaded = yaml.safe_load(candidate.read_text()) or {}
                if isinstance(loaded, dict):
                    file_values.update(loaded)
                break

        # Precedence: explicit overrides > env vars > YAML file > defaults.
        # ``base`` already reflects env-vars-over-defaults; YAML may only fill
        # fields the environment did not set, and overrides win over everything.
        base = cls()
        env_set = {name for name in cls.model_fields if f"GUILD_{name.upper()}" in os.environ}
        resolved = base.model_dump()
        for key, value in file_values.items():
            if key not in env_set and value is not None:
                resolved[key] = value
        for key, value in (overrides or {}).items():
            if value is not None:
                resolved[key] = value
        return cls(**resolved)
