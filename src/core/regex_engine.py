"""Dual-flavor regular expression evaluation engine with hard timeout protection."""

from __future__ import annotations

import re
import time
from typing import Any, Optional

import regex

from src.models.regex_models import (
    EngineFlavor,
    EvalResult,
    GroupCapture,
    MatchSpan,
    RegexFlags,
)


TIMEOUT_ERROR_MSG = "Evaluation timed out (possible catastrophic backtracking)"


class RegexEvaluationEngine:
    """Evaluates regex patterns using either third-party `regex` or stdlib `re`."""

    @staticmethod
    def _get_module(flavor: EngineFlavor) -> Any:
        return regex if flavor == EngineFlavor.REGEX else re

    @staticmethod
    def compile_pattern(
        pattern: str,
        flags: RegexFlags,
        flavor: EngineFlavor = EngineFlavor.REGEX,
    ) -> Any:
        """Compile a regex pattern with the requested engine flavor and flags."""
        mod = RegexEvaluationEngine._get_module(flavor)
        flag_mask = flags.to_int(mod)
        return mod.compile(pattern, flag_mask)

    def evaluate(
        self,
        pattern: str,
        text: str,
        flags: RegexFlags,
        flavor: EngineFlavor = EngineFlavor.REGEX,
        replacement: Optional[str] = None,
        timeout_ms: int = 500,
        max_matches: int = 5000,
    ) -> EvalResult:
        """Evaluate `pattern` against `text` with timeout, match cap, and optional substitution."""
        start_ts = time.perf_counter()

        if not pattern:
            return EvalResult(
                pattern="",
                flavor=flavor,
                flags=flags,
                matches=[],
                substituted_text=text if replacement is not None else None,
                substitution_count=0,
                eval_time_ms=0.0,
                truncated=False,
                timed_out=False,
                error_message=None,
            )

        mod = self._get_module(flavor)
        try:
            compiled = self.compile_pattern(pattern, flags, flavor)
        except (re.error, regex.error) as exc:
            elapsed_ms = (time.perf_counter() - start_ts) * 1000.0
            return EvalResult(
                pattern=pattern,
                flavor=flavor,
                flags=flags,
                eval_time_ms=elapsed_ms,
                error_message=f"Regex syntax error: {exc}",
            )

        index_to_name: dict[int, str] = {
            idx: name for name, idx in compiled.groupindex.items()
        }
        num_groups: int = compiled.groups
        timeout_sec = max(0.01, timeout_ms / 1000.0)
        deadline = start_ts + timeout_sec

        matches: list[MatchSpan] = []
        truncated = False
        timed_out = False
        error_message: Optional[str] = None
        last_zero_pos: Optional[int] = None

        try:
            if flavor == EngineFlavor.REGEX:
                iterator = compiled.finditer(text, timeout=timeout_sec)
            else:
                iterator = compiled.finditer(text)

            for match in iterator:
                if flavor == EngineFlavor.STDLIB_RE and time.perf_counter() > deadline:
                    timed_out = True
                    error_message = TIMEOUT_ERROR_MSG
                    break

                span_start, span_end = match.span()
                # Guard against zero-length infinite loop stalls
                if span_start == span_end:
                    if last_zero_pos == span_start:
                        break
                    last_zero_pos = span_start
                else:
                    last_zero_pos = None

                if len(matches) >= max_matches:
                    truncated = True
                    break

                captures: list[GroupCapture] = []
                for g_idx in range(1, num_groups + 1):
                    g_start, g_end = match.span(g_idx)
                    g_text = match.group(g_idx)
                    captures.append(
                        GroupCapture(
                            group_index=g_idx,
                            group_name=index_to_name.get(g_idx),
                            start=g_start,
                            end=g_end,
                            text=g_text,
                        )
                    )

                matches.append(
                    MatchSpan(
                        match_index=len(matches) + 1,
                        start=span_start,
                        end=span_end,
                        text=match.group(0),
                        groups=captures,
                    )
                )
        except TimeoutError:
            timed_out = True
            error_message = TIMEOUT_ERROR_MSG
        except (re.error, regex.error) as exc:
            error_message = f"Evaluation error: {exc}"

        substituted_text: Optional[str] = None
        substitution_count = 0

        if replacement is not None and not timed_out and error_message is None:
            remaining_sec = max(0.01, deadline - time.perf_counter())
            try:
                if flavor == EngineFlavor.REGEX:
                    substituted_text, substitution_count = compiled.subn(
                        replacement, text, timeout=remaining_sec
                    )
                else:
                    substituted_text, substitution_count = compiled.subn(
                        replacement, text
                    )
            except TimeoutError:
                timed_out = True
                error_message = TIMEOUT_ERROR_MSG
            except (re.error, regex.error, IndexError, KeyError, ValueError) as exc:
                error_message = f"Substitution error: {exc}"

        elapsed_ms = (time.perf_counter() - start_ts) * 1000.0
        return EvalResult(
            pattern=pattern,
            flavor=flavor,
            flags=flags,
            matches=matches,
            substituted_text=substituted_text,
            substitution_count=substitution_count,
            eval_time_ms=elapsed_ms,
            truncated=truncated,
            timed_out=timed_out,
            error_message=error_message,
        )
