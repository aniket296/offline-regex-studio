"""Unit tests for dual-flavor RegexEvaluationEngine, flags, groups, substitution, and timeouts."""

from __future__ import annotations

import pytest

from src.core.regex_engine import RegexEvaluationEngine
from src.models.regex_models import EngineFlavor, RegexFlags


@pytest.mark.parametrize("flavor", [EngineFlavor.REGEX, EngineFlavor.STDLIB_RE])
def test_basic_matching_and_named_groups(engine: RegexEvaluationEngine, flavor: EngineFlavor) -> None:
    pattern = r"(?P<user>[\w.]+)@(?P<domain>[A-Za-z0-9.-]+\.[A-Za-z]{2,})"
    text = "Reach alice.dev@example.com or bob@corp.org today."
    result = engine.evaluate(pattern, text, RegexFlags(), flavor=flavor)

    assert result.is_valid
    assert not result.timed_out
    assert not result.truncated
    assert result.match_count == 2
    assert result.total_groups == 4

    first = result.matches[0]
    assert first.text == "alice.dev@example.com"
    assert first.groups[0].group_name == "user"
    assert first.groups[0].text == "alice.dev"
    assert first.groups[1].group_name == "domain"
    assert first.groups[1].text == "example.com"


@pytest.mark.parametrize("flavor", [EngineFlavor.REGEX, EngineFlavor.STDLIB_RE])
def test_flags_ignore_case_multiline_dotall_verbose(
    engine: RegexEvaluationEngine, flavor: EngineFlavor
) -> None:
    # Ignore case
    r_ic = engine.evaluate(r"hello", "HELLO Hello", RegexFlags(ignore_case=True), flavor=flavor)
    assert r_ic.match_count == 2

    # Multiline anchors
    r_ml = engine.evaluate(r"^line\d$", "line1\nline2\nother", RegexFlags(multiline=True), flavor=flavor)
    assert r_ml.match_count == 2

    # DotAll
    r_dot = engine.evaluate(r"start.*end", "start\nmiddle\nend", RegexFlags(dotall=True), flavor=flavor)
    assert r_dot.match_count == 1
    r_nodot = engine.evaluate(r"start.*end", "start\nmiddle\nend", RegexFlags(dotall=False), flavor=flavor)
    assert r_nodot.match_count == 0

    # Verbose
    verbose_pat = r"""
        \d{3}   # area code
        -
        \d{4}   # line number
    """
    r_verb = engine.evaluate(verbose_pat, "Call 555-1234 now", RegexFlags(verbose=True), flavor=flavor)
    assert r_verb.match_count == 1
    assert r_verb.matches[0].text == "555-1234"


@pytest.mark.parametrize("flavor", [EngineFlavor.REGEX, EngineFlavor.STDLIB_RE])
def test_substitution_with_numbered_and_named_backreferences(
    engine: RegexEvaluationEngine, flavor: EngineFlavor
) -> None:
    res_num = engine.evaluate(
        r"(\d{4})-(\d{2})-(\d{2})",
        "Dates: 2026-12-22 and 2025-01-05",
        RegexFlags(),
        flavor=flavor,
        replacement=r"\3/\2/\1",
    )
    assert res_num.is_valid
    assert res_num.substitution_count == 2
    assert res_num.substituted_text == "Dates: 22/12/2026 and 05/01/2025"

    res_named = engine.evaluate(
        r"(?P<key>\w+)=(?P<val>\d+)",
        "a=10 b=20",
        RegexFlags(),
        flavor=flavor,
        replacement=r"\g<key>:\g<val>",
    )
    assert res_named.is_valid
    assert res_named.substitution_count == 2
    assert res_named.substituted_text == "a:10 b:20"


def test_empty_pattern_and_invalid_syntax(engine: RegexEvaluationEngine) -> None:
    empty = engine.evaluate("", "some text", RegexFlags(), replacement="X")
    assert empty.is_valid
    assert empty.match_count == 0
    assert empty.substituted_text == "some text"

    bad = engine.evaluate(r"(unclosed[class", "text", RegexFlags())
    assert not bad.is_valid
    assert bad.error_message is not None
    assert "syntax error" in bad.error_message.lower()


def test_invalid_substitution_backref_handled_cleanly(engine: RegexEvaluationEngine) -> None:
    res = engine.evaluate(r"(\d+)", "123", RegexFlags(), replacement=r"\g<missing>")
    assert not res.is_valid
    assert res.error_message is not None
    assert "substitution error" in res.error_message.lower()


def test_match_cap_truncation_and_zero_length_guard(engine: RegexEvaluationEngine) -> None:
    res = engine.evaluate(r"a", "a" * 50, RegexFlags(), max_matches=10)
    assert res.is_valid
    assert res.match_count == 10
    assert res.truncated

    # Zero-width anchor pattern must not hang
    zero = engine.evaluate(r"^", "line1\nline2", RegexFlags(multiline=True))
    assert zero.is_valid
    assert zero.match_count == 2


def test_regex_engine_real_redos_timeout_protection(engine: RegexEvaluationEngine) -> None:
    # Overlapping alternation in repetition triggers exponential backtracking on non-matching tail
    res = engine.evaluate(
        r"(a|aa)+$",
        "a" * 34 + "!",
        RegexFlags(multiline=False),
        flavor=EngineFlavor.REGEX,
        timeout_ms=60,
    )
    assert res.timed_out
    assert not res.is_valid
    assert res.error_message is not None
    assert "timed out" in res.error_message.lower()
