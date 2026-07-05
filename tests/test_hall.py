"""End-to-end orchestration tests for the Guildhall runtime."""

from __future__ import annotations

import json

from guildhall.guild import Guildhall
from guildhall.guild.hall import Guildhall as HallClass
from guildhall.llm import EchoProvider
from guildhall.models import Quest, QuestStatus, RunStatus


def test_full_run_succeeds_offline(settings):
    run = Guildhall(settings).run("Write a product one-pager")
    assert run.status is RunStatus.SUCCEEDED
    assert len(run.roster) == 3
    assert all(q.status is QuestStatus.DONE for q in run.quests)


def test_run_writes_artifacts_and_manifest(settings):
    run = Guildhall(settings).run("Write a product one-pager")
    files = sorted(p.name for p in (settings.runs_dir / run.id / "workspace").iterdir())
    assert "MANIFEST.md" in files
    assert any(f.endswith(".md") and f != "MANIFEST.md" for f in files)


def test_run_persists_and_reloads(settings):
    run = Guildhall(settings).run("Write a product one-pager")
    reloaded = HallClass.load_run(settings, run.id)
    assert reloaded.id == run.id
    assert reloaded.status is RunStatus.SUCCEEDED


def test_run_grows_memory(settings):
    hall = Guildhall(settings)
    hall.run("Write a product one-pager")
    stats = hall.memory.stats()
    assert stats["lessons"] >= 1
    assert stats["roles"] == 3
    assert stats["runs"] == 1


def test_dependencies_form_a_dag(settings):
    hall = Guildhall(settings)
    charter = hall._charter("Do the thing")
    roster = hall._recruit(charter)
    quests = hall._plan(charter, roster)
    ids = {q.id for q in quests}
    # every resolved dep points at a real, earlier quest
    seen: set[str] = set()
    for q in quests:
        for dep in q.deps:
            assert dep in ids and dep in seen
        seen.add(q.id)


def test_self_dependency_is_stripped():
    quests = [Quest(title="A", objective="", role_id="r", deps=["@0"])]
    HallClass._resolve_deps(quests)
    assert quests[0].deps == []


class _FailBuildProvider(EchoProvider):
    """Echo, but the review gate always rejects the 'Primary build' artifact."""

    def _review(self, data):  # type: ignore[override]
        if "Primary build" in (data.get("artifact_content") or ""):
            return json.dumps({"passed": False, "score": 0.0, "feedback": "rejected"})
        return super()._review(data)


def test_failed_quest_blocks_dependents(settings):
    hall = Guildhall(settings, provider=_FailBuildProvider())
    run = hall.run("Write a product one-pager")

    build = next(q for q in run.quests if q.title == "Primary build")
    final = next(q for q in run.quests if q.title == "Final deliverable")
    strategy = next(q for q in run.quests if q.title == "Strategy brief")

    assert strategy.status is QuestStatus.DONE
    assert build.status is QuestStatus.FAILED
    assert build.attempts == settings.max_review_retries + 1  # exhausted retries
    assert final.status is QuestStatus.BLOCKED
    assert run.status is RunStatus.FAILED


def test_failed_run_does_not_grow_memory(settings):
    hall = Guildhall(settings, provider=_FailBuildProvider())
    hall.run("Write a product one-pager")
    # roles/lessons only recorded on success; the run itself is still logged
    assert hall.memory.stats()["lessons"] == 0
    assert hall.memory.stats()["runs"] == 1


def test_events_are_emitted(settings):
    seen: list[str] = []
    hall = Guildhall(settings, on_event=lambda kind, _p: seen.append(kind))
    hall.run("Write a product one-pager")
    assert {"charter", "recruit", "plan", "quest_done", "done"} <= set(seen)
