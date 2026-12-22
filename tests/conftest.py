"""Shared pytest fixtures for Offline Regular Expression Testing Studio."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.core.pattern_library import PatternLibrary
from src.core.regex_engine import RegexEvaluationEngine


@pytest.fixture
def engine() -> RegexEvaluationEngine:
    """Provide a fresh RegexEvaluationEngine instance."""
    return RegexEvaluationEngine()


@pytest.fixture
def temp_pattern_library(tmp_path: Path) -> PatternLibrary:
    """Provide a PatternLibrary backed by an isolated temporary JSON file."""
    return PatternLibrary(storage_path=tmp_path / "user_patterns.json")


@pytest.fixture
def sample_log_file(tmp_path: Path) -> Path:
    """Create a temporary multi-line application log file for batch scanning tests."""
    log_file = tmp_path / "app_events.log"
    log_file.write_text(
        "\n".join(
            [
                "2026-12-22T10:00:01Z INFO  service=auth user=alice status=200",
                "2026-12-22T10:00:02Z WARN  service=billing user=bob status=429",
                "2026-12-22T10:00:03Z ERROR service=orders user=carol status=500",
                "2026-12-22T10:00:04Z INFO  healthcheck ok",
                "2026-12-22T10:00:05Z ERROR service=auth user=dave status=401",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return log_file
