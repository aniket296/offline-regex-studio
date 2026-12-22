"""Multi-language regular expression code snippet generator (Python, JS, Java, Go, C#)."""

from __future__ import annotations

from typing import Optional

from src.models.regex_models import RegexFlags


SUPPORTED_LANGUAGES: tuple[str, ...] = ("Python", "JavaScript", "Java", "Go", "C#")


def _escape_python_raw(text: str) -> str:
    """Format a Python string literal safely, preferring raw string r\"...\" when valid."""
    if '"' not in text and not text.endswith("\\") and "\n" not in text:
        return f'r"{text}"'
    if "'" not in text and not text.endswith("\\") and "\n" not in text:
        return f"r'{text}'"
    return repr(text)


def _escape_js_regex(pattern: str) -> str:
    """Escape unescaped forward slashes and newlines for JavaScript /pattern/ literals."""
    out: list[str] = []
    escaped = False
    for ch in pattern:
        if escaped:
            out.append(ch)
            escaped = False
            continue
        if ch == "\\":
            out.append(ch)
            escaped = True
            continue
        if ch == "/":
            out.append("\\/")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        else:
            out.append(ch)
    return "".join(out) if out else "(?:)"


def _escape_double_quoted(text: str) -> str:
    """Escape string for Java / JavaScript double-quoted string literals."""
    return (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )


def _escape_go_literal(text: str) -> str:
    """Use Go raw backtick string when possible; fall back to double-quoted string."""
    if "`" not in text and "\r" not in text:
        return f"`{text}`"
    return f'"{_escape_double_quoted(text)}"'


def _escape_csharp_verbatim(text: str) -> str:
    """Format C# verbatim string literal (@\"...\") doubling embedded quotes."""
    escaped = text.replace('"', '""')
    return f'@"{escaped}"'


def _gen_python(pattern: str, flags: RegexFlags, replacement: Optional[str]) -> str:
    flag_parts: list[str] = []
    if flags.ignore_case:
        flag_parts.append("re.IGNORECASE")
    if flags.multiline:
        flag_parts.append("re.MULTILINE")
    if flags.dotall:
        flag_parts.append("re.DOTALL")
    if flags.verbose:
        flag_parts.append("re.VERBOSE")
    flags_expr = " | ".join(flag_parts) if flag_parts else "0"

    pat_lit = _escape_python_raw(pattern)
    lines = [
        "import re",
        "",
        f"PATTERN = re.compile({pat_lit}, {flags_expr})",
        'sample_text = "Paste your input text here"',
        "",
        "for idx, match in enumerate(PATTERN.finditer(sample_text), start=1):",
        '    print(f"Match #{idx} [{match.start()}:{match.end()}]: {match.group(0)!r}")',
        "    if match.groupdict():",
        '        print("  Named groups:", match.groupdict())',
        "    elif match.groups():",
        '        print("  Groups:", match.groups())',
    ]

    if replacement:
        rep_lit = _escape_python_raw(replacement)
        lines.extend(
            [
                "",
                "# Substitution",
                f"replaced_text, count = PATTERN.subn({rep_lit}, sample_text)",
                'print(f"Replaced {count} occurrence(s):\\n{replaced_text}")',
            ]
        )

    return "\n".join(lines) + "\n"


def _gen_javascript(pattern: str, flags: RegexFlags, replacement: Optional[str]) -> str:
    js_flags = "g"
    if flags.ignore_case:
        js_flags += "i"
    if flags.multiline:
        js_flags += "m"
    if flags.dotall:
        js_flags += "s"

    escaped_pat = _escape_js_regex(pattern)
    lines = [
        f"const regex = /{escaped_pat}/{js_flags};",
        'const sampleText = "Paste your input text here";',
        "",
        "let idx = 0;",
        "for (const match of sampleText.matchAll(regex)) {",
        "  idx += 1;",
        "  console.log(`Match #${idx} [${match.index}:${match.index + match[0].length}]:`, match[0]);",
        "  if (match.groups) {",
        '    console.log("  Named groups:", match.groups);',
        "  }",
        "}",
    ]

    if replacement:
        rep_esc = _escape_double_quoted(replacement)
        lines.extend(
            [
                "",
                "// Substitution",
                f'const replaced = sampleText.replace(regex, "{rep_esc}");',
                "console.log(replaced);",
            ]
        )

    if flags.verbose:
        lines.insert(0, "// Note: JavaScript RegExp does not natively support the verbose (x) flag.")

    return "\n".join(lines) + "\n"


def _gen_java(pattern: str, flags: RegexFlags, replacement: Optional[str]) -> str:
    flag_parts: list[str] = []
    if flags.ignore_case:
        flag_parts.append("Pattern.CASE_INSENSITIVE")
    if flags.multiline:
        flag_parts.append("Pattern.MULTILINE")
    if flags.dotall:
        flag_parts.append("Pattern.DOTALL")
    if flags.verbose:
        flag_parts.append("Pattern.COMMENTS")
    flags_arg = f", {' | '.join(flag_parts)}" if flag_parts else ""

    pat_esc = _escape_double_quoted(pattern)
    lines = [
        "import java.util.regex.Matcher;",
        "import java.util.regex.Pattern;",
        "",
        "public class RegexDemo {",
        "    public static void main(String[] args) {",
        f'        Pattern pattern = Pattern.compile("{pat_esc}"{flags_arg});',
        '        String sampleText = "Paste your input text here";',
        "        Matcher matcher = pattern.matcher(sampleText);",
        "",
        "        int idx = 0;",
        "        while (matcher.find()) {",
        "            idx++;",
        '            System.out.printf("Match #%d [%d:%d]: %s%n", idx, matcher.start(), matcher.end(), matcher.group(0));',
        "        }",
    ]

    if replacement:
        rep_esc = _escape_double_quoted(replacement)
        lines.extend(
            [
                "",
                "        // Substitution",
                f'        String replaced = matcher.replaceAll("{rep_esc}");',
                "        System.out.println(replaced);",
            ]
        )

    lines.extend(["    }", "}"])
    return "\n".join(lines) + "\n"


def _gen_go(pattern: str, flags: RegexFlags, replacement: Optional[str]) -> str:
    inline = ""
    if flags.ignore_case:
        inline += "i"
    if flags.multiline:
        inline += "m"
    if flags.dotall:
        inline += "s"
    prefixed = f"(?{inline}){pattern}" if inline else pattern
    pat_lit = _escape_go_literal(prefixed)

    lines = [
        "package main",
        "",
        "import (",
        '    "fmt"',
        '    "regexp"',
        ")",
        "",
        "func main() {",
        f"    re := regexp.MustCompile({pat_lit})",
        '    sampleText := "Paste your input text here"',
        "",
        "    matches := re.FindAllStringSubmatchIndex(sampleText, -1)",
        "    for idx, loc := range matches {",
        '        fmt.Printf("Match #%d [%d:%d]: %q\\n", idx+1, loc[0], loc[1], sampleText[loc[0]:loc[1]])',
        "    }",
    ]

    if replacement:
        rep_lit = _escape_go_literal(replacement)
        lines.extend(
            [
                "",
                "    // Substitution",
                f"    replaced := re.ReplaceAllString(sampleText, {rep_lit})",
                "    fmt.Println(replaced)",
            ]
        )

    lines.append("}")
    if flags.verbose:
        lines.insert(0, "// Note: Go RE2 does not support the verbose (x) flag natively.")
    return "\n".join(lines) + "\n"


def _gen_csharp(pattern: str, flags: RegexFlags, replacement: Optional[str]) -> str:
    opt_parts: list[str] = []
    if flags.ignore_case:
        opt_parts.append("RegexOptions.IgnoreCase")
    if flags.multiline:
        opt_parts.append("RegexOptions.Multiline")
    if flags.dotall:
        opt_parts.append("RegexOptions.Singleline")
    if flags.verbose:
        opt_parts.append("RegexOptions.IgnorePatternWhitespace")
    options_expr = " | ".join(opt_parts) if opt_parts else "RegexOptions.None"

    pat_lit = _escape_csharp_verbatim(pattern)
    lines = [
        "using System;",
        "using System.Text.RegularExpressions;",
        "",
        "class RegexDemo",
        "{",
        "    static void Main()",
        "    {",
        f"        var pattern = {pat_lit};",
        f"        var options = {options_expr};",
        '        var sampleText = "Paste your input text here";',
        "",
        "        var regex = new Regex(pattern, options, TimeSpan.FromMilliseconds(500));",
        "        int idx = 0;",
        "        foreach (Match m in regex.Matches(sampleText))",
        "        {",
        "            idx++;",
        '            Console.WriteLine($"Match #{idx} [{m.Index}:{m.Index + m.Length}]: {m.Value}");',
        "        }",
    ]

    if replacement:
        rep_lit = _escape_csharp_verbatim(replacement)
        lines.extend(
            [
                "",
                "        // Substitution",
                f"        string replaced = regex.Replace(sampleText, {rep_lit});",
                "        Console.WriteLine(replaced);",
            ]
        )

    lines.extend(["    }", "}"])
    return "\n".join(lines) + "\n"


def generate_code(
    language: str,
    pattern: str,
    flags: RegexFlags,
    replacement: Optional[str] = None,
) -> str:
    """Generate copy-ready, properly escaped regex code for the requested language."""
    if not pattern:
        return f"// Enter a regular expression to generate {language} code.\n"

    normalized = language.strip().lower()
    if normalized == "python":
        return _gen_python(pattern, flags, replacement)
    if normalized in {"javascript", "js"}:
        return _gen_javascript(pattern, flags, replacement)
    if normalized == "java":
        return _gen_java(pattern, flags, replacement)
    if normalized in {"go", "golang"}:
        return _gen_go(pattern, flags, replacement)
    if normalized in {"c#", "csharp", "cs"}:
        return _gen_csharp(pattern, flags, replacement)
    raise ValueError(f"Unsupported code generation language: {language!r}")
