"""A guild member: a role bound to an LLM provider that executes quests."""

from __future__ import annotations

from ..llm import LLMProvider, parse_json
from ..models import Quest, Role, Verdict
from . import prompts


class Member:
    """An AI agent that carries out quests for a single role."""

    def __init__(self, role: Role, provider: LLMProvider) -> None:
        self.role = role
        self.provider = provider

    def execute(self, quest: Quest, dep_outputs: list[str], feedback: str = "") -> tuple[str, str]:
        """Run a quest. Returns ``(summary, artifact_content)``."""
        prompt = prompts.quest_prompt(self.role, quest, dep_outputs, feedback)
        raw = self.provider.run(prompt)
        try:
            parsed = parse_json(raw)
            summary = str(parsed.get("summary", "")).strip()
            content = str(parsed.get("artifact_content", "")).strip()
        except ValueError:
            # A non-JSON response is treated as the artifact itself.
            summary, content = f"{self.role.title} completed '{quest.title}'.", raw.strip()
        if not content:
            content = summary or f"# {quest.title}\n\n(No content produced.)"
        return summary or f"{self.role.title} completed '{quest.title}'.", content


def review_quest(provider: LLMProvider, quest: Quest, artifact_content: str) -> Verdict:
    """Run the review gate for a delivered artifact."""
    prompt = prompts.review_prompt(quest, artifact_content)
    raw = provider.run(prompt)
    try:
        parsed = parse_json(raw)
        return Verdict(
            passed=bool(parsed.get("passed", False)),
            score=float(parsed.get("score", 0.0) or 0.0),
            feedback=str(parsed.get("feedback", "")).strip(),
        )
    except (ValueError, TypeError):
        # If the reviewer is unparseable, fail closed with the raw text as feedback.
        return Verdict(passed=False, score=0.0, feedback=raw.strip()[:400])
