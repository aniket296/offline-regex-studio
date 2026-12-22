"""Built-in regex unit-test assertion runner and streaming local batch file scanner."""

from __future__ import annotations

import re
import threading
import time
from pathlib import Path
from typing import Any, Optional

import regex

from src.core.regex_engine import RegexEvaluationEngine
from src.models.regex_models import (
    AssertionType,
    BatchMatchLine,
    EngineFlavor,
    RegexFlags,
    UnitTestCase,
    UnitTestResult,
)


def run_unit_tests(
    pattern: str,
    flags: RegexFlags,
    test_cases: list[UnitTestCase],
    flavor: EngineFlavor = EngineFlavor.REGEX,
    timeout_ms: int = 300,
) -> list[UnitTestResult]:
    """Execute a suite of regex assertion test cases against `pattern`."""
    if not test_cases:
        return []

    if not pattern:
        return [
            UnitTestResult(
                test_case=tc,
                passed=False,
                actual_summary="Empty pattern",
                duration_ms=0.0,
            )
            for tc in test_cases
        ]

    try:
        compiled = RegexEvaluationEngine.compile_pattern(pattern, flags, flavor)
    except (re.error, regex.error) as exc:
        err = f"Invalid pattern: {exc}"
        return [
            UnitTestResult(
                test_case=tc,
                passed=False,
                actual_summary=err,
                duration_ms=0.0,
            )
            for tc in test_cases
        ]

    timeout_sec = max(0.01, timeout_ms / 1000.0)
    results: list[UnitTestResult] = []

    for tc in test_cases:
        t0 = time.perf_counter()
        passed = False
        summary = ""
        try:
            if tc.assertion == AssertionType.FULL_MATCH:
                if flavor == EngineFlavor.REGEX:
                    m = compiled.fullmatch(tc.input_text, timeout=timeout_sec)
                else:
                    m = compiled.fullmatch(tc.input_text)
                if m is not None:
                    matched_str = m.group(0)
                    if tc.expected_match is not None and tc.expected_match != "":
                        passed = matched_str == tc.expected_match
                        summary = (
                            f"Full match '{matched_str}'"
                            if passed
                            else f"Expected '{tc.expected_match}', got '{matched_str}'"
                        )
                    else:
                        passed = True
                        summary = f"Full match '{matched_str}'"
                else:
                    passed = False
                    summary = "No full match"

            elif tc.assertion == AssertionType.MUST_MATCH:
                if flavor == EngineFlavor.REGEX:
                    m = compiled.search(tc.input_text, timeout=timeout_sec)
                else:
                    m = compiled.search(tc.input_text)
                if m is not None:
                    matched_str = m.group(0)
                    if tc.expected_match is not None and tc.expected_match != "":
                        passed = matched_str == tc.expected_match
                        summary = (
                            f"Matched '{matched_str}'"
                            if passed
                            else f"Expected '{tc.expected_match}', got '{matched_str}'"
                        )
                    else:
                        passed = True
                        summary = f"Matched '{matched_str}' at [{m.start()}:{m.end()}]"
                else:
                    passed = False
                    summary = "No match found"

            elif tc.assertion == AssertionType.MUST_NOT_MATCH:
                if flavor == EngineFlavor.REGEX:
                    m = compiled.search(tc.input_text, timeout=timeout_sec)
                else:
                    m = compiled.search(tc.input_text)
                if m is None:
                    passed = True
                    summary = "Correctly did not match"
                else:
                    passed = False
                    summary = f"Unexpected match '{m.group(0)}' at [{m.start()}:{m.end()}]"

        except TimeoutError:
            passed = False
            summary = f"Timed out after {timeout_ms} ms"
        except (re.error, regex.error) as exc:
            passed = False
            summary = f"Error: {exc}"

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        results.append(
            UnitTestResult(
                test_case=tc,
                passed=passed,
                actual_summary=summary,
                duration_ms=elapsed_ms,
            )
        )

    return results


def scan_file_batch(
    file_path: str,
    pattern: str,
    flags: RegexFlags,
    flavor: EngineFlavor = EngineFlavor.REGEX,
    max_matching_lines: int = 2000,
    cancel_event: Optional[threading.Event] = None,
    line_timeout_ms: int = 200,
) -> tuple[list[BatchMatchLine], dict[str, Any]]:
    """Stream a local text/log/csv file line-by-line and collect matching lines."""
    t0 = time.perf_counter()
    stats: dict[str, Any] = {
        "file_path": file_path,
        "lines_scanned": 0,
        "matching_lines": 0,
        "total_matches": 0,
        "truncated": False,
        "cancelled": False,
        "duration_ms": 0.0,
        "error": None,
    }
    results: list[BatchMatchLine] = []

    if not pattern:
        stats["error"] = "Pattern is empty."
        return results, stats

    target = Path(file_path)
    if not target.is_file():
        stats["error"] = f"File not found: {file_path}"
        return results, stats

    try:
        compiled = RegexEvaluationEngine.compile_pattern(pattern, flags, flavor)
    except (re.error, regex.error) as exc:
        stats["error"] = f"Invalid regex pattern: {exc}"
        return results, stats

    timeout_sec = max(0.01, line_timeout_ms / 1000.0)

    try:
        with target.open("r", encoding="utf-8", errors="replace") as handle:
            for line_num, raw_line in enumerate(handle, start=1):
                if cancel_event is not None and cancel_event.is_set():
                    stats["cancelled"] = True
                    break

                stats["lines_scanned"] = line_num
                clean_line = raw_line.rstrip("\r\n")

                try:
                    if flavor == EngineFlavor.REGEX:
                        matches = list(compiled.finditer(clean_line, timeout=timeout_sec))
                    else:
                        matches = list(compiled.finditer(clean_line))
                except TimeoutError:
                    stats["error"] = f"Timeout on line {line_num}"
                    break

                if matches:
                    snippets = [m.group(0) for m in matches[:10]]
                    stats["matching_lines"] += 1
                    stats["total_matches"] += len(matches)
                    if len(results) < max_matching_lines:
                        results.append(
                            BatchMatchLine(
                                line_number=line_num,
                                line_text=clean_line[:500],
                                match_count=len(matches),
                                matched_snippets=snippets,
                            )
                        )
                    else:
                        stats["truncated"] = True
    except OSError as exc:
        stats["error"] = f"I/O error: {exc}"

    stats["duration_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
    return results, stats
