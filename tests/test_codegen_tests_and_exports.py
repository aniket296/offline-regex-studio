"""Unit tests for 5-language codegen, unit-test runner, batch scanner, cookbook, and exporters."""

from __future__ import annotations

import csv
import json
import threading
from pathlib import Path

import pytest

from src.core.code_generator import SUPPORTED_LANGUAGES, generate_code
from src.core.pattern_explainer import analyze_redos_risk
from src.core.pattern_library import BUILTIN_PATTERNS, PatternLibrary
from src.core.regex_engine import RegexEvaluationEngine
from src.core.report_exporter import export_audit_json, export_matches_csv
from src.core.unit_test_runner import run_unit_tests, scan_file_batch
from src.models.regex_models import (
    AssertionType,
    EngineFlavor,
    RegexFlags,
    UnitTestCase,
)


@pytest.mark.parametrize("language", SUPPORTED_LANGUAGES)
def test_code_generator_all_five_languages(language: str) -> None:
    pattern = r'(?P<url>https?://[\w./-]+)\s+"ok"'
    flags = RegexFlags(ignore_case=True, multiline=True, dotall=False, verbose=False)
    snippet = generate_code(language, pattern, flags, replacement=r"[LINK]")

    assert snippet.strip()
    assert "[LINK]" in snippet
    if language == "Python":
        assert "re.compile(" in snippet and "re.IGNORECASE" in snippet
    elif language == "JavaScript":
        assert "/(?P<url>https?:\\/\\/[\\w.\\/-]+)" in snippet and "/gim;" in snippet
    elif language == "Java":
        assert "Pattern.compile(" in snippet and "Pattern.CASE_INSENSITIVE" in snippet
    elif language == "Go":
        assert "regexp.MustCompile(" in snippet and "(?im)" in snippet
    elif language == "C#":
        assert "RegexOptions.IgnoreCase" in snippet and '""ok""' in snippet


def test_code_generator_unsupported_language_raises() -> None:
    with pytest.raises(ValueError):
        generate_code("Rust", r"\d+", RegexFlags())


def test_unit_test_runner_assertions() -> None:
    cases = [
        UnitTestCase("t1", "Matches digits", "order-42", AssertionType.MUST_MATCH, "42"),
        UnitTestCase("t2", "Wrong expected", "order-99", AssertionType.MUST_MATCH, "42"),
        UnitTestCase("t3", "Full match pass", "12345", AssertionType.FULL_MATCH),
        UnitTestCase("t4", "Full match fail", "12345abc", AssertionType.FULL_MATCH),
        UnitTestCase("t5", "Negative pass", "no-digits", AssertionType.MUST_NOT_MATCH),
        UnitTestCase("t6", "Negative fail", "has 1 digit", AssertionType.MUST_NOT_MATCH),
    ]
    results = run_unit_tests(r"\d+", RegexFlags(), cases, flavor=EngineFlavor.REGEX)
    assert [r.passed for r in results] == [True, False, True, False, True, False]


def test_batch_file_scanner_and_cancellation(sample_log_file: Path) -> None:
    lines, stats = scan_file_batch(
        str(sample_log_file),
        r"status=(?P<code>[45]\d{2})",
        RegexFlags(),
        flavor=EngineFlavor.REGEX,
    )
    assert stats["error"] is None
    assert stats["lines_scanned"] == 5
    assert stats["matching_lines"] == 3
    assert stats["total_matches"] == 3
    assert [ln.line_number for ln in lines] == [2, 3, 5]

    cancel = threading.Event()
    cancel.set()
    c_lines, c_stats = scan_file_batch(
        str(sample_log_file),
        r"status=\d{3}",
        RegexFlags(),
        cancel_event=cancel,
    )
    assert c_stats["cancelled"] is True
    assert len(c_lines) == 0


def test_pattern_library_cookbook_and_persistence(temp_pattern_library: PatternLibrary) -> None:
    assert len(BUILTIN_PATTERNS) >= 10
    assert len(temp_pattern_library.search("email")) >= 1
    assert len(temp_pattern_library.search("semver")) >= 1

    created = temp_pattern_library.save_user_pattern(
        name="Invoice ID",
        pattern=r"INV-\d{6}",
        category="Finance",
        flags="im",
        description="Matches invoice identifiers",
        sample_text="INV-004512",
        replacement="REDACTED",
    )
    # Reload from disk to verify persistence
    reloaded = PatternLibrary(storage_path=temp_pattern_library.storage_path)
    found = reloaded.get_by_id(created.pattern_id)
    assert found is not None
    assert found.name == "Invoice ID"
    assert found.builtin is False

    assert reloaded.delete_user_pattern(created.pattern_id) is True
    assert reloaded.get_by_id(created.pattern_id) is None
    assert reloaded.delete_user_pattern("builtin-email") is False


def test_csv_and_json_report_exporters(engine: RegexEvaluationEngine, tmp_path: Path) -> None:
    pattern = r"(?P<user>\w+)@(?P<host>\w+\.\w+)"
    flags = RegexFlags()
    eval_res = engine.evaluate(pattern, "a@b.com and c@d.org", flags)
    redos_rep = analyze_redos_risk(pattern)
    unit_res = run_unit_tests(
        pattern,
        flags,
        [UnitTestCase("u1", "Email ok", "a@b.com", AssertionType.FULL_MATCH)],
    )

    csv_path = tmp_path / "matches.csv"
    export_matches_csv(eval_res, str(csv_path))
    rows = list(csv.reader(csv_path.open("r", encoding="utf-8-sig")))
    assert rows[0] == ["Match_Index", "Start", "End", "Full_Match", "Group_1_user", "Group_2_host"]
    assert len(rows) == 3
    assert rows[1][3:] == ["a@b.com", "a", "b.com"]

    json_path = tmp_path / "audit.json"
    export_audit_json(eval_res, redos_rep, unit_res, str(json_path))
    audit = json.loads(json_path.read_text(encoding="utf-8"))
    assert audit["evaluation"]["match_count"] == 2
    assert audit["redos_analysis"]["risk_level"] == "LOW"
    assert audit["unit_tests"]["passed"] == 1
    assert audit["unit_tests"]["total"] == 1
