"""Core domain models for Guildhall.

The vocabulary is deliberately a *guild* metaphor rather than a corporation:

- A **Charter** frames the mission the guild is chartered to accomplish.
- **Members** are role-specialised AI agents recruited onto the roster.
- **Quests** are units of work, wired into a dependency DAG.
- A **Verdict** is a review gate's judgement on a delivered artifact.
- **Lessons** are what the guild remembers and carries into future runs.
"""

from __future__ import annotations

import enum
import time
import uuid
from typing import Any

from pydantic import BaseModel, Field


def _uid(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


class QuestStatus(str, enum.Enum):
    """Lifecycle of a single quest."""

    PENDING = "pending"
    READY = "ready"
    RUNNING = "running"
    REVIEW = "review"
    DONE = "done"
    FAILED = "failed"
    BLOCKED = "blocked"


class RunStatus(str, enum.Enum):
    """Lifecycle of a whole guild run."""

    DRAFTING = "drafting"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class Charter(BaseModel):
    """A structured framing of the goal the guild is chartered to deliver."""

    mission: str
    context: str = ""
    success_criteria: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)


class Role(BaseModel):
    """A reusable job description for a member of the guild."""

    id: str = Field(default_factory=lambda: _uid("role"))
    title: str
    mandate: str
    skills: list[str] = Field(default_factory=list)
    system_prompt: str = ""

    def seed_prompt(self) -> str:
        """The base system prompt used when this role executes a quest."""
        if self.system_prompt.strip():
            return self.system_prompt.strip()
        skills = ", ".join(self.skills) if self.skills else "general problem solving"
        return (
            f"You are the {self.title} of an autonomous AI guild. "
            f"Your mandate: {self.mandate} "
            f"Your core skills: {skills}. "
            "Deliver focused, high-quality, verifiable work. Prefer concrete "
            "artifacts over commentary."
        )


class Quest(BaseModel):
    """A single unit of work assigned to a role and wired into the DAG."""

    id: str = Field(default_factory=lambda: _uid("quest"))
    title: str
    objective: str
    role_id: str
    deps: list[str] = Field(default_factory=list)
    acceptance: list[str] = Field(default_factory=list)
    artifact: str | None = None  # relative path written into the workspace
    status: QuestStatus = QuestStatus.PENDING
    attempts: int = 0
    output: str = ""  # short textual result / summary from the member
    review_feedback: str = ""


class Verdict(BaseModel):
    """A review gate's judgement on a delivered quest."""

    passed: bool
    score: float = 0.0  # 0..1
    feedback: str = ""


class Lesson(BaseModel):
    """A durable, retrievable insight the guild grows over time."""

    id: str = Field(default_factory=lambda: _uid("lesson"))
    mission: str
    text: str
    tags: list[str] = Field(default_factory=list)
    created_at: float = Field(default_factory=time.time)


class GuildRun(BaseModel):
    """The complete state of one chartered run — persisted and resumable."""

    id: str = Field(default_factory=lambda: _uid("run"))
    goal: str
    status: RunStatus = RunStatus.DRAFTING
    charter: Charter | None = None
    roster: list[Role] = Field(default_factory=list)
    quests: list[Quest] = Field(default_factory=list)
    workspace: str = ""
    created_at: float = Field(default_factory=time.time)
    finished_at: float | None = None

    # ---- convenience lookups -------------------------------------------------
    def role(self, role_id: str) -> Role | None:
        return next((r for r in self.roster if r.id == role_id), None)

    def quest(self, quest_id: str) -> Quest | None:
        return next((q for q in self.quests if q.id == quest_id), None)

    def as_summary(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for q in self.quests:
            counts[q.status.value] = counts.get(q.status.value, 0) + 1
        return {
            "id": self.id,
            "goal": self.goal,
            "status": self.status.value,
            "roles": len(self.roster),
            "quests": len(self.quests),
            "quest_status": counts,
            "workspace": self.workspace,
        }
