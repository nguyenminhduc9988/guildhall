"""Tests for the sandboxed workspace and the persistent memory store."""

from __future__ import annotations

import pytest

from guildhall.memory import MemoryStore
from guildhall.models import Lesson, Role
from guildhall.tools import Workspace


def test_workspace_write_read_roundtrip(tmp_path):
    ws = Workspace(tmp_path / "ws")
    path = ws.write("notes/a.md", "hello")
    assert path.read_text() == "hello"
    assert ws.read("notes/a.md") == "hello"
    assert "notes/a.md" in ws.list_files()


def test_workspace_blocks_escape(tmp_path):
    ws = Workspace(tmp_path / "ws")
    with pytest.raises(ValueError):
        ws.write("../escape.md", "nope")
    with pytest.raises(ValueError):
        ws.write("/etc/passwd", "nope")


def test_memory_lessons_recall_by_overlap(tmp_path):
    store = MemoryStore(tmp_path / "m.db")
    store.add_lesson(Lesson(mission="ship app", text="pipelines beat monoliths", tags=["arch"]))
    store.add_lesson(Lesson(mission="write blog", text="hooks improve retention", tags=["blog"]))
    hits = store.recall_lessons("how to write a blog post")
    assert hits and "retention" in hits[0].text


def test_memory_role_use_counts(tmp_path):
    store = MemoryStore(tmp_path / "m.db")
    store.remember_role(Role(title="Builder", mandate="build"))
    store.remember_role(Role(title="Builder", mandate="build better"))
    proven = store.proven_roles()
    assert proven[0].title == "Builder"
    assert store.stats()["roles"] == 1


def test_memory_stats(tmp_path):
    store = MemoryStore(tmp_path / "m.db")
    store.add_lesson(Lesson(mission="m", text="t"))
    store.record_run("run_1", "goal", "succeeded", {"ok": True})
    stats = store.stats()
    assert stats["lessons"] == 1 and stats["runs"] == 1
