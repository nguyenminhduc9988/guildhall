"""The Guildhall orchestrator — wires every pillar together.

Pipeline: **charter** (frame the goal) -> **recruit** (design a roster) ->
**plan** (build a quest DAG) -> **execute** (run quests in parallel, each behind
a review gate with bounded retries) -> **grow** (extract lessons into memory).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from pathlib import Path

from ..config import Settings
from ..llm import LLMProvider, build_provider, parse_json
from ..memory import MemoryStore
from ..models import (
    Charter,
    GuildRun,
    Lesson,
    Quest,
    QuestStatus,
    Role,
    RunStatus,
)
from ..tools import Workspace
from . import prompts
from .member import Member, review_quest

EventHook = Callable[[str, dict], None]


class Guildhall:
    """Runs a goal end-to-end through a self-organising guild of AI members."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        provider: LLMProvider | None = None,
        memory: MemoryStore | None = None,
        on_event: EventHook | None = None,
    ) -> None:
        self.settings = settings or Settings.load()
        self.settings.ensure_dirs()
        self.provider = provider or build_provider(self.settings)
        self.memory = memory or MemoryStore(self.settings.memory_path)
        self._on_event = on_event

    # -- event plumbing --------------------------------------------------------
    def _emit(self, kind: str, **payload: object) -> None:
        if self._on_event:
            self._on_event(kind, payload)

    # -- public API ------------------------------------------------------------
    def run(self, goal: str) -> GuildRun:
        """Charter, staff, plan, execute and learn from ``goal``."""
        run = GuildRun(goal=goal, status=RunStatus.DRAFTING)
        run.workspace = str(self.settings.runs_dir / run.id / "workspace")
        workspace = Workspace(run.workspace)

        run.charter = self._charter(goal)
        self._emit("charter", charter=run.charter)

        run.roster = self._recruit(run.charter)
        self._emit("recruit", roster=run.roster)

        run.quests = self._plan(run.charter, run.roster)
        self._emit("plan", quests=run.quests)

        run.status = RunStatus.RUNNING
        self._execute(run, workspace)

        failed = [q for q in run.quests if q.status is QuestStatus.FAILED]
        run.status = RunStatus.FAILED if failed else RunStatus.SUCCEEDED
        run.finished_at = time.time()

        if run.status is RunStatus.SUCCEEDED:
            self._grow(run)
        self._write_manifest(run, workspace)
        self._persist(run)
        self._emit("done", run=run)
        return run

    # -- stage 1: charter ------------------------------------------------------
    def _charter(self, goal: str) -> Charter:
        lessons = self.memory.recall_lessons(goal)
        raw = self.provider.run(prompts.charter_prompt(goal, lessons))
        data = parse_json(raw)
        return Charter(
            mission=str(data.get("mission") or goal),
            context=str(data.get("context") or ""),
            success_criteria=[str(s) for s in prompts.coerce_list(data.get("success_criteria"))],
            deliverables=[str(s) for s in prompts.coerce_list(data.get("deliverables"))],
        )

    # -- stage 2: recruit ------------------------------------------------------
    def _recruit(self, charter: Charter) -> list[Role]:
        proven = self.memory.proven_roles()
        raw = self.provider.run(prompts.roster_prompt(charter, proven, self.settings.max_members))
        roles: list[Role] = []
        seen: set[str] = set()
        for item in prompts.coerce_list(parse_json(raw))[: self.settings.max_members]:
            if not isinstance(item, dict) or not item.get("title"):
                continue
            title = str(item["title"]).strip()
            if title.lower() in seen:
                continue
            seen.add(title.lower())
            roles.append(
                Role(
                    title=title,
                    mandate=str(item.get("mandate", "")),
                    skills=[str(s) for s in prompts.coerce_list(item.get("skills"))],
                )
            )
        if not roles:  # never leave the hall empty-handed
            roles.append(Role(title="Generalist", mandate="Deliver the whole mission."))
        return roles

    # -- stage 3: plan ---------------------------------------------------------
    def _plan(self, charter: Charter, roster: list[Role]) -> list[Quest]:
        raw = self.provider.run(prompts.plan_prompt(charter, roster))
        raw_quests = prompts.coerce_list(parse_json(raw))
        default_role = roster[0].id
        role_ids = {r.id for r in roster}

        quests: list[Quest] = []
        for i, item in enumerate(raw_quests):
            if not isinstance(item, dict):
                continue
            role_id = str(item.get("role_id", "")).strip()
            if role_id not in role_ids:
                role_id = default_role
            quests.append(
                Quest(
                    title=str(item.get("title", f"Quest {i + 1}")),
                    objective=str(item.get("objective", "")),
                    role_id=role_id,
                    acceptance=[str(a) for a in prompts.coerce_list(item.get("acceptance"))],
                    artifact=str(item.get("artifact") or f"{i + 1:02d}_artifact.md"),
                    deps=[str(d) for d in prompts.coerce_list(item.get("deps"))],
                )
            )
        self._resolve_deps(quests)
        return quests

    @staticmethod
    def _resolve_deps(quests: list[Quest]) -> None:
        """Turn ``@<index>``/title/id dep references into concrete quest ids."""
        by_index = {i: q.id for i, q in enumerate(quests)}
        by_title = {q.title.lower(): q.id for q in quests}
        ids = {q.id for q in quests}
        for i, quest in enumerate(quests):
            resolved: list[str] = []
            for dep in quest.deps:
                dep = dep.strip()
                target: str | None = None
                if dep.startswith("@"):
                    try:
                        target = by_index.get(int(dep[1:]))
                    except ValueError:
                        target = None
                elif dep in ids:
                    target = dep
                else:
                    target = by_title.get(dep.lower())
                # A quest may never depend on itself or on a later, unknown quest.
                if target and target != quest.id and target in {by_index[j] for j in range(i)}:
                    resolved.append(target)
            quest.deps = resolved

    # -- stage 4: execute ------------------------------------------------------
    def _execute(self, run: GuildRun, workspace: Workspace) -> None:
        members = {r.id: Member(r, self.provider) for r in run.roster}
        remaining = {q.id for q in run.quests}
        in_flight: dict[Future, Quest] = {}

        with ThreadPoolExecutor(max_workers=max(1, self.settings.max_parallel)) as pool:
            while remaining:
                # Block any quest whose dependency failed.
                for q in run.quests:
                    if q.status is QuestStatus.PENDING and self._dep_failed(run, q):
                        q.status = QuestStatus.BLOCKED
                        remaining.discard(q.id)
                        self._emit("quest_blocked", quest=q)

                # Dispatch every quest whose dependencies are all done.
                for q in run.quests:
                    if q.status is QuestStatus.PENDING and self._deps_done(run, q):
                        q.status = QuestStatus.RUNNING
                        self._emit("quest_start", quest=q)
                        fut = pool.submit(self._run_quest, run, q, members[q.role_id], workspace)
                        in_flight[fut] = q

                if not in_flight:
                    break  # nothing runnable and nothing running -> stop

                done, _ = wait(in_flight, return_when=FIRST_COMPLETED)
                for fut in done:
                    quest = in_flight.pop(fut)
                    remaining.discard(quest.id)
                    fut.result()  # propagate unexpected exceptions
                    self._emit(
                        "quest_done" if quest.status is QuestStatus.DONE else "quest_failed",
                        quest=quest,
                    )

    def _run_quest(self, run: GuildRun, quest: Quest, member: Member, workspace: Workspace) -> None:
        dep_outputs = [
            f"[{run.quest(dep).title}] {run.quest(dep).output}"  # type: ignore[union-attr]
            for dep in quest.deps
            if run.quest(dep)
        ]
        feedback = ""
        for attempt in range(1, self.settings.max_review_retries + 2):
            quest.attempts = attempt
            summary, content = member.execute(quest, dep_outputs, feedback)
            if quest.artifact:
                workspace.write(quest.artifact, content)
            quest.status = QuestStatus.REVIEW
            verdict = review_quest(self.provider, quest, content)
            self._emit("review", quest=quest, verdict=verdict, attempt=attempt)
            if verdict.passed:
                quest.output = summary
                quest.review_feedback = verdict.feedback
                quest.status = QuestStatus.DONE
                return
            feedback = verdict.feedback
            quest.review_feedback = feedback
        quest.status = QuestStatus.FAILED

    def _deps_done(self, run: GuildRun, quest: Quest) -> bool:
        return all(
            (dq := run.quest(dep)) is not None and dq.status is QuestStatus.DONE
            for dep in quest.deps
        )

    def _dep_failed(self, run: GuildRun, quest: Quest) -> bool:
        return any(
            (dq := run.quest(dep)) is not None
            and dq.status in (QuestStatus.FAILED, QuestStatus.BLOCKED)
            for dep in quest.deps
        )

    # -- stage 5: grow ---------------------------------------------------------
    def _grow(self, run: GuildRun) -> None:
        assert run.charter is not None
        for role in run.roster:
            self.memory.remember_role(role)
        try:
            raw = self.provider.run(prompts.retro_prompt(run.charter, run.quests))
            for item in prompts.coerce_list(parse_json(raw)):
                if isinstance(item, dict) and item.get("text"):
                    self.memory.add_lesson(
                        Lesson(
                            mission=run.charter.mission,
                            text=str(item["text"]),
                            tags=[str(t) for t in prompts.coerce_list(item.get("tags"))],
                        )
                    )
        except ValueError:
            pass  # a bad retrospective must never fail an otherwise good run
        self._emit("grew", run=run)

    # -- persistence -----------------------------------------------------------
    def _write_manifest(self, run: GuildRun, workspace: Workspace) -> None:
        assert run.charter is not None
        lines = [
            f"# Guild run: {run.goal}",
            "",
            f"**Status:** {run.status.value}  •  **Members:** {len(run.roster)}  •  "
            f"**Quests:** {len(run.quests)}",
            "",
            "## Charter",
            f"- **Mission:** {run.charter.mission}",
        ]
        if run.charter.success_criteria:
            lines.append("- **Success criteria:**")
            lines += [f"  - {c}" for c in run.charter.success_criteria]
        lines += ["", "## Roster"]
        lines += [f"- **{r.title}** — {r.mandate}" for r in run.roster]
        lines += ["", "## Quests"]
        for q in run.quests:
            role = run.role(q.role_id)
            tag = {"done": "[x]", "failed": "[!]", "blocked": "[-]"}.get(q.status.value, "[ ]")
            artifact = f" → `{q.artifact}`" if q.artifact else ""
            lines.append(f"- {tag} **{q.title}** ({role.title if role else '?'}){artifact}")
        workspace.write("MANIFEST.md", "\n".join(lines) + "\n")

    def _persist(self, run: GuildRun) -> None:
        path = self.settings.runs_dir / run.id / "run.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(run.model_dump_json(indent=2), encoding="utf-8")
        self.memory.record_run(run.id, run.goal, run.status.value, run.as_summary())

    @staticmethod
    def load_run(settings: Settings, run_id: str) -> GuildRun:
        path = settings.runs_dir / run_id / "run.json"
        return GuildRun.model_validate_json(Path(path).read_text(encoding="utf-8"))
