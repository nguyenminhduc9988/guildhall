"""A Rich-based reporter that narrates a guild run as it happens."""

from __future__ import annotations

from rich.console import Console

from ..models import Quest, Verdict

_STATUS_STYLE = {
    "done": "bold green",
    "failed": "bold red",
    "blocked": "yellow",
    "running": "cyan",
}


class ConsoleReporter:
    """Turns Guildhall events into readable console output.

    Attach with ``Guildhall(on_event=ConsoleReporter().handle)``.
    """

    def __init__(self, console: Console | None = None) -> None:
        self.console = console or Console()

    def handle(self, kind: str, payload: dict) -> None:
        method = getattr(self, f"_{kind}", None)
        if method:
            method(payload)

    def _charter(self, payload: dict) -> None:
        charter = payload["charter"]
        self.console.print(f"[bold]📜 Charter:[/bold] {charter.mission}")

    def _recruit(self, payload: dict) -> None:
        roster = payload["roster"]
        titles = ", ".join(r.title for r in roster)
        self.console.print(f"[bold]🧑‍🤝‍🧑 Recruited {len(roster)}:[/bold] {titles}")

    def _plan(self, payload: dict) -> None:
        quests = payload["quests"]
        self.console.print(f"[bold]🗺️  Planned {len(quests)} quests[/bold]")

    def _quest_start(self, payload: dict) -> None:
        quest: Quest = payload["quest"]
        self.console.print(f"  [cyan]▶[/cyan] {quest.title}")

    def _review(self, payload: dict) -> None:
        quest: Quest = payload["quest"]
        verdict: Verdict = payload["verdict"]
        mark = "[green]✔[/green]" if verdict.passed else "[yellow]↻[/yellow]"
        self.console.print(
            f"    {mark} review of [italic]{quest.title}[/italic] "
            f"(score {verdict.score:.2f}, attempt {payload['attempt']})"
        )

    def _quest_done(self, payload: dict) -> None:
        quest: Quest = payload["quest"]
        self.console.print(f"  [green]✓[/green] {quest.title} → [dim]{quest.artifact}[/dim]")

    def _quest_failed(self, payload: dict) -> None:
        quest: Quest = payload["quest"]
        self.console.print(f"  [red]✗ {quest.title} failed after {quest.attempts} attempts[/red]")

    def _quest_blocked(self, payload: dict) -> None:
        quest: Quest = payload["quest"]
        self.console.print(f"  [yellow]⊘ {quest.title} blocked (upstream failed)[/yellow]")

    def _done(self, payload: dict) -> None:
        run = payload["run"]
        style = _STATUS_STYLE.get(run.status.value, "bold")
        self.console.print(
            f"\n[{style}]● Run {run.status.value}[/{style}] — workspace: [dim]{run.workspace}[/dim]"
        )
