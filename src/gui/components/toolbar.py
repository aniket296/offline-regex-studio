"""Top studio action toolbar with engine selector, toggleable flag pills, and export controls."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from src.gui.styles import FONTS, PALETTE
from src.models.regex_models import EngineFlavor, RegexFlags, SavedPattern


FLAVOR_LABELS: dict[str, EngineFlavor] = {
    "regex (Timeout/Unicode)": EngineFlavor.REGEX,
    "re (Python Stdlib)": EngineFlavor.STDLIB_RE,
}
FLAVOR_TO_LABEL: dict[EngineFlavor, str] = {v: k for k, v in FLAVOR_LABELS.items()}


class StudioToolbar(tk.Frame):
    """Top studio bar housing engine flavor, flag pills, timeout, preset picker, and actions."""

    def __init__(
        self,
        parent: tk.Widget,
        default_flavor: EngineFlavor = EngineFlavor.REGEX,
        default_timeout_ms: int = 500,
        on_settings_change: Optional[Callable[[], None]] = None,
        on_preset_selected: Optional[Callable[[str], None]] = None,
        on_save_pattern: Optional[Callable[[], None]] = None,
        on_load_file: Optional[Callable[[], None]] = None,
        on_export_csv: Optional[Callable[[], None]] = None,
        on_export_json: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(
            parent,
            bg=PALETTE["bg_surface"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=12,
            pady=8,
        )
        self._on_settings_change = on_settings_change
        self._on_preset_selected = on_preset_selected
        self._preset_map: dict[str, str] = {}

        # Left group: Brand badge + Engine Flavor + Flag Pills + Timeout
        left = tk.Frame(self, bg=PALETTE["bg_surface"])
        left.pack(side=tk.LEFT, fill=tk.X, expand=False)

        tk.Label(
            left,
            text="/.*$/",
            bg=PALETTE["bg_canvas"],
            fg=PALETTE["gold"],
            font=FONTS["mono_bold"],
            padx=8,
            pady=3,
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
        ).pack(side=tk.LEFT, padx=(0, 10))

        tk.Label(
            left,
            text="Engine:",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["text_muted"],
            font=FONTS["ui_small_bold"],
        ).pack(side=tk.LEFT, padx=(0, 4))

        self._flavor_var = tk.StringVar(value=FLAVOR_TO_LABEL[default_flavor])
        self._flavor_combo = ttk.Combobox(
            left,
            textvariable=self._flavor_var,
            values=list(FLAVOR_LABELS.keys()),
            state="readonly",
            width=22,
        )
        self._flavor_combo.pack(side=tk.LEFT, padx=(0, 10))
        self._flavor_combo.bind("<<ComboboxSelected>>", lambda _e: self._emit_change())

        tk.Label(
            left,
            text="Flags:",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["text_muted"],
            font=FONTS["ui_small_bold"],
        ).pack(side=tk.LEFT, padx=(0, 4))

        self._flag_vars: dict[str, tk.BooleanVar] = {
            "i": tk.BooleanVar(value=False),
            "m": tk.BooleanVar(value=True),
            "s": tk.BooleanVar(value=False),
            "x": tk.BooleanVar(value=False),
        }
        self._flag_buttons: dict[str, tk.Button] = {}
        flag_tooltips = {
            "i": "Ignore Case (i)",
            "m": "Multiline ^/$ (m)",
            "s": "DotAll . matches newline (s)",
            "x": "Verbose whitespace/comments (x)",
        }
        for key in ("i", "m", "s", "x"):
            btn = tk.Button(
                left,
                text=key,
                width=2,
                font=FONTS["mono_bold"],
                relief=tk.FLAT,
                bd=0,
                cursor="hand2",
                command=lambda k=key: self._toggle_flag(k),
            )
            btn.pack(side=tk.LEFT, padx=2)
            self._flag_buttons[key] = btn
            self._update_pill_style(key)
            btn.bind("<Enter>", lambda _e, tip=flag_tooltips[key]: self._set_hover_hint(tip))

        tk.Label(
            left,
            text="Timeout (ms):",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["text_muted"],
            font=FONTS["ui_small_bold"],
        ).pack(side=tk.LEFT, padx=(10, 4))

        self._timeout_var = tk.StringVar(value=str(default_timeout_ms))
        self._timeout_entry = ttk.Entry(left, textvariable=self._timeout_var, width=6)
        self._timeout_entry.pack(side=tk.LEFT)
        self._timeout_entry.bind("<FocusOut>", lambda _e: self._emit_change())
        self._timeout_entry.bind("<Return>", lambda _e: self._emit_change())

        # Right group: Cookbook Preset Picker + Save + Load + CSV + JSON
        right = tk.Frame(self, bg=PALETTE["bg_surface"])
        right.pack(side=tk.RIGHT, fill=tk.X)

        self._preset_var = tk.StringVar(value="📚 Cookbook Preset")
        self._preset_combo = ttk.Combobox(
            right,
            textvariable=self._preset_var,
            state="readonly",
            width=26,
        )
        self._preset_combo.pack(side=tk.LEFT, padx=(0, 8))
        self._preset_combo.bind("<<ComboboxSelected>>", self._handle_preset_pick)

        ttk.Button(
            right,
            text="💾 Save Pattern",
            style="Aqua.TButton",
            command=on_save_pattern,
        ).pack(side=tk.LEFT, padx=3)

        ttk.Button(
            right,
            text="📂 Load Text File...",
            command=on_load_file,
        ).pack(side=tk.LEFT, padx=3)

        ttk.Button(
            right,
            text="📄 Matches CSV",
            command=on_export_csv,
        ).pack(side=tk.LEFT, padx=3)

        ttk.Button(
            right,
            text="🧾 Audit JSON",
            style="Accent.TButton",
            command=on_export_json,
        ).pack(side=tk.LEFT, padx=(3, 0))

    def _set_hover_hint(self, _text: str) -> None:
        return

    def _toggle_flag(self, key: str) -> None:
        self._flag_vars[key].set(not self._flag_vars[key].get())
        self._update_pill_style(key)
        self._emit_change()

    def _update_pill_style(self, key: str) -> None:
        active = self._flag_vars[key].get()
        btn = self._flag_buttons[key]
        if active:
            btn.configure(
                bg=PALETTE["gold"],
                fg=PALETTE["text_dark"],
                activebackground=PALETTE["gold_hover"],
                activeforeground=PALETTE["text_dark"],
            )
        else:
            btn.configure(
                bg=PALETTE["bg_canvas"],
                fg=PALETTE["text_muted"],
                activebackground=PALETTE["border"],
                activeforeground=PALETTE["text_primary"],
            )

    def _emit_change(self) -> None:
        if self._on_settings_change:
            self._on_settings_change()

    def _handle_preset_pick(self, _event: tk.Event) -> None:
        label = self._preset_var.get()
        pid = self._preset_map.get(label)
        if pid and self._on_preset_selected:
            self._on_preset_selected(pid)

    def set_presets(self, patterns: list[SavedPattern]) -> None:
        """Populate the quick cookbook preset dropdown."""
        self._preset_map.clear()
        labels: list[str] = []
        for p in patterns:
            prefix = "📚 " if p.builtin else "⭐ "
            label = f"{prefix}{p.name}"
            self._preset_map[label] = p.pattern_id
            labels.append(label)
        self._preset_combo["values"] = labels

    def get_flavor(self) -> EngineFlavor:
        return FLAVOR_LABELS.get(self._flavor_var.get(), EngineFlavor.REGEX)

    def set_flavor(self, flavor: EngineFlavor) -> None:
        self._flavor_var.set(FLAVOR_TO_LABEL[flavor])

    def get_flags(self) -> RegexFlags:
        return RegexFlags(
            ignore_case=self._flag_vars["i"].get(),
            multiline=self._flag_vars["m"].get(),
            dotall=self._flag_vars["s"].get(),
            verbose=self._flag_vars["x"].get(),
        )

    def set_flags(self, flags: RegexFlags) -> None:
        self._flag_vars["i"].set(flags.ignore_case)
        self._flag_vars["m"].set(flags.multiline)
        self._flag_vars["s"].set(flags.dotall)
        self._flag_vars["x"].set(flags.verbose)
        for key in ("i", "m", "s", "x"):
            self._update_pill_style(key)

    def get_timeout_ms(self) -> int:
        raw = self._timeout_var.get().strip()
        try:
            val = int(raw)
            return max(50, min(10000, val))
        except ValueError:
            self._timeout_var.set("500")
            return 500
