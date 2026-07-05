"""Guildhall — assemble a guild of AI agents that self-builds a roster,
self-runs a task DAG, and self-grows a memory of lessons.

Quick start (no API key needed)::

    from guildhall import Guildhall

    run = Guildhall().run("Draft a launch plan for a productivity app")
    print(run.as_summary())
"""

from __future__ import annotations

from .config import Settings
from .guild import Guildhall
from .memory import MemoryStore
from .models import Charter, GuildRun, Quest, QuestStatus, Role, RunStatus, Verdict

__version__ = "0.1.0"

__all__ = [
    "Guildhall",
    "Settings",
    "MemoryStore",
    "Charter",
    "GuildRun",
    "Quest",
    "QuestStatus",
    "Role",
    "RunStatus",
    "Verdict",
    "__version__",
]
