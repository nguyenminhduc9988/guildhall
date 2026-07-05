"""Guildhall quickstart — runs fully offline, no API keys required.

    python examples/quickstart.py
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from guildhall import Guildhall, Settings
from guildhall.observability import ConsoleReporter


def main() -> None:
    # Keep this demo's runs/memory in a throwaway directory.
    home = Path(tempfile.mkdtemp(prefix="guildhall-demo-"))
    settings = Settings(provider="echo", home=home)

    hall = Guildhall(settings, on_event=ConsoleReporter().handle)

    # First run: the guild builds a roster from scratch and learns from it.
    hall.run("Design an onboarding flow for a budgeting app")

    # Second run on a related goal: proven roles + lessons are recalled.
    hall.run("Design an onboarding flow for a fitness app")

    print("\nMemory after two runs:", hall.memory.stats())
    print("Artifacts + runs stored under:", home)


if __name__ == "__main__":
    main()
