"""Strongly-typed domain models for Offline Regular Expression Testing Studio."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class EngineFlavor(str, Enum):
    """Supported regular expression evaluation engines."""

    REGEX = "regex"
    STDLIB_RE = "re"


class ReDoSRiskLevel(str, Enum):
    """Static catastrophic backtracking (ReDoS) risk classification."""

    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class AssertionType(str, Enum):
    """Supported assertion modes for built-in regex unit tests."""

    MUST_MATCH = "Must Match"
    FULL_MATCH = "Full Match"
    MUST_NOT_MATCH = "Must Not Match"


@dataclass
class RegexFlags:
    """Standard regex compilation flags."""

    ignore_case: bool = False
    multiline: bool = True
    dotall: bool = False
    verbose: bool = False

    def to_flag_string(self) -> str:
        """Return compact flag string such as 'imsx'."""
        chars: list[str] = []
        if self.ignore_case:
            chars.append("i")
        if self.multiline:
            chars.append("m")
        if self.dotall:
            chars.append("s")
        if self.verbose:
            chars.append("x")
        return "".join(chars)

    def to_int(self, module: Any) -> int:
        """Convert boolean flags into a bitwise integer mask for `re` or `regex`."""
        mask = 0
        if self.ignore_case:
            mask |= module.IGNORECASE
        if self.multiline:
            mask |= module.MULTILINE
        if self.dotall:
            mask |= module.DOTALL
        if self.verbose:
            mask |= module.VERBOSE
        return mask

    @classmethod
    def from_flag_string(cls, flag_str: str) -> "RegexFlags":
        """Construct RegexFlags from a compact flag string like 'im'."""
        lowered = (flag_str or "").lower()
        return cls(
            ignore_case="i" in lowered,
            multiline="m" in lowered,
            dotall="s" in lowered,
            verbose="x" in lowered,
        )


@dataclass
class GroupCapture:
    """Single numbered or named capture group inside a regex match."""

    group_index: int
    group_name: Optional[str]
    start: int
    end: int
    text: Optional[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "group_index": self.group_index,
            "group_name": self.group_name,
            "start": self.start,
            "end": self.end,
            "text": self.text,
        }


@dataclass
class MatchSpan:
    """Single regex match span with its extracted capture groups."""

    match_index: int
    start: int
    end: int
    text: str
    groups: list[GroupCapture] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "match_index": self.match_index,
            "start": self.start,
            "end": self.end,
            "text": self.text,
            "groups": [g.to_dict() for g in self.groups],
        }


@dataclass
class EvalResult:
    """Complete result of evaluating a regex pattern against test text."""

    pattern: str
    flavor: EngineFlavor
    flags: RegexFlags
    matches: list[MatchSpan] = field(default_factory=list)
    substituted_text: Optional[str] = None
    substitution_count: int = 0
    eval_time_ms: float = 0.0
    truncated: bool = False
    timed_out: bool = False
    error_message: Optional[str] = None

    @property
    def match_count(self) -> int:
        return len(self.matches)

    @property
    def total_groups(self) -> int:
        return sum(len(m.groups) for m in self.matches)

    @property
    def is_valid(self) -> bool:
        return self.error_message is None and not self.timed_out

    def to_dict(self) -> dict[str, Any]:
        return {
            "pattern": self.pattern,
            "flavor": self.flavor.value,
            "flags": self.flags.to_flag_string(),
            "match_count": self.match_count,
            "total_groups": self.total_groups,
            "is_valid": self.is_valid,
            "eval_time_ms": round(self.eval_time_ms, 3),
            "truncated": self.truncated,
            "timed_out": self.timed_out,
            "error_message": self.error_message,
            "substitution_count": self.substitution_count,
            "substituted_text": self.substituted_text,
            "matches": [m.to_dict() for m in self.matches],
        }


@dataclass
class RegexNode:
    """AST node representing a parsed regular expression token or group."""

    node_type: str
    token: str
    description: str
    depth: int = 0
    children: list["RegexNode"] = field(default_factory=list)


@dataclass
class ReDoSWarning:
    """Individual static ReDoS antipattern warning."""

    severity: ReDoSRiskLevel
    code: str
    snippet: str
    explanation: str
    mitigation: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity.value,
            "code": self.code,
            "snippet": self.snippet,
            "explanation": self.explanation,
            "mitigation": self.mitigation,
        }


@dataclass
class ReDoSReport:
    """Aggregated static catastrophic backtracking analysis report."""

    risk_level: ReDoSRiskLevel = ReDoSRiskLevel.LOW
    warnings: list[ReDoSWarning] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "risk_level": self.risk_level.value,
            "warnings": [w.to_dict() for w in self.warnings],
        }


@dataclass
class UnitTestCase:
    """Single user-defined regression assertion for a regex pattern."""

    test_id: str
    name: str
    input_text: str
    assertion: AssertionType
    expected_match: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "test_id": self.test_id,
            "name": self.name,
            "input_text": self.input_text,
            "assertion": self.assertion.value,
            "expected_match": self.expected_match,
        }


@dataclass
class UnitTestResult:
    """Execution outcome of a single UnitTestCase."""

    test_case: UnitTestCase
    passed: bool
    actual_summary: str
    duration_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "test_case": self.test_case.to_dict(),
            "passed": self.passed,
            "actual_summary": self.actual_summary,
            "duration_ms": round(self.duration_ms, 3),
        }


@dataclass
class BatchMatchLine:
    """Matching line entry produced by the streaming local batch file scanner."""

    line_number: int
    line_text: str
    match_count: int
    matched_snippets: list[str] = field(default_factory=list)


@dataclass
class SavedPattern:
    """Built-in cookbook preset or user-saved pattern entry."""

    pattern_id: str
    name: str
    category: str
    pattern: str
    flags: str = "m"
    description: str = ""
    sample_text: str = ""
    replacement: str = ""
    builtin: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "pattern_id": self.pattern_id,
            "name": self.name,
            "category": self.category,
            "pattern": self.pattern,
            "flags": self.flags,
            "description": self.description,
            "sample_text": self.sample_text,
            "replacement": self.replacement,
            "builtin": self.builtin,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SavedPattern":
        return cls(
            pattern_id=str(data.get("pattern_id", "")),
            name=str(data.get("name", "Untitled Pattern")),
            category=str(data.get("category", "Custom")),
            pattern=str(data.get("pattern", "")),
            flags=str(data.get("flags", "m")),
            description=str(data.get("description", "")),
            sample_text=str(data.get("sample_text", "")),
            replacement=str(data.get("replacement", "")),
            builtin=bool(data.get("builtin", False)),
        )
