"""Tests for configuration layering and the CLI surface."""

from __future__ import annotations

from typer.testing import CliRunner

from guildhall.cli import app
from guildhall.config import Settings

runner = CliRunner()


def test_settings_defaults():
    s = Settings(provider="echo")
    assert s.provider == "echo"
    assert s.runs_dir.name == "runs"


def test_settings_yaml_layering(tmp_path, monkeypatch):
    (tmp_path / "guildhall.yaml").write_text("provider: echo\nmax_members: 9\n")
    monkeypatch.chdir(tmp_path)
    s = Settings.load()
    assert s.max_members == 9


def test_settings_env_overrides_yaml(tmp_path, monkeypatch):
    (tmp_path / "guildhall.yaml").write_text("max_members: 9\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GUILD_MAX_MEMBERS", "3")
    assert Settings.load().max_members == 3


def test_cli_version():
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert "guildhall" in result.stdout


def test_cli_plan(tmp_path, monkeypatch):
    monkeypatch.setenv("GUILD_HOME", str(tmp_path))
    result = runner.invoke(app, ["plan", "Build a demo"])
    assert result.exit_code == 0
    assert "Quest DAG" in result.stdout


def test_cli_run_and_memory(tmp_path, monkeypatch):
    monkeypatch.setenv("GUILD_HOME", str(tmp_path))
    run_result = runner.invoke(app, ["run", "Build a demo", "--json"])
    assert run_result.exit_code == 0
    assert "succeeded" in run_result.stdout

    mem_result = runner.invoke(app, ["memory"])
    assert mem_result.exit_code == 0
    assert "Memory" in mem_result.stdout
