"""Tests for the LLM abstraction and the offline echo provider."""

from __future__ import annotations

import json

import pytest

from guildhall.llm import EchoProvider, Prompt, parse_json


@pytest.mark.parametrize(
    "raw,expected",
    [
        ('{"a": 1}', {"a": 1}),
        ('```json\n{"a": 1}\n```', {"a": 1}),
        ('sure, here you go:\n{"a": [1, 2]}\nhope that helps', {"a": [1, 2]}),
        ("[1, 2, 3]", [1, 2, 3]),
    ],
)
def test_parse_json_variants(raw, expected):
    assert parse_json(raw) == expected


def test_parse_json_raises_on_garbage():
    with pytest.raises(ValueError):
        parse_json("no json at all")


def test_echo_charter_is_valid_json_with_goal():
    provider = EchoProvider()
    out = provider.run(Prompt("charter", "sys", "usr", {"goal": "Write a blog post"}))
    data = json.loads(out)
    assert data["mission"] == "Write a blog post"
    assert len(data["success_criteria"]) >= 1


def test_echo_roster_returns_roles():
    provider = EchoProvider()
    out = provider.run(Prompt("roster", "s", "u", {"mission": "Ship an app"}))
    roles = json.loads(out)
    assert {r["title"] for r in roles} == {"Strategist", "Builder", "Writer"}


def test_echo_review_rejects_thin_content():
    provider = EchoProvider()
    out = provider.run(Prompt("review", "s", "u", {"artifact_content": "hi", "acceptance": []}))
    assert json.loads(out)["passed"] is False


def test_echo_review_passes_substantial_content():
    provider = EchoProvider()
    content = "This is a thorough artifact. " * 5
    out = provider.run(Prompt("review", "s", "u", {"artifact_content": content, "acceptance": []}))
    assert json.loads(out)["passed"] is True


def test_echo_is_deterministic():
    provider = EchoProvider()
    p = Prompt("charter", "s", "u", {"goal": "same goal"})
    assert provider.run(p) == provider.run(p)


def test_echo_is_protocol_compliant():
    from guildhall.llm import LLMProvider

    assert isinstance(EchoProvider(), LLMProvider)
