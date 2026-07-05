"""LLM provider registry."""

from __future__ import annotations

from ..config import Settings
from .base import LLMProvider, Prompt, parse_json
from .echo_provider import EchoProvider

__all__ = ["LLMProvider", "Prompt", "parse_json", "EchoProvider", "build_provider"]


def build_provider(settings: Settings) -> LLMProvider:
    """Instantiate the provider named in ``settings``."""
    if settings.provider == "echo":
        return EchoProvider()
    if settings.provider == "litellm":
        from .litellm_provider import LiteLLMProvider

        return LiteLLMProvider(
            settings.model,
            temperature=settings.temperature,
            api_key=settings.api_key,
            api_base=settings.api_base,
        )
    raise ValueError(f"unknown provider: {settings.provider!r} (use 'echo' or 'litellm')")
