"""5-card elevated KPI strip displaying live regex telemetry."""

from __future__ import annotations

import tkinter as tk
from typing import Optional

from src.gui.styles import FONTS, PALETTE
from src.models.regex_models import (
    EvalResult,
    ReDoSReport,
    ReDoSRiskLevel,
    UnitTestResult,
)


class _KpiCard(tk.Frame):
    """Single elevated metric card with uppercase label, bold value, and subtitle."""

    def __init__(self, parent: tk.Widget, title: str, accent: str) -> None:
        super().__init__(
            parent,
            bg=PALETTE["bg_surface"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=12,
            pady=8,
        )
        self._accent_bar = tk.Frame(self, bg=accent, height=3)
        self._accent_bar.pack(fill=tk.X, side=tk.TOP, pady=(0, 6))

        self._title_lbl = tk.Label(
            self,
            text=title.upper(),
            bg=PALETTE["bg_surface"],
            fg=PALETTE["text_muted"],
            font=FONTS["kpi_label"],
            anchor="w",
        )
        self._title_lbl.pack(fill=tk.X)

        self._value_lbl = tk.Label(
            self,
            text="--",
            bg=PALETTE["bg_surface"],
            fg=accent,
            font=FONTS["kpi_value"],
            anchor="w",
        )
        self._value_lbl.pack(fill=tk.X, pady=(2, 0))

        self._sub_lbl = tk.Label(
            self,
            text="Ready",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["text_muted"],
            font=FONTS["ui_small"],
            anchor="w",
        )
        self._sub_lbl.pack(fill=tk.X)

    def set_metric(self, value: str, subtitle: str, color: Optional[str] = None) -> None:
        self._value_lbl.configure(text=value)
        self._sub_lbl.configure(text=subtitle)
        if color:
            self._value_lbl.configure(fg=color)
            self._accent_bar.configure(bg=color)


class KpiStrip(tk.Frame):
    """Horizontal strip of 5 regex diagnostic KPI cards."""

    def __init__(self, parent: tk.Widget) -> None:
        super().__init__(parent, bg=PALETTE["bg_canvas"])
        for col in range(5):
            self.grid_columnconfigure(col, weight=1, uniform="kpi")

        self._card_matches = _KpiCard(self, "Total Matches", PALETTE["gold"])
        self._card_groups = _KpiCard(self, "Capture Groups", PALETTE["aqua"])
        self._card_time = _KpiCard(self, "Eval Time", PALETTE["text_primary"])
        self._card_redos = _KpiCard(self, "ReDoS Risk", PALETTE["emerald"])
        self._card_tests = _KpiCard(self, "Unit Tests", PALETTE["emerald"])

        cards = [
            self._card_matches,
            self._card_groups,
            self._card_time,
            self._card_redos,
            self._card_tests,
        ]
        for idx, card in enumerate(cards):
            pad_l = 0 if idx == 0 else 6
            pad_r = 0 if idx == 4 else 6
            card.grid(row=0, column=idx, sticky="nsew", padx=(pad_l, pad_r))

    def update_eval(self, result: EvalResult) -> None:
        """Update Matches, Capture Groups, and Eval Time KPI cards."""
        if result.timed_out:
            self._card_matches.set_metric("0", "Aborted on timeout", PALETTE["rose"])
            self._card_groups.set_metric("0", "No groups captured", PALETTE["text_muted"])
            self._card_time.set_metric("TIMEOUT", f">{result.eval_time_ms:.0f} ms limit", PALETTE["rose"])
            return

        if not result.is_valid:
            self._card_matches.set_metric("ERR", "Syntax / eval error", PALETTE["rose"])
            self._card_groups.set_metric("--", "Fix pattern syntax", PALETTE["text_muted"])
            self._card_time.set_metric(f"{result.eval_time_ms:.2f} ms", result.flavor.value, PALETTE["rose"])
            return

        match_str = f"{result.match_count:,}"
        match_sub = "Capped (truncated)" if result.truncated else f"Engine: {result.flavor.value}"
        self._card_matches.set_metric(
            match_str,
            match_sub,
            PALETTE["amber"] if result.truncated else PALETTE["gold"],
        )

        self._card_groups.set_metric(
            f"{result.total_groups:,}",
            f"Across {result.match_count:,} match(es)",
            PALETTE["aqua"],
        )

        time_color = PALETTE["emerald"] if result.eval_time_ms < 50 else PALETTE["amber"]
        self._card_time.set_metric(
            f"{result.eval_time_ms:.2f} ms",
            f"Flags: /{result.flags.to_flag_string() or '-'}/",
            time_color,
        )

    def update_redos(self, report: ReDoSReport) -> None:
        """Update the static ReDoS Risk KPI card."""
        count = len(report.warnings)
        if report.risk_level == ReDoSRiskLevel.HIGH:
            self._card_redos.set_metric("HIGH", f"{count} backtracking alert(s)", PALETTE["rose"])
        elif report.risk_level == ReDoSRiskLevel.MEDIUM:
            self._card_redos.set_metric("MEDIUM", f"{count} caution(s) found", PALETTE["amber"])
        else:
            self._card_redos.set_metric("LOW", "No ReDoS antipatterns", PALETTE["emerald"])

    def update_unit_tests(self, results: list[UnitTestResult]) -> None:
        """Update the Unit Tests KPI card."""
        total = len(results)
        if total == 0:
            self._card_tests.set_metric("No Tests", "Add assertions in Tab 4", PALETTE["text_muted"])
            return

        passed = sum(1 for r in results if r.passed)
        if passed == total:
            self._card_tests.set_metric(f"{passed} / {total}", "All assertions passing", PALETTE["emerald"])
        else:
            failed = total - passed
            self._card_tests.set_metric(f"{passed} / {total}", f"{failed} assertion(s) failed", PALETTE["rose"])
