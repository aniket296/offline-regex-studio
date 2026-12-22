"""Main Tkinter application shell for Offline Regular Expression Testing Studio."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from src.core.pattern_library import PatternLibrary
from src.gui.components.kpi_strip import KpiStrip
from src.gui.components.toolbar import StudioToolbar
from src.gui.styles import FONTS, PALETTE, apply_studio_theme
from src.utils.config import get_resource_path, load_config
from src.utils.logger import get_logger


class OfflineRegexStudioApp:
    """High-DPI native Windows desktop workbench for regular expression testing."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.config = load_config()
        self.logger = get_logger("gui")
        self.pattern_library = PatternLibrary()

        self.root.title("Offline Regular Expression Testing Studio")
        self.root.geometry("1420x860")
        self.root.minsize(1100, 680)

        self._apply_window_icon()
        self.style = apply_studio_theme(self.root)
        self._build_shell()

    def _apply_window_icon(self) -> None:
        icon_path = get_resource_path("assets/app_icon.ico")
        if icon_path.exists():
            try:
                self.root.iconbitmap(str(icon_path))
            except tk.TclError:
                pass

    def _build_shell(self) -> None:
        container = tk.Frame(self.root, bg=PALETTE["bg_canvas"], padx=12, pady=10)
        container.pack(fill=tk.BOTH, expand=True)

        self.toolbar = StudioToolbar(
            container,
            default_flavor=self.config.default_engine_flavor,
            default_timeout_ms=self.config.eval_timeout_ms,
        )
        self.toolbar.pack(fill=tk.X, pady=(0, 10))
        self.toolbar.set_presets(self.pattern_library.list_all())

        self.kpi_strip = KpiStrip(container)
        self.kpi_strip.pack(fill=tk.X, pady=(0, 10))

        self.workspace_pane = ttk.PanedWindow(container, orient=tk.HORIZONTAL)
        self.workspace_pane.pack(fill=tk.BOTH, expand=True)

        # Status bar
        status_bar = tk.Frame(
            self.root,
            bg=PALETTE["bg_surface"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=12,
            pady=4,
        )
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)

        self._status_var = tk.StringVar(value="100% Offline Studio Ready | Air-Gapped Local Evaluation")
        tk.Label(
            status_bar,
            textvariable=self._status_var,
            bg=PALETTE["bg_surface"],
            fg=PALETTE["text_muted"],
            font=FONTS["ui_small"],
            anchor="w",
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)

    def set_status(self, message: str) -> None:
        self._status_var.set(message)
