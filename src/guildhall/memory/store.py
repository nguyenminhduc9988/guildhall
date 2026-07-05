"""SQLite-backed guild memory.

Deliberately plain SQLite (no vector database, no external service): memory is a
single file you can open with ``sqlite3`` and read. Relevance uses transparent
keyword overlap rather than opaque embeddings, which is fast, dependency-free,
and good enough to surface prior lessons and proven roles into new runs.
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from pathlib import Path

from ..models import Lesson, Role

_WORD_RE = re.compile(r"[a-z0-9]+")
_STOP = {"the", "a", "an", "and", "or", "for", "to", "of", "with", "in", "on", "is"}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS lessons (
    id         TEXT PRIMARY KEY,
    mission    TEXT NOT NULL,
    text       TEXT NOT NULL,
    tags       TEXT NOT NULL,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS roles (
    title      TEXT PRIMARY KEY,
    mandate    TEXT NOT NULL,
    skills     TEXT NOT NULL,
    uses       INTEGER NOT NULL DEFAULT 1,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id         TEXT PRIMARY KEY,
    goal       TEXT NOT NULL,
    status     TEXT NOT NULL,
    summary    TEXT NOT NULL,
    created_at REAL NOT NULL
);
"""


def _tokens(text: str) -> set[str]:
    return {w for w in _WORD_RE.findall(text.lower()) if w not in _STOP and len(w) > 2}


class MemoryStore:
    """Persistent store of lessons, proven roles, and run history."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path))
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # -- lessons ---------------------------------------------------------------
    def add_lesson(self, lesson: Lesson) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO lessons VALUES (?,?,?,?,?)",
            (
                lesson.id,
                lesson.mission,
                lesson.text,
                json.dumps(lesson.tags),
                lesson.created_at,
            ),
        )
        self._conn.commit()

    def recall_lessons(self, query: str, limit: int = 5) -> list[Lesson]:
        """Return lessons most relevant to ``query`` by keyword overlap."""
        wanted = _tokens(query)
        scored: list[tuple[float, Lesson]] = []
        for row in self._conn.execute("SELECT * FROM lessons"):
            lesson = Lesson(
                id=row["id"],
                mission=row["mission"],
                text=row["text"],
                tags=json.loads(row["tags"]),
                created_at=row["created_at"],
            )
            corpus = _tokens(lesson.mission + " " + lesson.text + " " + " ".join(lesson.tags))
            overlap = len(wanted & corpus)
            if overlap:
                # Recency breaks ties, mildly.
                scored.append((overlap + lesson.created_at * 1e-12, lesson))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [lesson for _, lesson in scored[:limit]]

    # -- roles -----------------------------------------------------------------
    def remember_role(self, role: Role) -> None:
        now = time.time()
        cur = self._conn.execute("SELECT uses FROM roles WHERE title = ?", (role.title,))
        row = cur.fetchone()
        uses = (row["uses"] + 1) if row else 1
        self._conn.execute(
            "INSERT OR REPLACE INTO roles VALUES (?,?,?,?,?)",
            (role.title, role.mandate, json.dumps(role.skills), uses, now),
        )
        self._conn.commit()

    def proven_roles(self, limit: int = 10) -> list[Role]:
        rows = self._conn.execute(
            "SELECT * FROM roles ORDER BY uses DESC, updated_at DESC LIMIT ?", (limit,)
        )
        return [
            Role(title=r["title"], mandate=r["mandate"], skills=json.loads(r["skills"]))
            for r in rows
        ]

    # -- runs ------------------------------------------------------------------
    def record_run(self, run_id: str, goal: str, status: str, summary: dict) -> None:
        self._conn.execute(
            "INSERT OR REPLACE INTO runs VALUES (?,?,?,?,?)",
            (run_id, goal, status, json.dumps(summary), time.time()),
        )
        self._conn.commit()

    def stats(self) -> dict[str, int]:
        def count(table: str) -> int:
            return int(self._conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])

        return {
            "lessons": count("lessons"),
            "roles": count("roles"),
            "runs": count("runs"),
        }
