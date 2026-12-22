"""Unit tests for Regex AST parser, Plain-English explainer, and static ReDoS analyzer."""

from __future__ import annotations

from src.core.pattern_explainer import (
    analyze_redos_risk,
    flatten_explanation,
    parse_regex_ast,
)
from src.models.regex_models import ReDoSRiskLevel


def test_parse_regex_ast_complex_constructs() -> None:
    pattern = r"^(?P<proto>https?)://(?:[\w.-]+)(?=/)(\d{1,3})\1$"
    nodes = parse_regex_ast(pattern)
    rows = flatten_explanation(nodes)

    node_types = {r[1] for r in rows}
    assert "ANCHOR" in node_types
    assert "GROUP" in node_types
    assert "CHAR_CLASS" in node_types
    assert "LOOKAROUND" in node_types
    assert "QUANTIFIER" in node_types
    assert "BACKREF" in node_types
    assert any("proto" in r[3] for r in rows)


def test_parse_regex_ast_incomplete_and_malformed_patterns_do_not_crash() -> None:
    for incomplete in ["", "(", "[a-z", "\\", "(?P<name>abc", "foo|bar(", "[\\"]:
        nodes = parse_regex_ast(incomplete)
        rows = flatten_explanation(nodes)
        assert isinstance(rows, list)


def test_redos_analyzer_high_risk_nested_quantifiers() -> None:
    for risky in [r"(a+)+$", r"([a-z]+)*", r"(.*a){10}", r"(a{2,})+"]:
        report = analyze_redos_risk(risky)
        assert report.risk_level == ReDoSRiskLevel.HIGH, f"Expected HIGH for {risky}"
        assert any(w.code == "REDOS_NESTED_QUANTIFIER" for w in report.warnings)
        assert all(w.mitigation for w in report.warnings)


def test_redos_analyzer_high_risk_overlapping_alternation() -> None:
    for risky in [r"(a|a)+", r"(\w|\d)+", r"(foo|foobar)+"]:
        report = analyze_redos_risk(risky)
        assert report.risk_level == ReDoSRiskLevel.HIGH, f"Expected HIGH for {risky}"
        assert any(w.code == "REDOS_OVERLAPPING_ALT" for w in report.warnings)


def test_redos_analyzer_medium_risk_wildcards() -> None:
    rep_adj = analyze_redos_risk(r"foo.*.*bar")
    assert rep_adj.risk_level == ReDoSRiskLevel.MEDIUM
    assert any(w.code == "REDOS_ADJACENT_WILDCARDS" for w in rep_adj.warnings)

    rep_lead = analyze_redos_risk(r".*needle$")
    assert rep_lead.risk_level == ReDoSRiskLevel.MEDIUM
    assert any(w.code == "REDOS_LEADING_WILDCARD" for w in rep_lead.warnings)


def test_redos_analyzer_low_risk_safe_and_atomic_patterns() -> None:
    for safe in [r"^\d{4}-\d{2}-\d{2}$", r"(?>a+)+$", r"a++$", r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+$"]:
        report = analyze_redos_risk(safe)
        assert report.risk_level == ReDoSRiskLevel.LOW, f"Expected LOW for {safe}"
        assert len(report.warnings) == 0
