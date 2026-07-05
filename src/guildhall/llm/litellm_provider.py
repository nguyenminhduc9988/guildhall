"""Real LLM backend via `litellm`, giving access to 100+ model providers.

Install with ``pip install "guildhall[llm]"``. Any model litellm understands
works — OpenAI, Anthropic, Google, Mistral, Groq, Ollama, OpenRouter, etc. —
selected with ``--model`` and authenticated via the usual provider env vars
(``OPENAI_API_KEY``, ``ANTHROPIC_API_KEY``, ...) or explicit config.
"""

from __future__ import annotations

from typing import Any

from .base import Prompt

# Prompts for structured steps must return JSON; we nudge the model firmly.
_JSON_KINDS = {"charter", "roster", "plan", "quest", "review", "retro"}


class LiteLLMProvider:
    """Adapter from Guildhall's :class:`Prompt` to a litellm chat completion."""

    name = "litellm"

    def __init__(
        self,
        model: str,
        *,
        temperature: float = 0.4,
        api_key: str | None = None,
        api_base: str | None = None,
    ) -> None:
        try:
            import litellm  # noqa: F401
        except ImportError as exc:  # pragma: no cover - import guard
            raise RuntimeError(
                "The litellm provider requires the optional dependency. "
                'Install it with:  pip install "guildhall[llm]"'
            ) from exc
        self.model = model
        self.temperature = temperature
        self.api_key = api_key
        self.api_base = api_base

    def run(self, prompt: Prompt) -> str:
        import litellm

        system = prompt.system
        if prompt.kind in _JSON_KINDS:
            system += (
                "\n\nRespond with a single valid JSON value and nothing else. "
                "Do not wrap it in prose or markdown fences."
            )
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt.user},
            ],
            "temperature": self.temperature,
        }
        if self.api_key:
            kwargs["api_key"] = self.api_key
        if self.api_base:
            kwargs["api_base"] = self.api_base
        if prompt.kind in _JSON_KINDS:
            # Best-effort structured output; ignored by models that don't support it.
            kwargs["response_format"] = {"type": "json_object"}

        try:
            response = litellm.completion(**kwargs)
        except Exception:
            # Retry once without response_format for models that reject it.
            kwargs.pop("response_format", None)
            response = litellm.completion(**kwargs)
        return response.choices[0].message.content or ""
