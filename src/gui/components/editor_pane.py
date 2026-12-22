"""Left-hand studio workspace: pattern editor, multi-color highlighter, and substitution lab."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from src.gui.styles import FONTS, PALETTE
from src.models.regex_models import EvalResult, RegexFlags


HIGHLIGHT_TAGS = (
    "match_even",
    "match_odd",
    "group_1",
    "group_2",
    "group_3",
    "match_selected",
)


class EditorPane(tk.Frame):
    """Pattern input bar, live multi-color test string editor, and substitution preview lab."""

    def __init__(
        self,
        parent: tk.Widget,
        on_input_change: Optional[Callable[[], None]] = None,
        on_load_sample: Optional[Callable[[], None]] = None,
        on_copy_feedback: Optional[Callable[[str], None]] = None,
    ) -> None:
        super().__init__(parent, bg=PALETTE["bg_canvas"])
        self._on_input_change = on_input_change
        self._on_load_sample = on_load_sample
        self._on_copy_feedback = on_copy_feedback
        self._suppress_events = False
        self._sub_visible = True

        self._build_pattern_bar()
        self._build_vertical_split()

    def _build_pattern_bar(self) -> None:
        card = tk.Frame(
            self,
            bg=PALETTE["bg_surface"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=10,
            pady=8,
        )
        card.pack(fill=tk.X, pady=(0, 8))

        header = tk.Frame(card, bg=PALETTE["bg_surface"])
        header.pack(fill=tk.X, pady=(0, 6))

        tk.Label(
            header,
            text="REGULAR EXPRESSION",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["gold"],
            font=FONTS["kpi_label"],
        ).pack(side=tk.LEFT)

        self._pattern_len_lbl = tk.Label(
            header,
            text="0 chars",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["text_muted"],
            font=FONTS["ui_small"],
        )
        self._pattern_len_lbl.pack(side=tk.RIGHT)

        input_row = tk.Frame(
            card,
            bg=PALETTE["bg_canvas"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=6,
            pady=4,
        )
        input_row.pack(fill=tk.X)

        tk.Label(
            input_row,
            text="/",
            bg=PALETTE["bg_canvas"],
            fg=PALETTE["aqua"],
            font=FONTS["mono_pattern"],
        ).pack(side=tk.LEFT, padx=(2, 4))

        self._pattern_var = tk.StringVar()
        self._pattern_entry = tk.Entry(
            input_row,
            textvariable=self._pattern_var,
            bg=PALETTE["bg_canvas"],
            fg=PALETTE["gold"],
            insertbackground=PALETTE["gold"],
            selectbackground=PALETTE["border"],
            selectforeground=PALETTE["text_primary"],
            font=FONTS["mono_pattern"],
            relief=tk.FLAT,
            bd=0,
        )
        self._pattern_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self._pattern_var.trace_add("write", lambda *_: self._handle_pattern_edit())

        self._flags_suffix_var = tk.StringVar(value="/m")
        tk.Label(
            input_row,
            textvariable=self._flags_suffix_var,
            bg=PALETTE["bg_canvas"],
            fg=PALETTE["aqua"],
            font=FONTS["mono_pattern"],
        ).pack(side=tk.RIGHT, padx=(4, 2))

        # Inline error / timeout banner (hidden when valid)
        self._error_var = tk.StringVar(value="")
        self._error_banner = tk.Label(
            card,
            textvariable=self._error_var,
            bg="#3B1220",
            fg=PALETTE["rose"],
            font=FONTS["ui_small_bold"],
            anchor="w",
            padx=8,
            pady=4,
            justify=tk.LEFT,
            wraplength=560,
        )

    def _build_vertical_split(self) -> None:
        self._v_pane = ttk.PanedWindow(self, orient=tk.VERTICAL)
        self._v_pane.pack(fill=tk.BOTH, expand=True)

        # Top pane: Test String Editor
        test_card = tk.Frame(
            self._v_pane,
            bg=PALETTE["bg_surface"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=10,
            pady=8,
        )
        self._v_pane.add(test_card, weight=3)

        test_hdr = tk.Frame(test_card, bg=PALETTE["bg_surface"])
        test_hdr.pack(fill=tk.X, pady=(0, 6))

        tk.Label(
            test_hdr,
            text="TEST STRING (LIVE MULTI-COLOR CAPTURE HIGHLIGHTING)",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["aqua"],
            font=FONTS["kpi_label"],
        ).pack(side=tk.LEFT)

        self._text_stats_var = tk.StringVar(value="0 lines | 0 chars")
        tk.Label(
            test_hdr,
            textvariable=self._text_stats_var,
            bg=PALETTE["bg_surface"],
            fg=PALETTE["text_muted"],
            font=FONTS["ui_small"],
        ).pack(side=tk.RIGHT, padx=(8, 0))

        ttk.Button(
            test_hdr,
            text="Clear",
            command=self._clear_test_text,
        ).pack(side=tk.RIGHT, padx=3)

        ttk.Button(
            test_hdr,
            text="Load Sample",
            command=self._trigger_load_sample,
        ).pack(side=tk.RIGHT, padx=3)

        # Legend strip for match & capture group colors
        legend = tk.Frame(test_card, bg=PALETTE["bg_surface"])
        legend.pack(fill=tk.X, pady=(0, 6))
        for label, bg_col, fg_col in [
            ("Match A", PALETTE["hl_match_even"], PALETTE["gold"]),
            ("Match B", PALETTE["hl_match_odd"], PALETTE["amber"]),
            ("Group 1", PALETTE["hl_group_1"], PALETTE["aqua"]),
            ("Group 2", PALETTE["hl_group_2"], "#D8B4FE"),
            ("Group 3+", PALETTE["hl_group_3"], PALETTE["emerald"]),
        ]:
            tk.Label(
                legend,
                text=f" {label} ",
                bg=bg_col,
                fg=fg_col,
                font=FONTS["ui_small_bold"],
                padx=4,
                pady=1,
            ).pack(side=tk.LEFT, padx=(0, 6))

        editor_wrap = tk.Frame(test_card, bg=PALETTE["bg_canvas"], highlightbackground=PALETTE["border"], highlightthickness=1)
        editor_wrap.pack(fill=tk.BOTH, expand=True)

        self._test_text = tk.Text(
            editor_wrap,
            bg=PALETTE["bg_canvas"],
            fg=PALETTE["text_primary"],
            insertbackground=PALETTE["gold"],
            selectbackground=PALETTE["border"],
            selectforeground=PALETTE["text_primary"],
            font=FONTS["mono"],
            wrap=tk.WORD,
            undo=True,
            relief=tk.FLAT,
            padx=10,
            pady=8,
        )
        y_scroll = ttk.Scrollbar(editor_wrap, orient=tk.VERTICAL, command=self._test_text.yview)
        self._test_text.configure(yscrollcommand=y_scroll.set)
        y_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._test_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # Configure highlight tags (higher priority for groups & selected span)
        self._test_text.tag_configure("match_even", background=PALETTE["hl_match_even"], foreground=PALETTE["text_primary"])
        self._test_text.tag_configure("match_odd", background=PALETTE["hl_match_odd"], foreground=PALETTE["text_primary"])
        self._test_text.tag_configure("group_1", background=PALETTE["hl_group_1"], foreground=PALETTE["aqua"])
        self._test_text.tag_configure("group_2", background=PALETTE["hl_group_2"], foreground="#E9D5FF")
        self._test_text.tag_configure("group_3", background=PALETTE["hl_group_3"], foreground=PALETTE["emerald"])
        self._test_text.tag_configure(
            "match_selected",
            background=PALETTE["hl_selected"],
            foreground=PALETTE["gold"],
            underline=True,
        )
        self._test_text.tag_raise("group_1")
        self._test_text.tag_raise("group_2")
        self._test_text.tag_raise("group_3")
        self._test_text.tag_raise("match_selected")

        self._test_text.bind("<<Modified>>", self._handle_text_modified)

        # Bottom pane: Collapsible Substitution Lab
        self._sub_card = tk.Frame(
            self._v_pane,
            bg=PALETTE["bg_surface"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=10,
            pady=8,
        )
        self._v_pane.add(self._sub_card, weight=2)

        sub_hdr = tk.Frame(self._sub_card, bg=PALETTE["bg_surface"])
        sub_hdr.pack(fill=tk.X, pady=(0, 6))

        self._toggle_sub_btn = ttk.Button(
            sub_hdr,
            text="▾ SUBSTITUTION LAB",
            command=self._toggle_substitution_body,
        )
        self._toggle_sub_btn.pack(side=tk.LEFT)

        self._sub_count_var = tk.StringVar(value="0 replacements")
        tk.Label(
            sub_hdr,
            textvariable=self._sub_count_var,
            bg=PALETTE["bg_surface"],
            fg=PALETTE["emerald"],
            font=FONTS["ui_small_bold"],
        ).pack(side=tk.LEFT, padx=(10, 0))

        ttk.Button(
            sub_hdr,
            text="📋 Copy Result",
            style="Aqua.TButton",
            command=self._copy_substitution_result,
        ).pack(side=tk.RIGHT)

        self._sub_body = tk.Frame(self._sub_card, bg=PALETTE["bg_surface"])
        self._sub_body.pack(fill=tk.BOTH, expand=True)

        rep_row = tk.Frame(self._sub_body, bg=PALETTE["bg_surface"])
        rep_row.pack(fill=tk.X, pady=(0, 6))

        tk.Label(
            rep_row,
            text="Replace with:",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["text_muted"],
            font=FONTS["ui_small_bold"],
        ).pack(side=tk.LEFT, padx=(0, 8))

        self._replacement_var = tk.StringVar()
        self._replacement_entry = ttk.Entry(
            rep_row,
            textvariable=self._replacement_var,
            font=FONTS["mono_small"],
        )
        self._replacement_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self._replacement_var.trace_add("write", lambda *_: self._emit_change())

        tk.Label(
            rep_row,
            text=r"Supports \1, \g<name>",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["text_muted"],
            font=FONTS["ui_small"],
        ).pack(side=tk.RIGHT, padx=(8, 0))

        preview_wrap = tk.Frame(
            self._sub_body,
            bg=PALETTE["bg_canvas"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
        )
        preview_wrap.pack(fill=tk.BOTH, expand=True)

        self._sub_preview = tk.Text(
            preview_wrap,
            bg=PALETTE["bg_canvas"],
            fg=PALETTE["emerald"],
            font=FONTS["mono_small"],
            wrap=tk.WORD,
            height=5,
            relief=tk.FLAT,
            padx=10,
            pady=6,
            state=tk.DISABLED,
        )
        sub_scroll = ttk.Scrollbar(preview_wrap, orient=tk.VERTICAL, command=self._sub_preview.yview)
        self._sub_preview.configure(yscrollcommand=sub_scroll.set)
        sub_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self._sub_preview.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def _toggle_substitution_body(self) -> None:
        self._sub_visible = not self._sub_visible
        if self._sub_visible:
            self._sub_body.pack(fill=tk.BOTH, expand=True)
            self._toggle_sub_btn.configure(text="▾ SUBSTITUTION LAB")
        else:
            self._sub_body.pack_forget()
            self._toggle_sub_btn.configure(text="▸ SUBSTITUTION LAB")

    def _handle_pattern_edit(self) -> None:
        pat = self._pattern_var.get()
        self._pattern_len_lbl.configure(text=f"{len(pat)} chars")
        self._emit_change()

    def _handle_text_modified(self, _event: tk.Event) -> None:
        if self._test_text.edit_modified():
            self._test_text.edit_modified(False)
            self._update_text_stats()
            self._emit_change()

    def _emit_change(self) -> None:
        if not self._suppress_events and self._on_input_change:
            self._on_input_change()

    def _clear_test_text(self) -> None:
        self.set_test_text("")
        self._emit_change()

    def _trigger_load_sample(self) -> None:
        if self._on_load_sample:
            self._on_load_sample()

    def _copy_substitution_result(self) -> None:
        text = self._sub_preview.get("1.0", "end-1c")
        self.clipboard_clear()
        self.clipboard_append(text)
        if self._on_copy_feedback:
            self._on_copy_feedback("Copied substitution result to clipboard.")

    def _update_text_stats(self) -> None:
        content = self.get_test_text()
        line_count = content.count("\n") + (1 if content else 0)
        self._text_stats_var.set(f"{line_count:,} lines | {len(content):,} chars")

    # Public getters/setters
    def get_pattern(self) -> str:
        return self._pattern_var.get()

    def set_pattern(self, pattern: str) -> None:
        self._suppress_events = True
        try:
            self._pattern_var.set(pattern)
            self._pattern_len_lbl.configure(text=f"{len(pattern)} chars")
        finally:
            self._suppress_events = False

    def get_test_text(self) -> str:
        return self._test_text.get("1.0", "end-1c")

    def set_test_text(self, text: str) -> None:
        self._suppress_events = True
        try:
            self._test_text.delete("1.0", tk.END)
            self._test_text.insert("1.0", text)
            self._test_text.edit_modified(False)
            self._update_text_stats()
        finally:
            self._suppress_events = False

    def get_replacement(self) -> str:
        return self._replacement_var.get()

    def set_replacement(self, replacement: str) -> None:
        self._suppress_events = True
        try:
            self._replacement_var.set(replacement)
        finally:
            self._suppress_events = False

    def update_flags_suffix(self, flags: RegexFlags) -> None:
        self._flags_suffix_var.set(f"/{flags.to_flag_string()}")

    def clear_highlights(self) -> None:
        for tag in HIGHLIGHT_TAGS:
            self._test_text.tag_remove(tag, "1.0", tk.END)

    def apply_eval_result(self, result: EvalResult) -> None:
        """Render inline error banners, multi-color match/group tags, and substitution preview."""
        self.clear_highlights()
        self.update_flags_suffix(result.flags)

        if result.error_message:
            self._error_var.set(f"⚠ {result.error_message}")
            if not self._error_banner.winfo_ismapped():
                self._error_banner.pack(fill=tk.X, pady=(6, 0))
        else:
            self._error_var.set("")
            if self._error_banner.winfo_ismapped():
                self._error_banner.pack_forget()

        if result.is_valid:
            # Cap highlight tagging to 1500 spans so massive inputs remain instant
            for idx, m in enumerate(result.matches[:1500]):
                if m.start < m.end:
                    tag = "match_even" if idx % 2 == 0 else "match_odd"
                    self._test_text.tag_add(
                        tag,
                        f"1.0 + {m.start} chars",
                        f"1.0 + {m.end} chars",
                    )
                for grp in m.groups:
                    if grp.start >= 0 and grp.end > grp.start:
                        if grp.group_index == 1:
                            g_tag = "group_1"
                        elif grp.group_index == 2:
                            g_tag = "group_2"
                        else:
                            g_tag = "group_3"
                        self._test_text.tag_add(
                            g_tag,
                            f"1.0 + {grp.start} chars",
                            f"1.0 + {grp.end} chars",
                        )

        # Update substitution preview
        self._sub_preview.configure(state=tk.NORMAL)
        self._sub_preview.delete("1.0", tk.END)
        if result.substituted_text is not None:
            self._sub_preview.insert("1.0", result.substituted_text)
            self._sub_count_var.set(f"{result.substitution_count:,} replacement(s)")
        else:
            self._sub_preview.insert("1.0", "(Enter a replacement template above to preview substitutions)")
            self._sub_count_var.set("0 replacements")
        self._sub_preview.configure(state=tk.DISABLED)

    def focus_span(self, start: int, end: int) -> None:
        """Scroll to and highlight a specific character span clicked in the Match Tree."""
        self._test_text.tag_remove("match_selected", "1.0", tk.END)
        if start < 0:
            return
        start_idx = f"1.0 + {start} chars"
        end_idx = f"1.0 + {max(start + 1, end)} chars"
        self._test_text.tag_add("match_selected", start_idx, end_idx)
        self._test_text.see(start_idx)
