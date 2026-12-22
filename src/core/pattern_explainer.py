"""Pure-Python Regex AST Explainer and Static ReDoS Risk Analyzer."""

from __future__ import annotations

import re
from typing import Optional

from src.models.regex_models import (
    ReDoSReport,
    ReDoSRiskLevel,
    ReDoSWarning,
    RegexNode,
)


_ESCAPE_DESCRIPTIONS: dict[str, tuple[str, str]] = {
    "d": ("CHAR_CLASS", "Any digit character (0-9)"),
    "D": ("CHAR_CLASS", "Any non-digit character"),
    "w": ("CHAR_CLASS", "Any word character (letters, digits, underscore)"),
    "W": ("CHAR_CLASS", "Any non-word character"),
    "s": ("CHAR_CLASS", "Any whitespace character (space, tab, newline)"),
    "S": ("CHAR_CLASS", "Any non-whitespace character"),
    "b": ("ANCHOR", "Word boundary"),
    "B": ("ANCHOR", "Non-word boundary"),
    "A": ("ANCHOR", "Start of entire string"),
    "Z": ("ANCHOR", "End of entire string"),
    "z": ("ANCHOR", "Absolute end of string"),
    "n": ("ESCAPE", "Newline character (LF)"),
    "r": ("ESCAPE", "Carriage return character (CR)"),
    "t": ("ESCAPE", "Horizontal tab character"),
    "f": ("ESCAPE", "Form feed character"),
    "v": ("ESCAPE", "Vertical tab character"),
}


def _describe_quantifier(token: str) -> str:
    """Return a plain-English description of a quantifier token."""
    modifier = ""
    base = token
    if len(token) > 1 and token.endswith("?") and token not in {"?", "??"}:
        modifier = " (lazy / non-greedy)"
        base = token[:-1]
    elif token == "??":
        modifier = " (lazy / non-greedy)"
        base = "?"
    elif len(token) > 1 and token.endswith("+") and token not in {"+", "++"}:
        modifier = " (possessive / no backtracking)"
        base = token[:-1]
    elif token == "++":
        modifier = " (possessive / no backtracking)"
        base = "+"

    if base == "*":
        return f"Zero or more times{modifier}"
    if base == "+":
        return f"One or more times{modifier}"
    if base == "?":
        return f"Optional (zero or one time){modifier}"

    m = re.fullmatch(r"\{(\d+)(,(\d*))?\}", base)
    if m:
        low = m.group(1)
        has_comma = m.group(2) is not None
        high = m.group(3)
        if not has_comma:
            return f"Exactly {low} time(s){modifier}"
        if high == "":
            return f"At least {low} time(s){modifier}"
        return f"Between {low} and {high} times{modifier}"

    return f"Quantifier '{token}'"


def _match_brace_quantifier(pattern: str, pos: int) -> Optional[str]:
    """Match `{m}`, `{m,}`, or `{m,n}` (with optional `?` or `+`) starting at `pos`."""
    m = re.match(r"\{\d+(?:,\d*)?\}[?+]?", pattern[pos:])
    return m.group(0) if m else None


def _is_quantifier_start(pattern: str, pos: int) -> bool:
    if pos >= len(pattern):
        return False
    ch = pattern[pos]
    if ch in {"*", "+", "?"}:
        return True
    if ch == "{":
        return _match_brace_quantifier(pattern, pos) is not None
    return False


def _parse_char_class(pattern: str, start: int, depth: int) -> tuple[RegexNode, int]:
    """Parse `[...]` or `[^...]` safely even if unclosed."""
    n = len(pattern)
    i = start + 1
    negated = False
    if i < n and pattern[i] == "^":
        negated = True
        i += 1
    # Leading ']' inside a char class is treated as literal
    if i < n and pattern[i] == "]":
        i += 1

    closed = False
    while i < n:
        ch = pattern[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "]":
            i += 1
            closed = True
            break
        i += 1

    token = pattern[start:i]
    inner = token[2:-1] if (negated and closed) else (token[1:-1] if closed else token[1:])
    if not closed:
        desc = f"Unclosed character class starting with {token}"
    elif negated:
        desc = f"Any character NOT in set: {inner}"
    else:
        desc = f"Any character in set: {inner}"
    return RegexNode("CHAR_CLASS", token, desc, depth=depth), i


def _parse_escape(pattern: str, start: int, depth: int) -> tuple[RegexNode, int]:
    """Parse an escape sequence starting with `\\`."""
    n = len(pattern)
    if start + 1 >= n:
        return RegexNode("ESCAPE", "\\", "Trailing backslash (incomplete escape)", depth=depth), n

    nxt = pattern[start + 1]

    # Unicode property \p{...} or \P{...}
    if nxt in {"p", "P"} and start + 2 < n and pattern[start + 2] == "{":
        end_brace = pattern.find("}", start + 3)
        if end_brace != -1:
            tok = pattern[start : end_brace + 1]
            prop = pattern[start + 3 : end_brace]
            neg = "NOT matching " if nxt == "P" else ""
            return RegexNode("CHAR_CLASS", tok, f"Unicode property {neg}'{prop}'", depth=depth), end_brace + 1

    # Hex \xNN or Unicode \uNNNN
    if nxt == "x" and start + 3 < n:
        tok = pattern[start : start + 4]
        return RegexNode("ESCAPE", tok, f"Hex character code {tok}", depth=depth), start + 4
    if nxt == "u" and start + 5 < n:
        tok = pattern[start : start + 6]
        return RegexNode("ESCAPE", tok, f"Unicode character {tok}", depth=depth), start + 6

    # Named backreference \k<name> or \g<name>
    if nxt in {"k", "g"} and start + 2 < n and pattern[start + 2] == "<":
        end_ang = pattern.find(">", start + 3)
        if end_ang != -1:
            tok = pattern[start : end_ang + 1]
            ref = pattern[start + 3 : end_ang]
            return RegexNode("BACKREF", tok, f"Backreference to group '{ref}'", depth=depth), end_ang + 1

    # Numbered backreference \1 .. \99
    if nxt.isdigit() and nxt != "0":
        j = start + 2
        if j < n and pattern[j].isdigit():
            j += 1
        tok = pattern[start:j]
        return RegexNode("BACKREF", tok, f"Backreference to capture group #{tok[1:]}", depth=depth), j

    if nxt in _ESCAPE_DESCRIPTIONS:
        ntype, desc = _ESCAPE_DESCRIPTIONS[nxt]
        return RegexNode(ntype, f"\\{nxt}", desc, depth=depth), start + 2

    return RegexNode("ESCAPE", f"\\{nxt}", f"Escaped literal character '{nxt}'", depth=depth), start + 2


def _parse_sequence(
    pattern: str,
    start: int,
    depth: int,
    stop_at_paren: bool,
    group_counter: list[int],
) -> tuple[list[RegexNode], int]:
    """Recursively parse a regex sequence into RegexNode items."""
    nodes: list[RegexNode] = []
    n = len(pattern)
    i = start
    literal_buf: list[str] = []

    def flush_literals() -> None:
        if literal_buf:
            text = "".join(literal_buf)
            nodes.append(RegexNode("LITERAL", text, f"Literal text '{text}'", depth=depth))
            literal_buf.clear()

    while i < n:
        ch = pattern[i]

        if stop_at_paren and ch == ")":
            flush_literals()
            return nodes, i + 1

        if ch == "\\":
            flush_literals()
            node, i = _parse_escape(pattern, i, depth)
            nodes.append(node)
            continue

        if ch == "[":
            flush_literals()
            node, i = _parse_char_class(pattern, i, depth)
            nodes.append(node)
            continue

        if ch == "(":
            flush_literals()
            group_start = i
            node_type = "GROUP"
            desc = ""
            header_end = i + 1

            if i + 1 < n and pattern[i + 1] == "?":
                rest = pattern[i:]
                named_m = re.match(r"\(\?P<([^>]+)>", rest)
                backref_m = re.match(r"\(\?P=([^)]+)\)", rest)
                comment_m = re.match(r"\(\?#[^)]*\)", rest)
                flags_m = re.match(r"\(\?([aiLmsux-]+)\)", rest)

                if backref_m:
                    tok = backref_m.group(0)
                    nodes.append(
                        RegexNode(
                            "BACKREF",
                            tok,
                            f"Backreference to named group '{backref_m.group(1)}'",
                            depth=depth,
                        )
                    )
                    i += len(tok)
                    continue
                if comment_m:
                    tok = comment_m.group(0)
                    nodes.append(RegexNode("GROUP", tok, "Inline regex comment", depth=depth))
                    i += len(tok)
                    continue
                if flags_m:
                    tok = flags_m.group(0)
                    nodes.append(
                        RegexNode("GROUP", tok, f"Inline flag modifier ({flags_m.group(1)})", depth=depth)
                    )
                    i += len(tok)
                    continue
                if named_m:
                    group_counter[0] += 1
                    g_name = named_m.group(1)
                    desc = f"Named capture group #{group_counter[0]} '{g_name}'"
                    header_end = i + len(named_m.group(0))
                elif rest.startswith("(?:"):
                    desc = "Non-capturing group"
                    header_end = i + 3
                elif rest.startswith("(?>"):
                    desc = "Atomic group (prevents backtracking inside)"
                    header_end = i + 3
                elif rest.startswith("(?="):
                    node_type = "LOOKAROUND"
                    desc = "Positive lookahead (must be followed by)"
                    header_end = i + 3
                elif rest.startswith("(?!"):
                    node_type = "LOOKAROUND"
                    desc = "Negative lookahead (must NOT be followed by)"
                    header_end = i + 3
                elif rest.startswith("(?<="):
                    node_type = "LOOKAROUND"
                    desc = "Positive lookbehind (must be preceded by)"
                    header_end = i + 4
                elif rest.startswith("(?<!"):
                    node_type = "LOOKAROUND"
                    desc = "Negative lookbehind (must NOT be preceded by)"
                    header_end = i + 4
                else:
                    desc = "Special group"
                    header_end = i + 2
            else:
                group_counter[0] += 1
                desc = f"Capture group #{group_counter[0]}"
                header_end = i + 1

            children, next_i = _parse_sequence(
                pattern, header_end, depth + 1, stop_at_paren=True, group_counter=group_counter
            )
            group_token = pattern[group_start:next_i]
            if not group_token.endswith(")"):
                desc = f"Unclosed {desc.lower()}"
            nodes.append(
                RegexNode(
                    node_type=node_type,
                    token=group_token,
                    description=desc,
                    depth=depth,
                    children=children,
                )
            )
            i = next_i
            continue

        if ch == "|":
            flush_literals()
            nodes.append(RegexNode("ALTERNATION", "|", "OR (alternation branch separator)", depth=depth))
            i += 1
            continue

        if ch == "^":
            flush_literals()
            nodes.append(RegexNode("ANCHOR", "^", "Start of line / string", depth=depth))
            i += 1
            continue

        if ch == "$":
            flush_literals()
            nodes.append(RegexNode("ANCHOR", "$", "End of line / string", depth=depth))
            i += 1
            continue

        if ch == ".":
            flush_literals()
            nodes.append(RegexNode("WILDCARD", ".", "Any single character (except newline unless DotAll)", depth=depth))
            i += 1
            continue

        if ch in {"*", "+", "?"}:
            flush_literals()
            tok = ch
            if i + 1 < n and pattern[i + 1] in {"?", "+"}:
                tok += pattern[i + 1]
                i += 2
            else:
                i += 1
            nodes.append(RegexNode("QUANTIFIER", tok, _describe_quantifier(tok), depth=depth))
            continue

        if ch == "{":
            brace_tok = _match_brace_quantifier(pattern, i)
            if brace_tok is not None:
                flush_literals()
                nodes.append(
                    RegexNode("QUANTIFIER", brace_tok, _describe_quantifier(brace_tok), depth=depth)
                )
                i += len(brace_tok)
                continue

        # Plain literal character: if immediately followed by a quantifier, split it out
        if _is_quantifier_start(pattern, i + 1):
            flush_literals()
            nodes.append(RegexNode("LITERAL", ch, f"Literal character '{ch}'", depth=depth))
            i += 1
            continue

        literal_buf.append(ch)
        i += 1

    flush_literals()
    return nodes, i


def parse_regex_ast(pattern: str) -> list[RegexNode]:
    """Parse a regular expression string into a hierarchical list of RegexNode objects."""
    if not pattern:
        return []
    nodes, _ = _parse_sequence(pattern, 0, depth=0, stop_at_paren=False, group_counter=[0])
    return nodes


def flatten_explanation(nodes: list[RegexNode]) -> list[tuple[int, str, str, str]]:
    """Flatten RegexNode tree into `(depth, node_type, token, description)` rows."""
    rows: list[tuple[int, str, str, str]] = []
    for node in nodes:
        rows.append((node.depth, node.node_type, node.token, node.description))
        if node.children:
            rows.extend(flatten_explanation(node.children))
    return rows


# ---------------------------------------------------------------------------
# Static Catastrophic Backtracking (ReDoS) Analyzer
# ---------------------------------------------------------------------------

def _is_unbounded_quantifier(tok: str) -> bool:
    """Return True if quantifier can repeat arbitrarily many times (non-possessive)."""
    if tok.endswith("+") and len(tok) > 1 and not tok.startswith("{"):
        return False  # Possessive ++ or *+
    if tok.startswith("{") and tok.endswith("+"):
        return False  # Possessive {m,}+
    if tok.startswith("*") or tok.startswith("+"):
        return True
    m = re.match(r"\{(\d+),(\d*)\}", tok)
    if m:
        high = m.group(2)
        if high == "":
            return True
        try:
            return int(high) >= 5
        except ValueError:
            return False
    return False


def _is_repeating_quantifier(tok: str) -> bool:
    """Return True if quantifier allows >= 2 repetitions."""
    if _is_unbounded_quantifier(tok):
        return True
    m = re.match(r"\{(\d+)(?:,(\d*))?\}", tok)
    if m:
        low = int(m.group(1))
        high_str = m.group(2)
        if high_str is None:
            return low >= 2
        if high_str == "":
            return True
        return int(high_str) >= 2
    return False


def _subtree_has_unbounded_quantifier(nodes: list[RegexNode]) -> bool:
    """Check if any node in a group's subtree contains an unbounded non-possessive quantifier."""
    for node in nodes:
        if node.node_type == "QUANTIFIER" and _is_unbounded_quantifier(node.token):
            return True
        if node.node_type == "GROUP" and node.token.startswith("(?>"):
            # Atomic group prevents backtracking across its interior
            continue
        if node.children and _subtree_has_unbounded_quantifier(node.children):
            return True
    return False


def _split_alternation_branches(children: list[RegexNode]) -> list[list[RegexNode]]:
    """Split a group's immediate children by top-level ALTERNATION (`|`) nodes."""
    branches: list[list[RegexNode]] = []
    current: list[RegexNode] = []
    for child in children:
        if child.node_type == "ALTERNATION":
            branches.append(current)
            current = []
        else:
            current.append(child)
    branches.append(current)
    return branches


def _branch_signature(branch: list[RegexNode]) -> str:
    return "".join(n.token for n in branch)


def _branches_overlap(branches: list[list[RegexNode]]) -> bool:
    """Heuristically detect overlapping alternation branches inside a repeated group."""
    if len(branches) < 2:
        return False

    sigs = [_branch_signature(b) for b in branches if b]
    if len(sigs) < 2:
        return False

    # Check identical branches or prefix overlap (e.g., foo|foobar, a|a)
    for idx in range(len(sigs)):
        for jdx in range(idx + 1, len(sigs)):
            a, b = sigs[idx], sigs[jdx]
            if a == b or a.startswith(b) or b.startswith(a):
                return True

    # Check overlapping shorthand character classes (e.g. \w|\d, .|\w, \S|\w)
    first_tokens = [b[0].token for b in branches if b]
    overlapping_pairs = [
        {"\\w", "\\d"},
        {"\\S", "\\w"},
        {"\\S", "\\d"},
        {".", "\\w"},
        {".", "\\d"},
        {".", "\\s"},
        {".", "\\S"},
    ]
    token_set = set(first_tokens)
    for pair in overlapping_pairs:
        if pair.issubset(token_set):
            return True

    # Check two literal/char-class branches starting with the exact same character
    leading_chars: set[str] = set()
    for b in branches:
        if not b:
            continue
        first = b[0]
        if first.node_type == "LITERAL" and first.token:
            c = first.token[0]
            if c in leading_chars:
                return True
            leading_chars.add(c)
    return False


def _walk_redos_nodes(nodes: list[RegexNode], warnings: list[ReDoSWarning]) -> None:
    """Recursively inspect AST nodes for nested quantifiers and overlapping alternations."""
    for idx, node in enumerate(nodes):
        next_node = nodes[idx + 1] if idx + 1 < len(nodes) else None

        if node.node_type == "GROUP" and not node.token.startswith("(?>"):
            if next_node is not None and next_node.node_type == "QUANTIFIER":
                if _is_repeating_quantifier(next_node.token):
                    snippet = f"{node.token}{next_node.token}"
                    if _subtree_has_unbounded_quantifier(node.children):
                        warnings.append(
                            ReDoSWarning(
                                severity=ReDoSRiskLevel.HIGH,
                                code="REDOS_NESTED_QUANTIFIER",
                                snippet=snippet,
                                explanation=(
                                    "Nested quantifier detected: a repeating group contains an "
                                    "unbounded quantifier, which can trigger exponential backtracking "
                                    "on non-matching input."
                                ),
                                mitigation=(
                                    "Flatten nested repetitions, use an atomic group `(?>...)`, "
                                    "or switch to possessive quantifiers (`++`, `*+`) with the `regex` engine."
                                ),
                            )
                        )

                    branches = _split_alternation_branches(node.children)
                    if len(branches) >= 2 and _branches_overlap(branches):
                        warnings.append(
                            ReDoSWarning(
                                severity=ReDoSRiskLevel.HIGH,
                                code="REDOS_OVERLAPPING_ALT",
                                snippet=snippet,
                                explanation=(
                                    "Overlapping alternation inside a repeated group: multiple branches "
                                    "can match the same characters, causing exponential path exploration."
                                ),
                                mitigation=(
                                    "Make alternation branches mutually exclusive or factor out "
                                    "shared prefixes (e.g., `foo(?:bar)?` instead of `(foo|foobar)`)."
                                ),
                            )
                        )

        if node.children:
            _walk_redos_nodes(node.children, warnings)


def analyze_redos_risk(pattern: str) -> ReDoSReport:
    """Statically analyze a regex pattern for catastrophic backtracking (ReDoS) antipatterns."""
    if not pattern:
        return ReDoSReport(risk_level=ReDoSRiskLevel.LOW, warnings=[])

    warnings: list[ReDoSWarning] = []
    ast_nodes = parse_regex_ast(pattern)
    _walk_redos_nodes(ast_nodes, warnings)

    # Check adjacent unbounded wildcards: .*.* or .+.+ or \s*\s*
    adj_match = re.search(r"(\.[*+]\??|\\[sSwWdD][*+]\??)\s*\1|(\.\*\??\.\+\??|\.\+\??\.\*\??)", pattern)
    if adj_match:
        warnings.append(
            ReDoSWarning(
                severity=ReDoSRiskLevel.MEDIUM,
                code="REDOS_ADJACENT_WILDCARDS",
                snippet=adj_match.group(0),
                explanation=(
                    "Adjacent unbounded wildcards or identical character-class repetitions "
                    "can cause quadratic O(n^2) backtracking on long non-matching lines."
                ),
                mitigation=(
                    "Merge adjacent wildcards or replace `.*` with a negated character class "
                    "such as `[^,\\n]*`."
                ),
            )
        )

    # Check unanchored greedy wildcard prefix with trailing literal/anchor: e.g. .*needle$
    if (
        not pattern.startswith("^")
        and not pattern.startswith("\\A")
        and re.match(r"^\.[*+](?!\?)(?!\+).+\$?$", pattern)
        and len(pattern) > 3
    ):
        warnings.append(
            ReDoSWarning(
                severity=ReDoSRiskLevel.MEDIUM,
                code="REDOS_LEADING_WILDCARD",
                snippet=pattern[:32] + ("..." if len(pattern) > 32 else ""),
                explanation=(
                    "Unanchored leading greedy wildcard (`.*` / `.+`) scans to the end of each line "
                    "and backtracks on every position across large multiline inputs."
                ),
                mitigation=(
                    "Anchor the pattern with `^` if matching from line start, or narrow the prefix "
                    "with a specific character class."
                ),
            )
        )

    # Deduplicate by (code, snippet)
    seen: set[tuple[str, str]] = set()
    unique_warnings: list[ReDoSWarning] = []
    for w in warnings:
        key = (w.code, w.snippet)
        if key not in seen:
            seen.add(key)
            unique_warnings.append(w)

    risk = ReDoSRiskLevel.LOW
    for w in unique_warnings:
        if w.severity == ReDoSRiskLevel.HIGH:
            risk = ReDoSRiskLevel.HIGH
            break
        if w.severity == ReDoSRiskLevel.MEDIUM:
            risk = ReDoSRiskLevel.MEDIUM

    return ReDoSReport(risk_level=risk, warnings=unique_warnings)
