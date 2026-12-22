"""Right-hand 5-tab regex inspector: Matches, AST/ReDoS, Railroad Canvas, Tests/Batch, CodeGen/Cookbook."""

from __future__ import annotations

import tkinter as tk
import uuid
from tkinter import ttk
from typing import Any, Callable, Optional

from src.core.code_generator import SUPPORTED_LANGUAGES, generate_code
from src.core.pattern_explainer import flatten_explanation
from src.gui.styles import FONTS, PALETTE
from src.models.regex_models import (
    AssertionType,
    BatchMatchLine,
    EvalResult,
    ReDoSReport,
    ReDoSRiskLevel,
    RegexFlags,
    RegexNode,
    SavedPattern,
    UnitTestCase,
    UnitTestResult,
)


NODE_COLORS: dict[str, tuple[str, str]] = {
    "LITERAL": ("#272235", PALETTE["text_primary"]),
    "CHAR_CLASS": ("#134E4A", PALETTE["aqua"]),
    "ANCHOR": ("#423310", PALETTE["gold"]),
    "GROUP": ("#2E1E4A", "#E9D5FF"),
    "LOOKAROUND": ("#3E2242", "#F5D0FE"),
    "QUANTIFIER": ("#432818", PALETTE["amber"]),
    "ALTERNATION": ("#3B1826", PALETTE["rose"]),
    "BACKREF": ("#163B32", PALETTE["emerald"]),
    "ESCAPE": ("#1E293B", "#93C5FD"),
    "WILDCARD": ("#423310", PALETTE["gold"]),
}


class InspectorTabs(tk.Frame):
    """5-tab ttk.Notebook providing deep regex inspection, visualization, testing, and codegen."""

    def __init__(
        self,
        parent: tk.Widget,
        on_span_selected: Optional[Callable[[int, int], None]] = None,
        on_run_unit_tests: Optional[Callable[[list[UnitTestCase]], None]] = None,
        on_scan_batch_file: Optional[Callable[[], None]] = None,
        on_cancel_batch_scan: Optional[Callable[[], None]] = None,
        on_load_cookbook_pattern: Optional[Callable[[str], None]] = None,
        on_delete_user_pattern: Optional[Callable[[str], None]] = None,
        on_cookbook_search: Optional[Callable[[str], list[SavedPattern]]] = None,
        on_status_feedback: Optional[Callable[[str], None]] = None,
    ) -> None:
        super().__init__(parent, bg=PALETTE["bg_canvas"])
        self._on_span_selected = on_span_selected
        self._on_run_unit_tests = on_run_unit_tests
        self._on_scan_batch_file = on_scan_batch_file
        self._on_cancel_batch_scan = on_cancel_batch_scan
        self._on_load_cookbook_pattern = on_load_cookbook_pattern
        self._on_delete_user_pattern = on_delete_user_pattern
        self._on_cookbook_search = on_cookbook_search
        self._on_status_feedback = on_status_feedback

        self._span_map: dict[str, tuple[int, int]] = {}
        self._unit_tests: list[UnitTestCase] = []
        self._current_ast: list[RegexNode] = []
        self._current_pattern: str = ""
        self._current_flags: RegexFlags = RegexFlags()
        self._current_replacement: str = ""
        self._cookbook_items: dict[str, SavedPattern] = {}

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self._build_matches_tab()
        self._build_explainer_redos_tab()
        self._build_railroad_tab()
        self._build_tests_and_batch_tab()
        self._build_codegen_and_cookbook_tab()

    # ------------------------------------------------------------------
    # Tab 1: Matches & Capture Groups
    # ------------------------------------------------------------------
    def _build_matches_tab(self) -> None:
        tab = tk.Frame(self.notebook, bg=PALETTE["bg_surface"], padx=8, pady=8)
        self.notebook.add(tab, text="🎯 Matches & Groups")

        hdr = tk.Frame(tab, bg=PALETTE["bg_surface"])
        hdr.pack(fill=tk.X, pady=(0, 6))
        self._matches_summary_var = tk.StringVar(value="Click any match or group row to jump to its span.")
        tk.Label(
            hdr,
            textvariable=self._matches_summary_var,
            bg=PALETTE["bg_surface"],
            fg=PALETTE["text_muted"],
            font=FONTS["ui_small"],
            anchor="w",
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        tree_frame = tk.Frame(tab, bg=PALETTE["bg_surface"])
        tree_frame.pack(fill=tk.BOTH, expand=True)

        self._matches_tree = ttk.Treeview(
            tree_frame,
            columns=("span", "value"),
            show="tree headings",
            selectmode="browse",
        )
        self._matches_tree.heading("#0", text="Match / Group", anchor="w")
        self._matches_tree.heading("span", text="Span [start:end]", anchor="w")
        self._matches_tree.heading("value", text="Captured Text", anchor="w")
        self._matches_tree.column("#0", width=180, minwidth=120)
        self._matches_tree.column("span", width=110, minwidth=85)
        self._matches_tree.column("value", width=290, minwidth=150)

        y_scroll = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self._matches_tree.yview)
        self._matches_tree.configure(yscrollcommand=y_scroll.set)
        y_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._matches_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._matches_tree.bind("<<TreeviewSelect>>", self._handle_match_row_click)

    def _handle_match_row_click(self, _event: tk.Event) -> None:
        sel = self._matches_tree.selection()
        if not sel:
            return
        span = self._span_map.get(sel[0])
        if span and self._on_span_selected:
            self._on_span_selected(span[0], span[1])

    def update_matches(self, result: EvalResult) -> None:
        self._matches_tree.delete(*self._matches_tree.get_children())
        self._span_map.clear()

        if result.error_message:
            self._matches_summary_var.set(f"Evaluation error: {result.error_message}")
            return

        if not result.matches:
            self._matches_summary_var.set("No matches found for the current pattern and test string.")
            return

        shown = result.matches[:500]
        extra = f" (showing first {len(shown)} of {result.match_count:,})" if result.match_count > len(shown) else ""
        self._matches_summary_var.set(
            f"{result.match_count:,} match(es), {result.total_groups:,} capture group(s){extra}."
        )

        for m in shown:
            preview = m.text.replace("\n", "\\n").replace("\r", "\\r")
            if len(preview) > 120:
                preview = preview[:117] + "..."
            m_iid = self._matches_tree.insert(
                "",
                tk.END,
                text=f"Match #{m.match_index}",
                values=(f"[{m.start}:{m.end}]", preview),
                open=(m.match_index <= 15),
            )
            self._span_map[m_iid] = (m.start, m.end)

            for g in m.groups:
                g_label = f"Group {g.group_index} (?P<{g.group_name}>)" if g.group_name else f"Group {g.group_index}"
                g_span = f"[{g.start}:{g.end}]" if g.start >= 0 else "[unmatched]"
                g_val = "<None>" if g.text is None else g.text.replace("\n", "\\n")
                g_iid = self._matches_tree.insert(
                    m_iid,
                    tk.END,
                    text=g_label,
                    values=(g_span, g_val[:120]),
                )
                if g.start >= 0:
                    self._span_map[g_iid] = (g.start, g.end)

    # ------------------------------------------------------------------
    # Tab 2: Plain-English AST Explainer & ReDoS Safety Card
    # ------------------------------------------------------------------
    def _build_explainer_redos_tab(self) -> None:
        tab = tk.Frame(self.notebook, bg=PALETTE["bg_surface"], padx=8, pady=8)
        self.notebook.add(tab, text="📖 Explainer & ReDoS")

        # Top ReDoS Safety Card
        self._redos_card = tk.Frame(
            tab,
            bg=PALETTE["bg_canvas"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=10,
            pady=8,
        )
        self._redos_card.pack(fill=tk.X, pady=(0, 8))

        badge_row = tk.Frame(self._redos_card, bg=PALETTE["bg_canvas"])
        badge_row.pack(fill=tk.X)

        tk.Label(
            badge_row,
            text="STATIC ReDoS SAFETY ANALYZER",
            bg=PALETTE["bg_canvas"],
            fg=PALETTE["text_muted"],
            font=FONTS["kpi_label"],
        ).pack(side=tk.LEFT)

        self._redos_badge = tk.Label(
            badge_row,
            text=" LOW RISK ",
            bg="#14532D",
            fg=PALETTE["emerald"],
            font=FONTS["ui_small_bold"],
            padx=8,
            pady=2,
        )
        self._redos_badge.pack(side=tk.RIGHT)

        self._redos_details = tk.Text(
            self._redos_card,
            bg=PALETTE["bg_canvas"],
            fg=PALETTE["text_primary"],
            font=FONTS["ui_small"],
            height=4,
            wrap=tk.WORD,
            relief=tk.FLAT,
            state=tk.DISABLED,
        )
        self._redos_details.pack(fill=tk.X, pady=(6, 0))

        # Bottom AST Explainer Treeview
        tk.Label(
            tab,
            text="PLAIN-ENGLISH AST BREAKDOWN",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["aqua"],
            font=FONTS["kpi_label"],
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 4))

        tree_wrap = tk.Frame(tab, bg=PALETTE["bg_surface"])
        tree_wrap.pack(fill=tk.BOTH, expand=True)

        self._ast_tree = ttk.Treeview(
            tree_wrap,
            columns=("token", "type", "explanation"),
            show="headings",
        )
        self._ast_tree.heading("token", text="Token", anchor="w")
        self._ast_tree.heading("type", text="Type", anchor="w")
        self._ast_tree.heading("explanation", text="Plain-English Explanation", anchor="w")
        self._ast_tree.column("token", width=140, minwidth=90)
        self._ast_tree.column("type", width=110, minwidth=80)
        self._ast_tree.column("explanation", width=330, minwidth=180)

        y_scroll = ttk.Scrollbar(tree_wrap, orient=tk.VERTICAL, command=self._ast_tree.yview)
        self._ast_tree.configure(yscrollcommand=y_scroll.set)
        y_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._ast_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def update_explainer_and_redos(self, nodes: list[RegexNode], report: ReDoSReport) -> None:
        self._current_ast = nodes

        # Update ReDoS badge & text
        if report.risk_level == ReDoSRiskLevel.HIGH:
            self._redos_badge.configure(text=" HIGH RISK ", bg="#4C1D2B", fg=PALETTE["rose"])
        elif report.risk_level == ReDoSRiskLevel.MEDIUM:
            self._redos_badge.configure(text=" MEDIUM RISK ", bg="#4A2B11", fg=PALETTE["amber"])
        else:
            self._redos_badge.configure(text=" LOW RISK ", bg="#14532D", fg=PALETTE["emerald"])

        self._redos_details.configure(state=tk.NORMAL)
        self._redos_details.delete("1.0", tk.END)
        if not report.warnings:
            self._redos_details.insert(
                "1.0",
                "No catastrophic backtracking antipatterns detected. Pattern structure appears safe for linear/bounded evaluation.",
            )
        else:
            lines: list[str] = []
            for idx, w in enumerate(report.warnings, start=1):
                lines.append(f"{idx}. [{w.severity.value}] {w.code} near `{w.snippet}`")
                lines.append(f"   Risk: {w.explanation}")
                lines.append(f"   Fix:  {w.mitigation}")
            self._redos_details.insert("1.0", "\n".join(lines))
        self._redos_details.configure(state=tk.DISABLED)

        # Update AST breakdown table
        self._ast_tree.delete(*self._ast_tree.get_children())
        for depth, ntype, token, desc in flatten_explanation(nodes):
            indent = "  " * depth
            display_tok = token if len(token) <= 36 else token[:33] + "..."
            self._ast_tree.insert("", tk.END, values=(f"{indent}{display_tok}", ntype, desc))

        # Re-render railroad canvas as well
        self.render_railroad(nodes)

    # ------------------------------------------------------------------
    # Tab 3: Pure-Tkinter Railroad Diagram Canvas
    # ------------------------------------------------------------------
    def _build_railroad_tab(self) -> None:
        tab = tk.Frame(self.notebook, bg=PALETTE["bg_surface"], padx=8, pady=8)
        self.notebook.add(tab, text="🚆 Railroad Diagram")

        top_bar = tk.Frame(tab, bg=PALETTE["bg_surface"])
        top_bar.pack(fill=tk.X, pady=(0, 6))
        tk.Label(
            top_bar,
            text="VISUAL REGEX FLOW DIAGRAM (PURE TKINTER CANVAS)",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["aqua"],
            font=FONTS["kpi_label"],
        ).pack(side=tk.LEFT)

        canvas_wrap = tk.Frame(
            tab,
            bg=PALETTE["bg_canvas"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
        )
        canvas_wrap.pack(fill=tk.BOTH, expand=True)

        self._rail_canvas = tk.Canvas(
            canvas_wrap,
            bg=PALETTE["bg_canvas"],
            highlightthickness=0,
        )
        x_scroll = ttk.Scrollbar(canvas_wrap, orient=tk.HORIZONTAL, command=self._rail_canvas.xview)
        y_scroll = ttk.Scrollbar(canvas_wrap, orient=tk.VERTICAL, command=self._rail_canvas.yview)
        self._rail_canvas.configure(xscrollcommand=x_scroll.set, yscrollcommand=y_scroll.set)

        x_scroll.pack(side=tk.BOTTOM, fill=tk.X)
        y_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._rail_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._rail_canvas.bind("<Configure>", lambda _e: self.render_railroad(self._current_ast))

    def _draw_rounded_box(
        self,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        radius: int,
        fill: str,
        outline: str,
        width: int = 2,
    ) -> None:
        r = min(radius, (x2 - x1) // 2, (y2 - y1) // 2)
        points = [
            x1 + r, y1,
            x2 - r, y1,
            x2, y1,
            x2, y1 + r,
            x2, y2 - r,
            x2, y2,
            x2 - r, y2,
            x1 + r, y2,
            x1, y2,
            x1, y2 - r,
            x1, y1 + r,
            x1, y1,
        ]
        self._rail_canvas.create_polygon(
            points,
            smooth=True,
            fill=fill,
            outline=outline,
            width=width,
        )

    def render_railroad(self, nodes: list[RegexNode]) -> None:
        """Render a horizontal railroad flow diagram of top-level RegexNode items."""
        canvas = self._rail_canvas
        canvas.delete("all")

        height = max(240, canvas.winfo_height())
        mid_y = max(120, height // 2)

        if not nodes:
            canvas.create_text(
                220,
                mid_y,
                text="Enter a regular expression to visualize its railroad flow diagram.",
                fill=PALETTE["text_muted"],
                font=FONTS["ui"],
            )
            canvas.configure(scrollregion=(0, 0, 440, height))
            return

        # Group quantifier nodes with their preceding target node so loop-back arcs render cleanly
        paired: list[tuple[RegexNode, Optional[RegexNode]]] = []
        idx = 0
        while idx < len(nodes):
            cur = nodes[idx]
            nxt = nodes[idx + 1] if idx + 1 < len(nodes) else None
            if nxt is not None and nxt.node_type == "QUANTIFIER" and cur.node_type != "QUANTIFIER":
                paired.append((cur, nxt))
                idx += 2
            else:
                paired.append((cur, None))
                idx += 1

        # START dot
        cursor_x = 34
        dot_r = 9
        canvas.create_oval(
            cursor_x - dot_r,
            mid_y - dot_r,
            cursor_x + dot_r,
            mid_y + dot_r,
            fill=PALETTE["gold"],
            outline=PALETTE["text_primary"],
            width=2,
        )
        canvas.create_text(cursor_x, mid_y + 22, text="START", fill=PALETTE["gold"], font=FONTS["kpi_label"])
        cursor_x += dot_r

        box_h = 46
        gap = 28

        for node, quant in paired[:60]:
            # Connecting rail
            next_x = cursor_x + gap
            canvas.create_line(cursor_x, mid_y, next_x, mid_y, fill=PALETTE["aqua"], width=2)
            cursor_x = next_x

            label_text = node.token if len(node.token) <= 22 else node.token[:19] + "..."
            box_w = max(72, min(220, len(label_text) * 9 + 28))
            fill_col, text_col = NODE_COLORS.get(node.node_type, (PALETTE["bg_surface_alt"], PALETTE["text_primary"]))

            x1 = cursor_x
            x2 = cursor_x + box_w
            y1 = mid_y - box_h // 2
            y2 = mid_y + box_h // 2

            self._draw_rounded_box(x1, y1, x2, y2, radius=10, fill=fill_col, outline=text_col, width=2)
            canvas.create_text(
                (x1 + x2) // 2,
                mid_y - 6,
                text=label_text,
                fill=text_col,
                font=FONTS["mono_small"],
            )
            canvas.create_text(
                (x1 + x2) // 2,
                mid_y + 12,
                text=node.node_type,
                fill=PALETTE["text_muted"],
                font=("Segoe UI", 7, "bold"),
            )

            # Quantifier loop-back / bypass arc
            if quant is not None:
                q_tok = quant.token
                # Top loop-back arrow for repeating quantifiers (*, +, {m,n})
                if not q_tok.startswith("?"):
                    loop_y = y1 - 24
                    canvas.create_line(
                        x2 - 12, y1,
                        x2 - 12, loop_y,
                        x1 + 12, loop_y,
                        x1 + 12, y1,
                        fill=PALETTE["amber"],
                        width=2,
                        arrow=tk.LAST,
                    )
                    canvas.create_text(
                        (x1 + x2) // 2,
                        loop_y - 10,
                        text=f"repeat {q_tok}",
                        fill=PALETTE["amber"],
                        font=FONTS["ui_small_bold"],
                    )
                # Bottom bypass line for optional (*, ?, {0,...})
                if q_tok.startswith("*") or q_tok.startswith("?") or q_tok.startswith("{0"):
                    bypass_y = y2 + 22
                    canvas.create_line(
                        x1 - 10, mid_y,
                        x1 - 10, bypass_y,
                        x2 + 10, bypass_y,
                        x2 + 10, mid_y,
                        fill=PALETTE["text_muted"],
                        width=1,
                        dash=(4, 3),
                    )
                    canvas.create_text(
                        (x1 + x2) // 2,
                        bypass_y + 10,
                        text="skip (optional)" if q_tok.startswith("?") else "0x bypass",
                        fill=PALETTE["text_muted"],
                        font=("Segoe UI", 7),
                    )

            cursor_x = x2

        # Final rail + END dot
        end_x = cursor_x + gap + dot_r
        canvas.create_line(cursor_x, mid_y, end_x - dot_r, mid_y, fill=PALETTE["aqua"], width=2)
        canvas.create_oval(
            end_x - dot_r,
            mid_y - dot_r,
            end_x + dot_r,
            mid_y + dot_r,
            fill=PALETTE["emerald"],
            outline=PALETTE["text_primary"],
            width=2,
        )
        canvas.create_text(end_x, mid_y + 22, text="END", fill=PALETTE["emerald"], font=FONTS["kpi_label"])

        total_w = max(500, end_x + 60)
        canvas.configure(scrollregion=(0, 0, total_w, max(height, mid_y + 80)))

    # ------------------------------------------------------------------
    # Tab 4: Unit-Test Suite & Local Batch File Scanner
    # ------------------------------------------------------------------
    def _build_tests_and_batch_tab(self) -> None:
        tab = tk.Frame(self.notebook, bg=PALETTE["bg_surface"], padx=8, pady=8)
        self.notebook.add(tab, text="🧪 Unit Tests & Batch File")

        split = ttk.PanedWindow(tab, orient=tk.VERTICAL)
        split.pack(fill=tk.BOTH, expand=True)

        # Top: Unit Test Suite
        unit_frame = tk.Frame(split, bg=PALETTE["bg_surface"])
        split.add(unit_frame, weight=1)

        tk.Label(
            unit_frame,
            text="REGEX UNIT-TEST ASSERTION SUITE",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["gold"],
            font=FONTS["kpi_label"],
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 6))

        form = tk.Frame(unit_frame, bg=PALETTE["bg_surface"])
        form.pack(fill=tk.X, pady=(0, 6))

        self._ut_name_var = tk.StringVar(value="Valid sample")
        self._ut_input_var = tk.StringVar(value="")
        self._ut_assert_var = tk.StringVar(value=AssertionType.MUST_MATCH.value)

        tk.Label(form, text="Name:", bg=PALETTE["bg_surface"], fg=PALETTE["text_muted"], font=FONTS["ui_small"]).pack(side=tk.LEFT)
        ttk.Entry(form, textvariable=self._ut_name_var, width=15).pack(side=tk.LEFT, padx=(4, 8))

        tk.Label(form, text="Input:", bg=PALETTE["bg_surface"], fg=PALETTE["text_muted"], font=FONTS["ui_small"]).pack(side=tk.LEFT)
        ttk.Entry(form, textvariable=self._ut_input_var, width=22).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 8))

        ttk.Combobox(
            form,
            textvariable=self._ut_assert_var,
            values=[a.value for a in AssertionType],
            state="readonly",
            width=15,
        ).pack(side=tk.LEFT, padx=(0, 6))

        btn_row = tk.Frame(unit_frame, bg=PALETTE["bg_surface"])
        btn_row.pack(fill=tk.X, pady=(0, 6))

        ttk.Button(btn_row, text="+ Add Test", style="Aqua.TButton", command=self._add_unit_test).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(btn_row, text="▶ Run Suite", style="Accent.TButton", command=self._trigger_run_tests).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(btn_row, text="Remove", style="Danger.TButton", command=self._remove_selected_test).pack(side=tk.LEFT)

        ut_tree_wrap = tk.Frame(unit_frame, bg=PALETTE["bg_surface"])
        ut_tree_wrap.pack(fill=tk.BOTH, expand=True)

        self._ut_tree = ttk.Treeview(
            ut_tree_wrap,
            columns=("status", "name", "assertion", "input", "detail"),
            show="headings",
        )
        for col, title, w in [
            ("status", "Status", 68),
            ("name", "Test Name", 110),
            ("assertion", "Assertion", 105),
            ("input", "Input", 130),
            ("detail", "Actual Result", 180),
        ]:
            self._ut_tree.heading(col, text=title, anchor="w")
            self._ut_tree.column(col, width=w, minwidth=60)

        self._ut_tree.tag_configure("pass", foreground=PALETTE["emerald"])
        self._ut_tree.tag_configure("fail", foreground=PALETTE["rose"])
        self._ut_tree.tag_configure("pending", foreground=PALETTE["text_muted"])

        ut_scroll = ttk.Scrollbar(ut_tree_wrap, orient=tk.VERTICAL, command=self._ut_tree.yview)
        self._ut_tree.configure(yscrollcommand=ut_scroll.set)
        ut_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._ut_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Bottom: Local Batch File Scanner
        batch_frame = tk.Frame(split, bg=PALETTE["bg_surface"], pady=8)
        split.add(batch_frame, weight=1)

        tk.Label(
            batch_frame,
            text="LOCAL BATCH FILE SCANNER (.LOG / .CSV / .TXT)",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["aqua"],
            font=FONTS["kpi_label"],
            anchor="w",
        ).pack(fill=tk.X, pady=(0, 6))

        batch_ctrl = tk.Frame(batch_frame, bg=PALETTE["bg_surface"])
        batch_ctrl.pack(fill=tk.X, pady=(0, 6))

        self._batch_scan_btn = ttk.Button(
            batch_ctrl,
            text="📂 Scan Local File...",
            style="Aqua.TButton",
            command=self._on_scan_batch_file,
        )
        self._batch_scan_btn.pack(side=tk.LEFT, padx=(0, 6))

        self._batch_cancel_btn = ttk.Button(
            batch_ctrl,
            text="⏹ Cancel",
            style="Danger.TButton",
            command=self._on_cancel_batch_scan,
            state=tk.DISABLED,
        )
        self._batch_cancel_btn.pack(side=tk.LEFT, padx=(0, 10))

        self._batch_summary_var = tk.StringVar(value="Select a local file to stream-scan line-by-line.")
        tk.Label(
            batch_ctrl,
            textvariable=self._batch_summary_var,
            bg=PALETTE["bg_surface"],
            fg=PALETTE["text_muted"],
            font=FONTS["ui_small"],
            anchor="w",
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        batch_tree_wrap = tk.Frame(batch_frame, bg=PALETTE["bg_surface"])
        batch_tree_wrap.pack(fill=tk.BOTH, expand=True)

        self._batch_tree = ttk.Treeview(
            batch_tree_wrap,
            columns=("line", "hits", "text"),
            show="headings",
        )
        self._batch_tree.heading("line", text="Line #", anchor="w")
        self._batch_tree.heading("hits", text="Hits", anchor="w")
        self._batch_tree.heading("text", text="Line Text", anchor="w")
        self._batch_tree.column("line", width=70, minwidth=55)
        self._batch_tree.column("hits", width=55, minwidth=45)
        self._batch_tree.column("text", width=420, minwidth=200)

        b_scroll = ttk.Scrollbar(batch_tree_wrap, orient=tk.VERTICAL, command=self._batch_tree.yview)
        self._batch_tree.configure(yscrollcommand=b_scroll.set)
        b_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._batch_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def _add_unit_test(self) -> None:
        name = self._ut_name_var.get().strip() or f"Test #{len(self._unit_tests) + 1}"
        inp = self._ut_input_var.get()
        assertion_label = self._ut_assert_var.get()
        assertion = next(
            (a for a in AssertionType if a.value == assertion_label),
            AssertionType.MUST_MATCH,
        )
        tc = UnitTestCase(
            test_id=f"ut-{uuid.uuid4().hex[:6]}",
            name=name,
            input_text=inp,
            assertion=assertion,
        )
        self._unit_tests.append(tc)
        self._ut_tree.insert(
            "",
            tk.END,
            iid=tc.test_id,
            values=("PENDING", tc.name, tc.assertion.value, tc.input_text, "Not run yet"),
            tags=("pending",),
        )
        self._trigger_run_tests()

    def _remove_selected_test(self) -> None:
        sel = self._ut_tree.selection()
        if not sel:
            return
        tid = sel[0]
        self._unit_tests = [t for t in self._unit_tests if t.test_id != tid]
        self._ut_tree.delete(tid)
        self._trigger_run_tests()

    def _trigger_run_tests(self) -> None:
        if self._on_run_unit_tests:
            self._on_run_unit_tests(list(self._unit_tests))

    def get_unit_tests(self) -> list[UnitTestCase]:
        return list(self._unit_tests)

    def set_unit_test_results(self, results: list[UnitTestResult]) -> None:
        self._ut_tree.delete(*self._ut_tree.get_children())
        for res in results:
            tc = res.test_case
            status = "PASS" if res.passed else "FAIL"
            tag = "pass" if res.passed else "fail"
            self._ut_tree.insert(
                "",
                tk.END,
                iid=tc.test_id,
                values=(status, tc.name, tc.assertion.value, tc.input_text, res.actual_summary),
                tags=(tag,),
            )

    def set_batch_scanning(self, scanning: bool, message: Optional[str] = None) -> None:
        self._batch_scan_btn.configure(state=tk.DISABLED if scanning else tk.NORMAL)
        self._batch_cancel_btn.configure(state=tk.NORMAL if scanning else tk.DISABLED)
        if message:
            self._batch_summary_var.set(message)

    def set_batch_results(self, lines: list[BatchMatchLine], stats: dict[str, Any]) -> None:
        self._batch_tree.delete(*self._batch_tree.get_children())
        if stats.get("error"):
            self._batch_summary_var.set(f"Error: {stats['error']}")
            return

        status_flag = " [CANCELLED]" if stats.get("cancelled") else (" [TRUNCATED]" if stats.get("truncated") else "")
        self._batch_summary_var.set(
            f"Scanned {stats['lines_scanned']:,} lines | {stats['matching_lines']:,} matching lines | "
            f"{stats['total_matches']:,} hits in {stats['duration_ms']} ms{status_flag}"
        )
        for item in lines:
            self._batch_tree.insert(
                "",
                tk.END,
                values=(item.line_number, item.match_count, item.line_text),
            )

    # ------------------------------------------------------------------
    # Tab 5: Multi-Language CodeGen & Offline Pattern Cookbook
    # ------------------------------------------------------------------
    def _build_codegen_and_cookbook_tab(self) -> None:
        tab = tk.Frame(self.notebook, bg=PALETTE["bg_surface"], padx=8, pady=8)
        self.notebook.add(tab, text="💻 CodeGen & Cookbook")

        split = ttk.PanedWindow(tab, orient=tk.VERTICAL)
        split.pack(fill=tk.BOTH, expand=True)

        # Top: Multi-Language Code Generator
        cg_frame = tk.Frame(split, bg=PALETTE["bg_surface"])
        split.add(cg_frame, weight=1)

        cg_hdr = tk.Frame(cg_frame, bg=PALETTE["bg_surface"])
        cg_hdr.pack(fill=tk.X, pady=(0, 6))

        tk.Label(
            cg_hdr,
            text="MULTI-LANGUAGE CODE GENERATOR",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["gold"],
            font=FONTS["kpi_label"],
        ).pack(side=tk.LEFT)

        ttk.Button(
            cg_hdr,
            text="📋 Copy Code",
            style="Aqua.TButton",
            command=self._copy_generated_code,
        ).pack(side=tk.RIGHT)

        self._lang_var = tk.StringVar(value=SUPPORTED_LANGUAGES[0])
        lang_combo = ttk.Combobox(
            cg_hdr,
            textvariable=self._lang_var,
            values=list(SUPPORTED_LANGUAGES),
            state="readonly",
            width=14,
        )
        lang_combo.pack(side=tk.RIGHT, padx=(0, 8))
        lang_combo.bind("<<ComboboxSelected>>", lambda _e: self._refresh_code_preview())

        code_wrap = tk.Frame(
            cg_frame,
            bg=PALETTE["bg_canvas"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
        )
        code_wrap.pack(fill=tk.BOTH, expand=True)

        self._code_text = tk.Text(
            code_wrap,
            bg=PALETTE["bg_canvas"],
            fg=PALETTE["aqua"],
            font=FONTS["mono_small"],
            wrap=tk.NONE,
            height=9,
            relief=tk.FLAT,
            padx=8,
            pady=6,
            state=tk.DISABLED,
        )
        c_scroll_y = ttk.Scrollbar(code_wrap, orient=tk.VERTICAL, command=self._code_text.yview)
        c_scroll_x = ttk.Scrollbar(code_wrap, orient=tk.HORIZONTAL, command=self._code_text.xview)
        self._code_text.configure(yscrollcommand=c_scroll_y.set, xscrollcommand=c_scroll_x.set)
        c_scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        c_scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        self._code_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Bottom: Searchable Offline Cookbook & User Vault
        cb_frame = tk.Frame(split, bg=PALETTE["bg_surface"], pady=8)
        split.add(cb_frame, weight=1)

        cb_hdr = tk.Frame(cb_frame, bg=PALETTE["bg_surface"])
        cb_hdr.pack(fill=tk.X, pady=(0, 6))

        tk.Label(
            cb_hdr,
            text="OFFLINE COOKBOOK & USER VAULT",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["aqua"],
            font=FONTS["kpi_label"],
        ).pack(side=tk.LEFT)

        self._cb_search_var = tk.StringVar()
        search_entry = ttk.Entry(cb_hdr, textvariable=self._cb_search_var, width=22)
        search_entry.pack(side=tk.RIGHT)
        tk.Label(
            cb_hdr,
            text="Search:",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["text_muted"],
            font=FONTS["ui_small"],
        ).pack(side=tk.RIGHT, padx=(0, 6))
        self._cb_search_var.trace_add("write", lambda *_: self._handle_cookbook_search())

        cb_btns = tk.Frame(cb_frame, bg=PALETTE["bg_surface"])
        cb_btns.pack(fill=tk.X, pady=(0, 6))

        ttk.Button(
            cb_btns,
            text="⚡ Load into Studio",
            style="Accent.TButton",
            command=self._load_selected_cookbook_item,
        ).pack(side=tk.LEFT, padx=(0, 6))

        ttk.Button(
            cb_btns,
            text="🗑️ Delete User Pattern",
            style="Danger.TButton",
            command=self._delete_selected_cookbook_item,
        ).pack(side=tk.LEFT)

        cb_tree_wrap = tk.Frame(cb_frame, bg=PALETTE["bg_surface"])
        cb_tree_wrap.pack(fill=tk.BOTH, expand=True)

        self._cb_tree = ttk.Treeview(
            cb_tree_wrap,
            columns=("source", "name", "category", "pattern"),
            show="headings",
        )
        for col, title, w in [
            ("source", "Origin", 65),
            ("name", "Pattern Name", 165),
            ("category", "Category", 105),
            ("pattern", "Expression", 220),
        ]:
            self._cb_tree.heading(col, text=title, anchor="w")
            self._cb_tree.column(col, width=w, minwidth=55)

        cb_scroll = ttk.Scrollbar(cb_tree_wrap, orient=tk.VERTICAL, command=self._cb_tree.yview)
        self._cb_tree.configure(yscrollcommand=cb_scroll.set)
        cb_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._cb_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self._cb_tree.bind("<Double-1>", lambda _e: self._load_selected_cookbook_item())

    def update_codegen(self, pattern: str, flags: RegexFlags, replacement: str) -> None:
        self._current_pattern = pattern
        self._current_flags = flags
        self._current_replacement = replacement
        self._refresh_code_preview()

    def _refresh_code_preview(self) -> None:
        lang = self._lang_var.get()
        snippet = generate_code(
            lang,
            self._current_pattern,
            self._current_flags,
            self._current_replacement or None,
        )
        self._code_text.configure(state=tk.NORMAL)
        self._code_text.delete("1.0", tk.END)
        self._code_text.insert("1.0", snippet)
        self._code_text.configure(state=tk.DISABLED)

    def _copy_generated_code(self) -> None:
        code = self._code_text.get("1.0", "end-1c")
        self.clipboard_clear()
        self.clipboard_append(code)
        if self._on_status_feedback:
            self._on_status_feedback(f"Copied {self._lang_var.get()} code snippet to clipboard.")

    def set_cookbook_patterns(self, patterns: list[SavedPattern]) -> None:
        self._cookbook_items.clear()
        self._cb_tree.delete(*self._cb_tree.get_children())
        for p in patterns:
            self._cookbook_items[p.pattern_id] = p
            origin = "Built-in" if p.builtin else "User"
            pat_preview = p.pattern if len(p.pattern) <= 48 else p.pattern[:45] + "..."
            self._cb_tree.insert(
                "",
                tk.END,
                iid=p.pattern_id,
                values=(origin, p.name, p.category, pat_preview),
            )

    def _handle_cookbook_search(self) -> None:
        if self._on_cookbook_search:
            results = self._on_cookbook_search(self._cb_search_var.get())
            self.set_cookbook_patterns(results)

    def _load_selected_cookbook_item(self) -> None:
        sel = self._cb_tree.selection()
        if not sel:
            return
        if self._on_load_cookbook_pattern:
            self._on_load_cookbook_pattern(sel[0])

    def _delete_selected_cookbook_item(self) -> None:
        sel = self._cb_tree.selection()
        if not sel:
            return
        pid = sel[0]
        item = self._cookbook_items.get(pid)
        if item and item.builtin:
            if self._on_status_feedback:
                self._on_status_feedback("Built-in cookbook presets cannot be deleted.")
            return
        if self._on_delete_user_pattern:
            self._on_delete_user_pattern(pid)
