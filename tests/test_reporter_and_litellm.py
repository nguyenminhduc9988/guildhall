"""Tests for the console reporter and the litellm adapter (mocked)."""

from __future__ import annotations

import sys
import types

from rich.console import Console

from guildhall.guild import Guildhall
from guildhall.llm import Prompt
from guildhall.observability import ConsoleReporter


def test_reporter_renders_full_run(settings):
    console = Console(record=True, width=100)
    reporter = ConsoleReporter(console)
    Guildhall(settings, on_event=reporter.handle).run("Write a short memo")
    text = console.export_text()
    assert "Charter" in text
    assert "Recruited" in text
    assert "Run succeeded" in text


def test_reporter_ignores_unknown_events():
    reporter = ConsoleReporter(Console(record=True))
    reporter.handle("not_a_real_event", {})  # must not raise


def test_litellm_provider_calls_completion(monkeypatch):
    calls: dict[str, object] = {}

    def fake_completion(**kwargs):
        calls.update(kwargs)
        message = types.SimpleNamespace(content='{"mission": "ok"}')
        choice = types.SimpleNamespace(message=message)
        return types.SimpleNamespace(choices=[choice])

    fake_litellm = types.ModuleType("litellm")
    fake_litellm.completion = fake_completion  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "litellm", fake_litellm)

    from guildhall.llm.litellm_provider import LiteLLMProvider

    provider = LiteLLMProvider("gpt-4o-mini", api_key="sk-test")
    out = provider.run(Prompt("charter", "sys", "user", {}))
    assert out == '{"mission": "ok"}'
    assert calls["model"] == "gpt-4o-mini"
    assert calls["api_key"] == "sk-test"
    # structured kinds request JSON output
    assert calls["response_format"] == {"type": "json_object"}


def test_build_provider_selects_echo():
    from guildhall.config import Settings
    from guildhall.llm import EchoProvider, build_provider

    assert isinstance(build_provider(Settings(provider="echo")), EchoProvider)
