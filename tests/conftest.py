"""Shared fixtures."""

from __future__ import annotations

import pytest

from guildhall.config import Settings


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(provider="echo", home=tmp_path, max_parallel=2, max_review_retries=1)
