"""Deep Charcoal-Plum & Electric Gold-Aqua theme and ttk styling for Offline Regex Studio."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk


# Bespoke Studio Palette
PALETTE = {
    "bg_canvas": "#121017",        # Deep Charcoal-Plum Canvas
    "bg_surface": "#1C1824",       # Elevated Panel / Card Surface
    "bg_surface_alt": "#241F2E",   # Secondary Input / Hover Surface
    "border": "#312B3F",           # Structural Border / Divider
    "gold": "#FACC15",             # Primary Brand Accent / Active Matches
    "gold_hover": "#EAB308",       # Gold hover state
    "aqua": "#2DD4BF",             # Secondary Accent / Capture Groups & Railroad
    "emerald": "#34D399",          # Passing Unit Tests / Low ReDoS Risk
    "amber": "#F97316",            # Moderate ReDoS Risk / Warning Badge
    "rose": "#FB7185",             # Syntax Error / Timeout / High ReDoS Risk
    "text_primary": "#F8FAFC",     # Primary Text
    "text_muted": "#94A3B8",       # Muted Text
    "text_dark": "#121017",        # Dark text on bright accent badges
    # Match & Capture Group Highlight Tints (high contrast on #1C1824)
    "hl_match_even": "#4A3D14",    # Warm Electric Gold tint
    "hl_match_odd": "#4A2E14",     # Soft Amber tint
    "hl_group_1": "#134E4A",       # Vivid Aqua tint
    "hl_group_2": "#3B1D5E",       # Deep Plum-Violet tint
    "hl_group_3": "#14532D",       # Emerald tint
    "hl_selected": "#6B5210",      # Focused match selection highlight
}

FONTS = {
    "ui": ("Segoe UI", 10),
    "ui_bold": ("Segoe UI", 10, "bold"),
    "ui_small": ("Segoe UI", 9),
    "ui_small_bold": ("Segoe UI", 9, "bold"),
    "title": ("Segoe UI", 12, "bold"),
    "kpi_value": ("Segoe UI", 16, "bold"),
    "kpi_label": ("Segoe UI", 8, "bold"),
    "mono": ("Consolas", 11),
    "mono_bold": ("Consolas", 11, "bold"),
    "mono_pattern": ("Consolas", 12, "bold"),
    "mono_small": ("Consolas", 10),
}


def apply_studio_theme(root: tk.Tk) -> ttk.Style:
    """Apply the Deep Charcoal-Plum & Electric Gold-Aqua ttk theme to `root`."""
    style = ttk.Style(root)
    style.theme_use("clam")

    p = PALETTE
    root.configure(bg=p["bg_canvas"])
    root.option_add("*TCombobox*Listbox.background", p["bg_surface"])
    root.option_add("*TCombobox*Listbox.foreground", p["text_primary"])
    root.option_add("*TCombobox*Listbox.selectBackground", p["border"])
    root.option_add("*TCombobox*Listbox.selectForeground", p["gold"])

    # Base Frames & Labels
    style.configure("TFrame", background=p["bg_canvas"])
    style.configure("Surface.TFrame", background=p["bg_surface"])
    style.configure(
        "Card.TFrame",
        background=p["bg_surface"],
        relief="solid",
        borderwidth=1,
        bordercolor=p["border"],
    )
    style.configure("TLabel", background=p["bg_canvas"], foreground=p["text_primary"], font=FONTS["ui"])
    style.configure("Surface.TLabel", background=p["bg_surface"], foreground=p["text_primary"], font=FONTS["ui"])
    style.configure("Muted.TLabel", background=p["bg_canvas"], foreground=p["text_muted"], font=FONTS["ui_small"])
    style.configure("SurfaceMuted.TLabel", background=p["bg_surface"], foreground=p["text_muted"], font=FONTS["ui_small"])
    style.configure("SectionTitle.TLabel", background=p["bg_surface"], foreground=p["gold"], font=FONTS["ui_bold"])

    # Buttons
    style.configure(
        "TButton",
        background=p["bg_surface_alt"],
        foreground=p["text_primary"],
        bordercolor=p["border"],
        darkcolor=p["border"],
        lightcolor=p["border"],
        padding=(10, 5),
        font=FONTS["ui_small_bold"],
        relief="flat",
    )
    style.map(
        "TButton",
        background=[("active", p["border"]), ("pressed", p["bg_canvas"]), ("disabled", p["bg_surface"])],
        foreground=[("disabled", p["text_muted"])],
    )

    style.configure(
        "Accent.TButton",
        background=p["gold"],
        foreground=p["text_dark"],
        bordercolor=p["gold"],
        padding=(11, 5),
        font=FONTS["ui_small_bold"],
    )
    style.map(
        "Accent.TButton",
        background=[("active", p["gold_hover"]), ("pressed", "#CA8A04")],
        foreground=[("active", p["text_dark"])],
    )

    style.configure(
        "Aqua.TButton",
        background="#164E54",
        foreground=p["aqua"],
        bordercolor=p["aqua"],
        padding=(10, 5),
        font=FONTS["ui_small_bold"],
    )
    style.map(
        "Aqua.TButton",
        background=[("active", "#1E666E")],
        foreground=[("active", p["text_primary"])],
    )

    style.configure(
        "Danger.TButton",
        background="#4C1D2B",
        foreground=p["rose"],
        bordercolor=p["rose"],
        padding=(10, 5),
        font=FONTS["ui_small_bold"],
    )
    style.map(
        "Danger.TButton",
        background=[("active", "#6B2238")],
        foreground=[("active", p["text_primary"])],
    )

    # Entry & Combobox
    style.configure(
        "TEntry",
        fieldbackground=p["bg_surface_alt"],
        foreground=p["text_primary"],
        insertcolor=p["gold"],
        bordercolor=p["border"],
        lightcolor=p["border"],
        darkcolor=p["border"],
        padding=(6, 4),
        font=FONTS["ui"],
    )
    style.map("TEntry", bordercolor=[("focus", p["gold"])])

    style.configure(
        "Pattern.TEntry",
        fieldbackground=p["bg_canvas"],
        foreground=p["gold"],
        insertcolor=p["gold"],
        bordercolor=p["border"],
        padding=(6, 5),
        font=FONTS["mono_pattern"],
    )
    style.map("Pattern.TEntry", bordercolor=[("focus", p["gold"])])

    style.configure(
        "TCombobox",
        fieldbackground=p["bg_surface_alt"],
        background=p["bg_surface_alt"],
        foreground=p["text_primary"],
        arrowcolor=p["aqua"],
        bordercolor=p["border"],
        padding=(6, 4),
        font=FONTS["ui_small"],
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", p["bg_surface_alt"])],
        foreground=[("readonly", p["text_primary"])],
        bordercolor=[("focus", p["aqua"])],
    )

    # Notebook
    style.configure(
        "TNotebook",
        background=p["bg_canvas"],
        borderwidth=0,
        tabmargins=(2, 4, 2, 0),
    )
    style.configure(
        "TNotebook.Tab",
        background=p["bg_surface"],
        foreground=p["text_muted"],
        bordercolor=p["border"],
        padding=(12, 7),
        font=FONTS["ui_small_bold"],
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", p["bg_surface_alt"]), ("active", p["border"])],
        foreground=[("selected", p["gold"]), ("active", p["text_primary"])],
    )

    # Treeview
    style.configure(
        "Treeview",
        background=p["bg_surface"],
        fieldbackground=p["bg_surface"],
        foreground=p["text_primary"],
        bordercolor=p["border"],
        rowheight=26,
        font=FONTS["ui_small"],
    )
    style.configure(
        "Treeview.Heading",
        background=p["bg_surface_alt"],
        foreground=p["aqua"],
        bordercolor=p["border"],
        relief="flat",
        padding=(6, 5),
        font=FONTS["ui_small_bold"],
    )
    style.map(
        "Treeview",
        background=[("selected", p["border"])],
        foreground=[("selected", p["gold"])],
    )
    style.map("Treeview.Heading", background=[("active", p["border"])])

    # PanedWindow & Scrollbar
    style.configure("TPanedwindow", background=p["bg_canvas"])
    style.configure("Sash", sashthickness=6, gripcount=0, background=p["border"])
    style.configure(
        "Vertical.TScrollbar",
        background=p["bg_surface_alt"],
        troughcolor=p["bg_canvas"],
        bordercolor=p["bg_canvas"],
        arrowcolor=p["text_muted"],
    )
    style.configure(
        "Horizontal.TScrollbar",
        background=p["bg_surface_alt"],
        troughcolor=p["bg_canvas"],
        bordercolor=p["bg_canvas"],
        arrowcolor=p["text_muted"],
    )

    return style
