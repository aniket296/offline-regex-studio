"""Forensic exporters for extracted regex matches (CSV) and full audit reports (JSON)."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from src.models.regex_models import EvalResult, ReDoSReport, UnitTestResult


def export_matches_csv(eval_result: EvalResult, csv_path: str) -> None:
    """Export extracted matches and dynamic capture-group columns to UTF-8-SIG CSV."""
    target = Path(csv_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    # Determine dynamic group columns across all matches
    max_groups = 0
    group_headers: dict[int, str] = {}
    for match in eval_result.matches:
        if len(match.groups) > max_groups:
            max_groups = len(match.groups)
        for grp in match.groups:
            if grp.group_name and grp.group_index not in group_headers:
                group_headers[grp.group_index] = f"Group_{grp.group_index}_{grp.group_name}"

    dynamic_cols = [
        group_headers.get(idx, f"Group_{idx}") for idx in range(1, max_groups + 1)
    ]
    headers = ["Match_Index", "Start", "End", "Full_Match", *dynamic_cols]

    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        for match in eval_result.matches:
            row = [
                match.match_index,
                match.start,
                match.end,
                match.text,
            ]
            grp_map = {g.group_index: (g.text if g.text is not None else "") for g in match.groups}
            for idx in range(1, max_groups + 1):
                row.append(grp_map.get(idx, ""))
            writer.writerow(row)


def export_audit_json(
    eval_result: EvalResult,
    redos_report: ReDoSReport,
    test_results: list[UnitTestResult],
    json_path: str,
) -> None:
    """Export complete regex evaluation, ReDoS safety analysis, and unit-test results to JSON."""
    target = Path(json_path)
    target.parent.mkdir(parents=True, exist_ok=True)

    passed_count = sum(1 for r in test_results if r.passed)
    payload = {
        "schema_version": "1.0",
        "exported_at_utc": datetime.now(timezone.utc).isoformat(),
        "evaluation": eval_result.to_dict(),
        "redos_analysis": redos_report.to_dict(),
        "unit_tests": {
            "total": len(test_results),
            "passed": passed_count,
            "failed": len(test_results) - passed_count,
            "results": [r.to_dict() for r in test_results],
        },
    }

    target.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
