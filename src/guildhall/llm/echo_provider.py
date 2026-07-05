"""Deterministic, offline LLM provider.

``EchoProvider`` is the reason Guildhall runs end-to-end with **zero API keys**.
It never calls a network. Instead it synthesises structurally-valid responses
for each pipeline step directly from the structured ``prompt.data`` payload, so:

- ``guild run "..."`` produces a real roster, a real quest DAG and real artifact
  files without any model access — perfect for demos, CI and offline hacking;
- every orchestration path is fully deterministic and therefore unit-testable.

It is intentionally simple-minded: it is a *harness stand-in*, not a model.
"""

from __future__ import annotations

import json
import re
import textwrap
from typing import Any

from .base import Prompt


def _slug(text: str, n: int = 4) -> list[str]:
    words = re.findall(r"[a-zA-Z0-9]+", text.lower())
    stop = {"the", "a", "an", "and", "or", "for", "to", "of", "with", "build", "create", "make"}
    keep = [w for w in words if w not in stop and len(w) > 2]
    return keep[:n] or words[:n]


class EchoProvider:
    """A no-network provider that fabricates deterministic, valid responses."""

    name = "echo"

    def run(self, prompt: Prompt) -> str:
        handler = getattr(self, f"_{prompt.kind}", None)
        if handler is None:
            # Generic fallback: echo the objective back as prose.
            return f"[echo:{prompt.kind}] {prompt.user[:200]}"
        result: str = handler(prompt.data)
        return result

    # -- charter ---------------------------------------------------------------
    def _charter(self, data: dict[str, Any]) -> str:
        goal = (data.get("goal") or "").strip()
        topic = " ".join(_slug(goal, 5)) or "the objective"
        payload = {
            "mission": goal,
            "context": f"Deliver an end-to-end outcome for: {goal}.",
            "success_criteria": [
                f"The work directly and completely satisfies '{goal}'.",
                f"All deliverables concerning {topic} are concrete and self-contained.",
                "Each artifact passes an independent review with no open blockers.",
            ],
            "deliverables": [
                f"A strategy brief scoping {topic}.",
                f"A primary build/output artifact for {topic}.",
                "A polished, review-ready final write-up.",
            ],
        }
        return json.dumps(payload)

    # -- roster ----------------------------------------------------------------
    def _roster(self, data: dict[str, Any]) -> str:
        mission = (data.get("mission") or "").strip()
        topic = " ".join(_slug(mission, 4)) or "the mission"
        roles = [
            {
                "title": "Strategist",
                "mandate": f"Frame the approach and scope the plan for {topic}.",
                "skills": ["planning", "problem-framing", "prioritisation"],
            },
            {
                "title": "Builder",
                "mandate": f"Produce the core artifact that delivers {topic}.",
                "skills": ["execution", "engineering", "synthesis"],
            },
            {
                "title": "Writer",
                "mandate": f"Turn the build into a clear, review-ready deliverable for {topic}.",
                "skills": ["writing", "editing", "structure"],
            },
        ]
        return json.dumps(roles)

    # -- plan ------------------------------------------------------------------
    def _plan(self, data: dict[str, Any]) -> str:
        roster = data.get("roster") or []
        by_title = {r["title"]: r["id"] for r in roster}
        strategist = by_title.get("Strategist") or (roster[0]["id"] if roster else "")
        builder = by_title.get("Builder") or strategist
        writer = by_title.get("Writer") or builder

        quests = [
            {
                "title": "Strategy brief",
                "objective": "Scope the mission, list assumptions, and outline the plan.",
                "role_id": strategist,
                "deps": [],
                "acceptance": ["States scope explicitly", "Lists concrete next steps"],
                "artifact": "01_strategy_brief.md",
            },
            {
                "title": "Primary build",
                "objective": "Produce the core artifact that fulfils the mission.",
                "role_id": builder,
                "deps": ["@0"],
                "acceptance": ["Delivers a usable artifact", "Follows the strategy brief"],
                "artifact": "02_build.md",
            },
            {
                "title": "Final deliverable",
                "objective": "Polish the build into a clear, review-ready deliverable.",
                "role_id": writer,
                "deps": ["@1"],
                "acceptance": ["Reads clearly", "Is self-contained"],
                "artifact": "03_deliverable.md",
            },
        ]
        return json.dumps(quests)

    # -- quest execution -------------------------------------------------------
    def _quest(self, data: dict[str, Any]) -> str:
        quest = data.get("quest", {})
        role = data.get("role", {})
        deps = data.get("dep_outputs", []) or []
        feedback = (data.get("feedback") or "").strip()

        title = quest.get("title", "Quest")
        objective = quest.get("objective", "")
        acceptance = quest.get("acceptance", []) or []

        dep_block = "\n".join(f"- {d}" for d in deps) if deps else "- (none)"
        accept_block = "\n".join(f"- {a}" for a in acceptance) if acceptance else "- (none)"
        revision = f"\n\n> Revision note addressed: {feedback}\n" if feedback else ""

        artifact = textwrap.dedent(
            f"""\
            # {title}

            *Produced by the {role.get("title", "member")} of the guild.*

            ## Objective
            {objective}
            {revision}
            ## Inputs from upstream quests
            {dep_block}

            ## Result
            This artifact fulfils the objective above. It was assembled to satisfy
            every acceptance criterion:

            {accept_block}

            ## Notes
            Generated deterministically by the offline harness. Plug in a real LLM
            provider (``--provider litellm --model ...``) to replace this with true
            model output while keeping the exact same orchestration.
            """
        )
        payload = {
            "summary": f"{role.get('title', 'Member')} completed '{title}'.",
            "artifact_content": artifact,
        }
        return json.dumps(payload)

    # -- review gate -----------------------------------------------------------
    def _review(self, data: dict[str, Any]) -> str:
        content = (data.get("artifact_content") or "").strip()
        acceptance = data.get("acceptance", []) or []
        # Pass when the artifact has substance; otherwise ask for a revision.
        if len(content) < 40:
            return json.dumps(
                {
                    "passed": False,
                    "score": 0.2,
                    "feedback": "Artifact is empty or too thin; expand it to meet the objective.",
                }
            )
        covered = sum(1 for a in acceptance if any(w in content.lower() for w in _slug(a, 2)))
        score = 0.8 + 0.2 * (covered / max(len(acceptance), 1))
        return json.dumps(
            {
                "passed": True,
                "score": round(min(score, 1.0), 2),
                "feedback": "Meets the objective and acceptance criteria.",
            }
        )

    # -- retrospective ---------------------------------------------------------
    def _retro(self, data: dict[str, Any]) -> str:
        mission = (data.get("mission") or "").strip()
        topic = " ".join(_slug(mission, 4)) or "this mission"
        lessons = [
            {
                "text": (
                    f"A three-role guild (Strategist -> Builder -> Writer) reliably "
                    f"delivers work like {topic}; reuse this roster shape."
                ),
                "tags": _slug(mission, 4),
            },
            {
                "text": (
                    "Gating each artifact on explicit acceptance criteria caught thin "
                    "outputs before they propagated downstream."
                ),
                "tags": ["review", "quality"],
            },
        ]
        return json.dumps(lessons)
