"""Prompt construction for every step of the guild pipeline.

Each builder returns a :class:`~guildhall.llm.base.Prompt` carrying both a
natural-language rendering (for real LLM backends) and a structured ``data``
payload (for the deterministic offline provider).
"""

from __future__ import annotations

import json
from typing import Any

from ..llm import Prompt
from ..models import Charter, Lesson, Quest, Role


def _lessons_block(lessons: list[Lesson]) -> str:
    if not lessons:
        return ""
    joined = "\n".join(f"- {le.text}" for le in lessons)
    return f"\n\nRelevant lessons from past runs — apply them:\n{joined}"


def charter_prompt(goal: str, lessons: list[Lesson]) -> Prompt:
    system = (
        "You are the Guildmaster. Convert a raw goal into a crisp charter: the "
        "mission, useful context, measurable success criteria, and concrete "
        "deliverables. Keep it tight and outcome-focused."
    )
    user = (
        f"Goal: {goal}{_lessons_block(lessons)}\n\n"
        'Return JSON: {"mission": str, "context": str, '
        '"success_criteria": [str], "deliverables": [str]}'
    )
    return Prompt(kind="charter", system=system, user=user, data={"goal": goal})


def roster_prompt(charter: Charter, proven: list[Role], max_members: int) -> Prompt:
    system = (
        "You are the Recruiter. Design the smallest roster of role-specialised AI "
        "members that can fully deliver the charter. Favour reusing proven roles. "
        "Do not exceed the member cap."
    )
    proven_block = ""
    if proven:
        proven_block = "\n\nProven roles you may reuse:\n" + "\n".join(
            f"- {r.title}: {r.mandate}" for r in proven
        )
    user = (
        f"Mission: {charter.mission}\n"
        f"Deliverables: {', '.join(charter.deliverables) or '(open)'}\n"
        f"Member cap: {max_members}{proven_block}\n\n"
        "Return a JSON array of roles: "
        '[{"title": str, "mandate": str, "skills": [str]}]'
    )
    return Prompt(
        kind="roster",
        system=system,
        user=user,
        data={"mission": charter.mission},
    )


def plan_prompt(charter: Charter, roster: list[Role]) -> Prompt:
    system = (
        "You are the Planner. Decompose the mission into a directed acyclic graph "
        "of quests. Each quest is assigned to exactly one role by its id, has clear "
        "acceptance criteria, and names the artifact file it will produce. Express "
        "dependencies as '@<index>' referring to earlier quests in this array."
    )
    roster_json = json.dumps([{"id": r.id, "title": r.title, "mandate": r.mandate} for r in roster])
    user = (
        f"Mission: {charter.mission}\n"
        f"Success criteria: {json.dumps(charter.success_criteria)}\n"
        f"Roster: {roster_json}\n\n"
        'Return a JSON array of quests: [{"title": str, "objective": str, '
        '"role_id": str, "deps": [str], "acceptance": [str], "artifact": str}]'
    )
    return Prompt(
        kind="plan",
        system=system,
        user=user,
        data={
            "charter": charter.model_dump(),
            "roster": [{"id": r.id, "title": r.title} for r in roster],
        },
    )


def quest_prompt(
    role: Role,
    quest: Quest,
    dep_outputs: list[str],
    feedback: str = "",
) -> Prompt:
    system = role.seed_prompt()
    dep_block = "\n".join(f"- {d}" for d in dep_outputs) if dep_outputs else "(none)"
    accept_block = "\n".join(f"- {a}" for a in quest.acceptance) or "(none)"
    revision = (
        f"\n\nA prior attempt was rejected. Address this feedback:\n{feedback}\n"
        if feedback
        else ""
    )
    user = (
        f"Quest: {quest.title}\nObjective: {quest.objective}\n"
        f"Acceptance criteria:\n{accept_block}\n"
        f"Upstream results:\n{dep_block}{revision}\n\n"
        'Return JSON: {"summary": str, "artifact_content": str}. '
        "Put the actual deliverable in artifact_content."
    )
    return Prompt(
        kind="quest",
        system=system,
        user=user,
        data={
            "role": {"title": role.title},
            "quest": quest.model_dump(),
            "dep_outputs": dep_outputs,
            "feedback": feedback,
        },
    )


def review_prompt(quest: Quest, artifact_content: str) -> Prompt:
    system = (
        "You are the Reviewer, an exacting quality gate. Judge whether the artifact "
        "satisfies the quest objective and every acceptance criterion. Reject thin, "
        "off-topic, or incomplete work."
    )
    accept_block = "\n".join(f"- {a}" for a in quest.acceptance) or "(none)"
    user = (
        f"Objective: {quest.objective}\nAcceptance criteria:\n{accept_block}\n\n"
        f"Artifact:\n---\n{artifact_content[:4000]}\n---\n\n"
        'Return JSON: {"passed": bool, "score": number (0..1), "feedback": str}'
    )
    return Prompt(
        kind="review",
        system=system,
        user=user,
        data={"acceptance": quest.acceptance, "artifact_content": artifact_content},
    )


def retro_prompt(charter: Charter, quests: list[Quest]) -> Prompt:
    system = (
        "You are the Scribe. Extract a few durable, reusable lessons from how this "
        "run went — patterns worth repeating or pitfalls to avoid next time."
    )
    titles = ", ".join(q.title for q in quests)
    user = (
        f"Mission: {charter.mission}\nQuests completed: {titles}\n\n"
        'Return a JSON array of lessons: [{"text": str, "tags": [str]}]'
    )
    return Prompt(
        kind="retro",
        system=system,
        user=user,
        data={"mission": charter.mission},
    )


def coerce_list(value: Any) -> list[Any]:
    """Normalise a model response that may wrap its array in an object."""
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        for v in value.values():
            if isinstance(v, list):
                return v
    return []
