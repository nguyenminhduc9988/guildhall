"""LLM provider abstraction.

Every structured step in Guildhall is expressed as a :class:`Prompt`. A prompt
carries three parallel representations of the same request:

- ``system`` / ``user`` — natural-language text, used by real LLM backends.
- ``data`` — the structured inputs, used by the deterministic offline provider
  so the whole pipeline runs (and is testable) with zero API keys.

A provider only has to implement :meth:`LLMProvider.run`.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass
class Prompt:
    """A single request to an LLM backend."""

    kind: str
    system: str
    user: str
    data: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class LLMProvider(Protocol):
    """Minimal contract every backend must satisfy."""

    name: str

    def run(self, prompt: Prompt) -> str:  # pragma: no cover - protocol
        """Return the model's raw text response for ``prompt``."""
        ...


_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)


def parse_json(text: str) -> Any:
    """Best-effort extraction of a JSON value from a model response.

    Handles code fences, leading/trailing prose, and objects/arrays embedded in
    surrounding text. Raises ``ValueError`` if nothing parseable is found.
    """
    text = text.strip()
    if not text:
        raise ValueError("empty response")

    fence = _FENCE_RE.search(text)
    if fence:
        text = fence.group(1).strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Fall back to the first balanced {...} or [...] block.
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        end = text.rfind(closer)
        if start != -1 and end > start:
            chunk = text[start : end + 1]
            try:
                return json.loads(chunk)
            except json.JSONDecodeError:
                continue
    raise ValueError(f"no JSON found in response: {text[:120]!r}")
