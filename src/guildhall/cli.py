"""Command-line interface for Guildhall (the ``guild`` command)."""

from __future__ import annotations

import json

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from . import __version__
from .config import Settings
from .guild import Guildhall
from .memory import MemoryStore
from .observability import ConsoleReporter

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Assemble a guild of AI agents that self-builds, self-runs, and self-grows.",
)
console = Console()


def _settings(
    provider: str,
    model: str,
    temperature: float,
    max_members: int,
    max_parallel: int,
    retries: int,
) -> Settings:
    overrides = {
        "provider": provider,
        "model": model,
        "temperature": temperature,
        "max_members": max_members,
        "max_parallel": max_parallel,
        "max_review_retries": retries,
    }
    return Settings.load({k: v for k, v in overrides.items() if v is not None})


@app.command()
def run(
    goal: str = typer.Argument(..., help="The goal to charter the guild with."),
    provider: str = typer.Option("echo", "--provider", "-p", help="'echo' (offline) or 'litellm'."),
    model: str = typer.Option("gpt-4o-mini", "--model", "-m", help="litellm model id."),
    temperature: float = typer.Option(0.4, "--temperature", "-t"),
    max_members: int = typer.Option(6, "--max-members"),
    max_parallel: int = typer.Option(4, "--max-parallel"),
    retries: int = typer.Option(2, "--retries", help="Review retries per quest."),
    as_json: bool = typer.Option(False, "--json", help="Print the run summary as JSON."),
) -> None:
    """Run a goal end-to-end through a self-organising guild."""
    settings = _settings(provider, model, temperature, max_members, max_parallel, retries)
    reporter = None if as_json else ConsoleReporter(console)
    hall = Guildhall(settings, on_event=reporter.handle if reporter else None)

    if not as_json:
        console.print(Panel.fit(f"[bold]🏰 Guildhall[/bold]\n{goal}", border_style="cyan"))
    guild_run = hall.run(goal)

    if as_json:
        console.print_json(json.dumps(guild_run.as_summary()))
    else:
        console.print(f"\n[bold]Artifacts written to:[/bold] [green]{guild_run.workspace}[/green]")
        raise typer.Exit(0 if guild_run.status.value == "succeeded" else 1)


@app.command()
def plan(
    goal: str = typer.Argument(..., help="The goal to charter (charter + roster + DAG only)."),
    provider: str = typer.Option("echo", "--provider", "-p"),
    model: str = typer.Option("gpt-4o-mini", "--model", "-m"),
    max_members: int = typer.Option(6, "--max-members"),
) -> None:
    """Preview the charter, roster and quest DAG without executing anything."""
    settings = _settings(provider, model, 0.4, max_members, 4, 2)
    hall = Guildhall(settings)
    charter = hall._charter(goal)  # noqa: SLF001 - intentional preview access
    roster = hall._recruit(charter)
    quests = hall._plan(charter, roster)

    console.print(Panel.fit(f"[bold]Mission[/bold]\n{charter.mission}", border_style="cyan"))
    table = Table("Quest", "Role", "Depends on", "Artifact", title="Quest DAG")
    role_by_id = {r.id: r.title for r in roster}
    title_by_id = {q.id: q.title for q in quests}
    for q in quests:
        deps = ", ".join(title_by_id.get(d, d) for d in q.deps) or "—"
        table.add_row(q.title, role_by_id.get(q.role_id, "?"), deps, q.artifact or "—")
    console.print(table)


@app.command()
def memory(
    query: str | None = typer.Argument(None, help="Optional text to recall lessons for."),
) -> None:
    """Inspect the guild's grown memory: stats, proven roles, and lessons."""
    settings = Settings.load()
    store = MemoryStore(settings.memory_path)
    stats = store.stats()
    console.print(
        f"[bold]🧠 Memory[/bold] — {stats['lessons']} lessons, "
        f"{stats['roles']} proven roles, {stats['runs']} runs "
        f"[dim]({settings.memory_path})[/dim]"
    )
    roles = store.proven_roles(limit=8)
    if roles:
        table = Table("Proven role", "Mandate", title="Roster memory")
        for r in roles:
            table.add_row(r.title, r.mandate)
        console.print(table)
    lessons = store.recall_lessons(query) if query else []
    if query:
        console.print(f"\n[bold]Lessons relevant to:[/bold] {query}")
        if not lessons:
            console.print("  [dim](none yet)[/dim]")
        for le in lessons:
            console.print(f"  • {le.text}")
    store.close()


@app.command()
def runs() -> None:
    """List recorded runs."""
    settings = Settings.load()
    if not settings.runs_dir.exists():
        console.print("[dim]No runs yet.[/dim]")
        return
    table = Table("Run", "Status", "Goal", title="Guild runs")
    for run_dir in sorted(settings.runs_dir.iterdir(), reverse=True):
        rj = run_dir / "run.json"
        if rj.is_file():
            data = json.loads(rj.read_text())
            table.add_row(data["id"], data.get("status", "?"), data.get("goal", "")[:60])
    console.print(table)


@app.command()
def version() -> None:
    """Print the Guildhall version."""
    console.print(f"guildhall {__version__}")


def main() -> None:  # pragma: no cover - console entry point
    app()


if __name__ == "__main__":  # pragma: no cover
    main()
