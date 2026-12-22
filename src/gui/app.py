"""Main Tkinter application wiring the complete Offline Regular Expression Testing Studio."""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from src.core.pattern_explainer import analyze_redos_risk, parse_regex_ast
from src.core.pattern_library import PatternLibrary
from src.core.regex_engine import RegexEvaluationEngine
from src.core.report_exporter import export_audit_json, export_matches_csv
from src.core.unit_test_runner import run_unit_tests, scan_file_batch
from src.gui.components.editor_pane import EditorPane
from src.gui.components.inspector_tabs import InspectorTabs
from src.gui.components.kpi_strip import KpiStrip
from src.gui.components.toolbar import StudioToolbar
from src.gui.styles import FONTS, PALETTE, apply_studio_theme
from src.models.regex_models import (
    EngineFlavor,
    EvalResult,
    ReDoSReport,
    RegexFlags,
    RegexNode,
    SavedPattern,
    UnitTestCase,
    UnitTestResult,
)
from src.utils.config import get_resource_path, load_config
from src.utils.logger import STATUS_QUEUE, get_logger


class _SavePatternDialog(tk.Toplevel):
    """Modal dialog for saving the active regex pattern to the persistent user vault."""

    def __init__(self, parent: tk.Tk, default_name: str = "") -> None:
        super().__init__(parent)
        self.title("Save Pattern to Offline Vault")
        self.configure(bg=PALETTE["bg_surface"])
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.result: Optional[tuple[str, str, str]] = None

        body = tk.Frame(self, bg=PALETTE["bg_surface"], padx=16, pady=14)
        body.pack(fill=tk.BOTH, expand=True)

        tk.Label(body, text="Pattern Name:", bg=PALETTE["bg_surface"], fg=PALETTE["text_primary"], font=FONTS["ui_small_bold"]).grid(row=0, column=0, sticky="w", pady=(0, 4))
        self._name_var = tk.StringVar(value=default_name)
        name_entry = ttk.Entry(body, textvariable=self._name_var, width=38)
        name_entry.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        name_entry.focus_set()

        tk.Label(body, text="Category:", bg=PALETTE["bg_surface"], fg=PALETTE["text_primary"], font=FONTS["ui_small_bold"]).grid(row=2, column=0, sticky="w", pady=(0, 4))
        self._cat_var = tk.StringVar(value="Custom")
        ttk.Entry(body, textvariable=self._cat_var, width=38).grid(row=3, column=0, sticky="ew", pady=(0, 10))

        tk.Label(body, text="Description (optional):", bg=PALETTE["bg_surface"], fg=PALETTE["text_primary"], font=FONTS["ui_small_bold"]).grid(row=4, column=0, sticky="w", pady=(0, 4))
        self._desc_var = tk.StringVar(value="")
        ttk.Entry(body, textvariable=self._desc_var, width=38).grid(row=5, column=0, sticky="ew", pady=(0, 14))

        btns = tk.Frame(body, bg=PALETTE["bg_surface"])
        btns.grid(row=6, column=0, sticky="e")
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btns, text="Save Pattern", style="Accent.TButton", command=self._confirm).pack(side=tk.RIGHT)

        self.bind("<Return>", lambda _e: self._confirm())
        self.bind("<Escape>", lambda _e: self.destroy())

    def _confirm(self) -> None:
        name = self._name_var.get().strip()
        if not name:
            messagebox.showwarning("Missing Name", "Please enter a name for this pattern.", parent=self)
            return
        self.result = (name, self._cat_var.get().strip() or "Custom", self._desc_var.get().strip())
        self.destroy()


class OfflineRegexStudioApp:
    """High-DPI native Windows desktop workbench for regular expression testing."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.config = load_config()
        self.logger = get_logger("gui")
        self.engine = RegexEvaluationEngine()
        self.pattern_library = PatternLibrary()

        self._debounce_job: Optional[str] = None
        self._eval_gen: int = 0
        self._eval_lock = threading.Lock()
        self._result_queue: queue.Queue[tuple] = queue.Queue()
        self._batch_cancel_event: Optional[threading.Event] = None

        self._last_eval: Optional[EvalResult] = None
        self._last_redos: ReDoSReport = ReDoSReport()
        self._last_unit_results: list[UnitTestResult] = []
        self._active_preset: SavedPattern = self.pattern_library.get_default_preset()

        self.root.title("Offline Regular Expression Testing Studio")
        self.root.geometry("1440x880")
        self.root.minsize(1120, 700)

        self._apply_window_icon()
        self.style = apply_studio_theme(self.root)
        self._build_layout()
        self._load_preset_into_studio(self._active_preset)
        self._poll_status_queue()
        self.logger.info("Offline Regex Studio initialized (100% air-gapped local engine).")

    def _apply_window_icon(self) -> None:
        icon_path = get_resource_path("assets/app_icon.ico")
        if icon_path.exists():
            try:
                self.root.iconbitmap(str(icon_path))
            except tk.TclError:
                pass

    def _build_layout(self) -> None:
        container = tk.Frame(self.root, bg=PALETTE["bg_canvas"], padx=12, pady=10)
        container.pack(fill=tk.BOTH, expand=True)

        self.toolbar = StudioToolbar(
            container,
            default_flavor=self.config.default_engine_flavor,
            default_timeout_ms=self.config.eval_timeout_ms,
            on_settings_change=self.schedule_evaluation,
            on_preset_selected=self._on_preset_selected,
            on_save_pattern=self._on_save_pattern,
            on_load_file=self._on_load_text_file,
            on_export_csv=self._on_export_csv,
            on_export_json=self._on_export_json,
        )
        self.toolbar.pack(fill=tk.X, pady=(0, 10))
        self.toolbar.set_presets(self.pattern_library.list_all())

        self.kpi_strip = KpiStrip(container)
        self.kpi_strip.pack(fill=tk.X, pady=(0, 10))

        self.workspace_pane = ttk.PanedWindow(container, orient=tk.HORIZONTAL)
        self.workspace_pane.pack(fill=tk.BOTH, expand=True)

        self.editor_pane = EditorPane(
            self.workspace_pane,
            on_input_change=self.schedule_evaluation,
            on_load_sample=self._reload_active_sample,
            on_copy_feedback=self.set_status,
        )
        self.inspector_tabs = InspectorTabs(
            self.workspace_pane,
            on_span_selected=self.editor_pane.focus_span,
            on_run_unit_tests=self._on_run_unit_tests,
            on_scan_batch_file=self._on_scan_batch_file,
            on_cancel_batch_scan=self._on_cancel_batch_scan,
            on_load_cookbook_pattern=self._on_preset_selected,
            on_delete_user_pattern=self._on_delete_user_pattern,
            on_cookbook_search=self.pattern_library.search,
            on_status_feedback=self.set_status,
        )

        self.workspace_pane.add(self.editor_pane, weight=5)
        self.workspace_pane.add(self.inspector_tabs, weight=5)
        self.inspector_tabs.set_cookbook_patterns(self.pattern_library.list_all())

        # Bottom Status Bar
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

        tk.Label(
            status_bar,
            text="OFFLINE MODE • NO NETWORK TELEMETRY",
            bg=PALETTE["bg_surface"],
            fg=PALETTE["emerald"],
            font=FONTS["kpi_label"],
        ).pack(side=tk.RIGHT)

    def set_status(self, message: str) -> None:
        self._status_var.set(message)

    def _poll_status_queue(self) -> None:
        # Drain thread-safe background evaluation & batch results on the main Tk thread
        try:
            while True:
                item = self._result_queue.get_nowait()
                kind = item[0]
                if kind == "eval":
                    _, gen, eval_res, ast_nodes, redos_rep, unit_res, replacement = item
                    self._apply_background_results(
                        gen, eval_res, ast_nodes, redos_rep, unit_res, replacement
                    )
                elif kind == "batch":
                    _, lines, stats, file_name = item
                    self.inspector_tabs.set_batch_scanning(False)
                    self.inspector_tabs.set_batch_results(lines, stats)
                    self.set_status(
                        f"Batch scan finished: {stats['matching_lines']:,} matching line(s) in {file_name}."
                    )
        except queue.Empty:
            pass

        try:
            while True:
                msg = STATUS_QUEUE.get_nowait()
                self._status_var.set(msg)
        except queue.Empty:
            pass
        if self.root.winfo_exists():
            self.root.after(40, self._poll_status_queue)

    # ------------------------------------------------------------------
    # Debounced Background Evaluation
    # ------------------------------------------------------------------
    def schedule_evaluation(self) -> None:
        """Debounce user typing (`EVAL_DEBOUNCE_MS`) before dispatching background evaluation."""
        if self._debounce_job is not None:
            try:
                self.root.after_cancel(self._debounce_job)
            except tk.TclError:
                pass
        self._debounce_job = self.root.after(self.config.eval_debounce_ms, self._start_evaluation)

    def _start_evaluation(self) -> None:
        self._debounce_job = None
        pattern = self.editor_pane.get_pattern()
        text = self.editor_pane.get_test_text()
        replacement = self.editor_pane.get_replacement()
        flags = self.toolbar.get_flags()
        flavor = self.toolbar.get_flavor()
        timeout_ms = self.toolbar.get_timeout_ms()
        max_matches = self.config.max_matches_cap
        unit_cases = self.inspector_tabs.get_unit_tests()

        with self._eval_lock:
            self._eval_gen += 1
            gen = self._eval_gen

        def worker() -> None:
            eval_res = self.engine.evaluate(
                pattern=pattern,
                text=text,
                flags=flags,
                flavor=flavor,
                replacement=replacement if replacement != "" else None,
                timeout_ms=timeout_ms,
                max_matches=max_matches,
            )
            ast_nodes = parse_regex_ast(pattern)
            redos_rep = analyze_redos_risk(pattern)
            unit_res = (
                run_unit_tests(pattern, flags, unit_cases, flavor=flavor, timeout_ms=min(timeout_ms, 400))
                if unit_cases
                else []
            )

            self._result_queue.put(
                ("eval", gen, eval_res, ast_nodes, redos_rep, unit_res, replacement)
            )

        threading.Thread(target=worker, daemon=True, name=f"regex-eval-{gen}").start()

    def _apply_background_results(
        self,
        gen: int,
        eval_res: EvalResult,
        ast_nodes: list[RegexNode],
        redos_rep: ReDoSReport,
        unit_res: list[UnitTestResult],
        replacement: str,
    ) -> None:
        with self._eval_lock:
            if gen != self._eval_gen:
                return  # Discard stale in-flight evaluation

        self._last_eval = eval_res
        self._last_redos = redos_rep
        self._last_unit_results = unit_res

        self.kpi_strip.update_eval(eval_res)
        self.kpi_strip.update_redos(redos_rep)
        self.kpi_strip.update_unit_tests(unit_res)

        self.editor_pane.apply_eval_result(eval_res)
        self.inspector_tabs.update_matches(eval_res)
        self.inspector_tabs.update_explainer_and_redos(ast_nodes, redos_rep)
        self.inspector_tabs.update_codegen(eval_res.pattern, eval_res.flags, replacement)
        if unit_res or self.inspector_tabs.get_unit_tests():
            self.inspector_tabs.set_unit_test_results(unit_res)

        if eval_res.timed_out:
            self.set_status(f"TIMEOUT: Pattern exceeded {self.toolbar.get_timeout_ms()} ms safety guard.")
        elif eval_res.error_message:
            self.set_status(eval_res.error_message)
        else:
            self.set_status(
                f"Evaluated {eval_res.match_count:,} match(es) in {eval_res.eval_time_ms:.2f} ms "
                f"| ReDoS Risk: {redos_rep.risk_level.value}"
            )

    # ------------------------------------------------------------------
    # Cookbook & User Vault Actions
    # ------------------------------------------------------------------
    def _load_preset_into_studio(self, preset: SavedPattern) -> None:
        self._active_preset = preset
        self.toolbar.set_flags(RegexFlags.from_flag_string(preset.flags))
        self.editor_pane.set_pattern(preset.pattern)
        self.editor_pane.set_test_text(preset.sample_text)
        self.editor_pane.set_replacement(preset.replacement)
        self._start_evaluation()
        self.set_status(f"Loaded preset: {preset.name} ({preset.category})")

    def _on_preset_selected(self, pattern_id: str) -> None:
        preset = self.pattern_library.get_by_id(pattern_id)
        if preset is not None:
            self._load_preset_into_studio(preset)

    def _reload_active_sample(self) -> None:
        self.editor_pane.set_test_text(self._active_preset.sample_text)
        self.schedule_evaluation()
        self.set_status(f"Reloaded sample text for '{self._active_preset.name}'.")

    def _on_save_pattern(self) -> None:
        pattern = self.editor_pane.get_pattern()
        if not pattern.strip():
            messagebox.showwarning("Empty Pattern", "Enter a regular expression before saving.", parent=self.root)
            return

        dlg = _SavePatternDialog(self.root, default_name="My Regex Pattern")
        self.root.wait_window(dlg)
        if dlg.result is None:
            return

        name, category, desc = dlg.result
        saved = self.pattern_library.save_user_pattern(
            name=name,
            pattern=pattern,
            category=category,
            flags=self.toolbar.get_flags().to_flag_string(),
            description=desc,
            sample_text=self.editor_pane.get_test_text(),
            replacement=self.editor_pane.get_replacement(),
        )
        all_patterns = self.pattern_library.list_all()
        self.toolbar.set_presets(all_patterns)
        self.inspector_tabs.set_cookbook_patterns(all_patterns)
        self.logger.info("Saved pattern '%s' to local vault.", saved.name)

    def _on_delete_user_pattern(self, pattern_id: str) -> None:
        if self.pattern_library.delete_user_pattern(pattern_id):
            all_patterns = self.pattern_library.list_all()
            self.toolbar.set_presets(all_patterns)
            self.inspector_tabs.set_cookbook_patterns(all_patterns)
            self.logger.info("Deleted user pattern '%s' from local vault.", pattern_id)

    # ------------------------------------------------------------------
    # Unit Tests & Local File / Batch Scanner
    # ------------------------------------------------------------------
    def _on_run_unit_tests(self, test_cases: list[UnitTestCase]) -> None:
        pattern = self.editor_pane.get_pattern()
        flags = self.toolbar.get_flags()
        flavor = self.toolbar.get_flavor()
        timeout_ms = min(self.toolbar.get_timeout_ms(), 400)

        results = run_unit_tests(pattern, flags, test_cases, flavor=flavor, timeout_ms=timeout_ms)
        self._last_unit_results = results
        self.inspector_tabs.set_unit_test_results(results)
        self.kpi_strip.update_unit_tests(results)

    def _on_load_text_file(self) -> None:
        file_path = filedialog.askopenfilename(
            parent=self.root,
            title="Load Local Text / Log File into Editor",
            filetypes=[
                ("Text & Log Files", "*.txt *.log *.csv *.json *.xml *.md"),
                ("All Files", "*.*"),
            ],
        )
        if not file_path:
            return
        try:
            content = Path(file_path).read_text(encoding="utf-8", errors="replace")
            if len(content) > 500_000:
                content = content[:500_000]
                self.set_status("Loaded first 500 KB into editor (use Batch File Scanner for larger files).")
            else:
                self.set_status(f"Loaded {Path(file_path).name} ({len(content):,} chars).")
            self.editor_pane.set_test_text(content)
            self.schedule_evaluation()
        except OSError as exc:
            messagebox.showerror("File Load Error", f"Could not read file:\n{exc}", parent=self.root)

    def _on_scan_batch_file(self) -> None:
        pattern = self.editor_pane.get_pattern()
        if not pattern:
            messagebox.showwarning("Empty Pattern", "Enter a regular expression before scanning a file.", parent=self.root)
            return

        file_path = filedialog.askopenfilename(
            parent=self.root,
            title="Select Local File to Stream-Scan",
            filetypes=[
                ("Log / CSV / Text Files", "*.log *.csv *.txt *.tsv *.json"),
                ("All Files", "*.*"),
            ],
        )
        if not file_path:
            return

        flags = self.toolbar.get_flags()
        flavor = self.toolbar.get_flavor()
        cancel_ev = threading.Event()
        self._batch_cancel_event = cancel_ev
        self.inspector_tabs.set_batch_scanning(True, f"Scanning {Path(file_path).name}...")

        def batch_worker() -> None:
            lines, stats = scan_file_batch(
                file_path=file_path,
                pattern=pattern,
                flags=flags,
                flavor=flavor,
                max_matching_lines=2000,
                cancel_event=cancel_ev,
            )

            self._result_queue.put(("batch", lines, stats, Path(file_path).name))

        threading.Thread(target=batch_worker, daemon=True, name="regex-batch-scan").start()

    def _on_cancel_batch_scan(self) -> None:
        if self._batch_cancel_event is not None:
            self._batch_cancel_event.set()
            self.set_status("Cancelling batch file scan...")

    # ------------------------------------------------------------------
    # Forensic Exporters (CSV & JSON)
    # ------------------------------------------------------------------
    def _on_export_csv(self) -> None:
        if self._last_eval is None or not self._last_eval.is_valid:
            messagebox.showwarning("Nothing to Export", "Evaluate a valid regex pattern first.", parent=self.root)
            return

        out_path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export Extracted Matches to CSV",
            defaultextension=".csv",
            initialfile="regex_matches.csv",
            filetypes=[("CSV Spreadsheet", "*.csv")],
        )
        if not out_path:
            return
        try:
            export_matches_csv(self._last_eval, out_path)
            self.logger.info("Exported %d match(es) to %s", self._last_eval.match_count, out_path)
            messagebox.showinfo("Export Complete", f"Saved matches CSV to:\n{out_path}", parent=self.root)
        except OSError as exc:
            messagebox.showerror("Export Error", f"Failed to export CSV:\n{exc}", parent=self.root)

    def _on_export_json(self) -> None:
        if self._last_eval is None:
            messagebox.showwarning("Nothing to Export", "Evaluate a regex pattern first.", parent=self.root)
            return

        out_path = filedialog.asksaveasfilename(
            parent=self.root,
            title="Export Regex Audit Report to JSON",
            defaultextension=".json",
            initialfile="regex_audit_report.json",
            filetypes=[("JSON Report", "*.json")],
        )
        if not out_path:
            return
        try:
            export_audit_json(self._last_eval, self._last_redos, self._last_unit_results, out_path)
            self.logger.info("Exported Regex Audit JSON to %s", out_path)
            messagebox.showinfo("Export Complete", f"Saved Regex Audit JSON to:\n{out_path}", parent=self.root)
        except OSError as exc:
            messagebox.showerror("Export Error", f"Failed to export JSON:\n{exc}", parent=self.root)
