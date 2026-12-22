<div align="center">

# `/.*$/` Offline Regular Expression Testing Studio

**An industry-grade, 100% offline Windows 10/11 desktop workbench for regular expression authoring, ReDoS safety analysis, railroad visualization, regression unit testing, and multi-language code generation.**

[![Windows 10/11](https://img.shields.io/badge/Platform-Windows%2010%2F11-1C1824?style=for-the-badge&logo=windows&logoColor=2DD4BF)](https://www.microsoft.com/windows)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-1C1824?style=for-the-badge&logo=python&logoColor=FACC15)](https://www.python.org/)
[![Dual Engine](https://img.shields.io/badge/Engine-re%20%26%20regex-1C1824?style=for-the-badge&logoColor=2DD4BF)](#key-features)
[![ReDoS Guard](https://img.shields.io/badge/ReDoS-Timeout%20%26%20Static%20Analyzer-1C1824?style=for-the-badge&logoColor=FB7185)](#redos-safety-architecture)
[![Air-Gapped](https://img.shields.io/badge/Network-100%25%20Air--Gapped-1C1824?style=for-the-badge&logoColor=34D399)](#why-this-exists)
[![License: MIT](https://img.shields.io/badge/License-MIT-1C1824?style=for-the-badge&logoColor=FACC15)](pyproject.toml)
[![Packaging](https://img.shields.io/badge/Packaging-PyInstaller%20%26%20Inno%20Setup-1C1824?style=for-the-badge&logoColor=2DD4BF)](#quickstart-guide)

</div>

---

## Why This Exists

Software engineers, QA automation testers, data engineers, and security analysts routinely write complex regular expressions to parse **confidential production logs, PII-laden CSVs, internal authentication tokens, and proprietary telemetry**. Pasting sensitive payloads into public browser-based regex testers violates enterprise security policies and leaks private data—while air-gapped environments have no internet access at all.

**Offline Regular Expression Testing Studio** brings the full ergonomics of a modern regex workbench directly to your Windows desktop with **zero network calls, zero telemetry, and zero cloud dependencies**. Styled in a bespoke **Deep Charcoal-Plum & Electric Gold-Aqua** High-DPI theme, it keeps your data strictly on localhost while protecting your workflow from catastrophic backtracking hangs.

---

## Key Features

- **Dual-Flavor Evaluation (`regex` + stdlib `re`) with Hard Timeout Guard:** Switch seamlessly between Python's third-party `regex` engine (supporting atomic groups `(?>...)`, possessive quantifiers `++`, Unicode properties `\p{...}`, and native C-level execution timeouts) and stdlib `re` under a configurable `timeout_ms` deadline and match cap.
- **Static Catastrophic Backtracking (ReDoS) Detector:** Inspects every pattern AST in real time to flag nested quantifiers (`(a+)+`, `(.*a){10}`), overlapping alternations inside repetitions (`(\w|\d)+`, `(foo|foobar)+`), adjacent unbounded wildcards (`.*.*`), and unanchored greedy prefixes (`.*needle$`) with **`LOW` / `MEDIUM` / `HIGH`** badges and concrete mitigation advice.
- **Live Multi-Color Capture Highlighting & Instant Substitution Lab:** Debounced (`120 ms`) background evaluation highlights alternating full matches and nested capture groups in distinct color bands as you type, paired with a live **Replace / Substitution** preview supporting `\1` and `\g<name>` backreferences.
- **Plain-English AST Explainer & Pure-Tkinter Railroad Diagram Canvas:** Tokenizes patterns (even incomplete patterns mid-edit) into a structured `RegexNode` AST for both an indented plain-English table and a scrollable horizontal **Railroad Flow Diagram** rendered natively on `tk.Canvas`.
- **Built-In Regex Unit-Test Suite & Streaming Local Batch File Scanner:** Attach `Must Match`, `Full Match`, and `Must Not Match` regression assertions directly to your active pattern, and stream-scan large local `.log`, `.csv`, or `.txt` files line-by-line with cooperative cancellation (`⏹ Cancel`) without freezing RAM.
- **5-Language Code Generator:** Produces copy-ready, properly escaped code snippets for **Python, JavaScript, Java, Go, and C#** (including substitution boilerplate when active).
- **Curated Offline Pattern Cookbook & Persistent User Vault:** Ships with 10 production presets (*Apache/Nginx Access Log, Email Address, Strict IPv4, ISO-8601 Timestamp, SemVer 2.0, UUID v4, JWT Token, HTTP/HTTPS URL, Windows File Path, and an Educational ReDoS Demo*) plus a persistent JSON user vault at `~/.offline_regex_studio/user_patterns.json`.
- **Forensic Match & Audit Exporters:** Export extracted matches with dynamic named capture-group columns to **UTF-8-SIG CSV** or export complete evaluation + ReDoS + unit-test results to **Regex Audit JSON**.

---

## ReDoS Safety Architecture

1. **Static AST Pre-Screening (`src/core/pattern_explainer.py`):** Before and during evaluation, the AST walker identifies exponential/quadratic backtracking structures and recommends atomic groups `(?>...)` or possessive quantifiers (`++`).
2. **Runtime Execution Guard (`src/core/regex_engine.py`):** Native `timeout` enforcement on `regex.finditer()` / `regex.subn()`, elapsed deadline checks on `re`, zero-length infinite-loop protection, and configurable `MAX_MATCHES_CAP` truncation.
3. **Non-Blocking UI Threading (`src/gui/app.py`):** All evaluations and batch file scans run in daemon worker threads with monotonic generation counters and thread-safe queue draining so the UI never freezes or applies stale results.

---

## Architecture & Directory Tree

```text
offline-regex-studio/
├── .env.example                 # Isolated default studio configuration
├── pyproject.toml               # Package metadata, dependencies & pytest config
├── requirements.txt             # Core runtime dependencies (regex, Pillow, python-dotenv)
├── run_local.bat                # One-click Windows local venv bootstrap & launcher
├── build_windows.spec           # PyInstaller standalone .exe specification
├── assets/
│   └── app_icon.ico             # Multi-resolution (16/32/48/256px) Charcoal-Plum icon
├── installer/
│   └── setup.iss                # Inno Setup 6 Windows Installer script
├── scripts/
│   ├── generate_icon.py         # Programmatic Pillow icon generator
│   ├── build_exe.bat            # Pytest + PyInstaller build pipeline
│   └── build_installer.bat      # Exe build + Inno Setup compiler with graceful fallback
├── src/
│   ├── main.py                  # Windows High-DPI entrypoint
│   ├── core/
│   │   ├── regex_engine.py      # Dual-flavor (regex / re) engine with timeout guard
│   │   ├── pattern_explainer.py # Pure-Python AST parser & static ReDoS analyzer
│   │   ├── code_generator.py    # Python, JavaScript, Java, Go, C# code emitter
│   │   ├── unit_test_runner.py  # Assertion runner & streaming batch file scanner
│   │   ├── pattern_library.py   # 10 built-in cookbook presets + persistent user vault
│   │   └── report_exporter.py   # Dynamic-column CSV & Audit JSON exporters
│   ├── gui/
│   │   ├── app.py               # Main studio workbench & debounced worker orchestration
│   │   ├── styles.py            # Deep Charcoal-Plum & Electric Gold-Aqua ttk theme
│   │   └── components/
│   │       ├── toolbar.py       # Engine selector, flag pills, timeout & export controls
│   │       ├── kpi_strip.py     # 5 live telemetry KPI cards
│   │       ├── editor_pane.py   # Pattern bar, multi-color highlighter & substitution lab
│   │       └── inspector_tabs.py# 5-tab Match Tree, Explainer/ReDoS, Railroad, Tests, CodeGen
│   ├── models/
│   │   └── regex_models.py      # Strongly-typed dataclass domain models & enums
│   └── utils/
│       ├── config.py            # .env loader, resource resolver & atomic JSON writes
│       └── logger.py            # Rotating file logger & GUI status queue handler
└── tests/
    ├── conftest.py
    ├── test_regex_engine.py
    ├── test_explainer_and_redos.py
    └── test_codegen_tests_and_exports.py
```

---

## Quickstart Guide

### Option 1: Windows Installer (`OfflineRegexStudio_Setup.exe`)
Download `OfflineRegexStudio_Setup.exe` from the repository's **GitHub Releases** page and run the wizard to install with optional Desktop & Start Menu shortcuts and standard Windows Control Panel uninstallation.

### Option 2: One-Click Local Source Launcher (`run_local.bat`)
Clone the repository and double-click `run_local.bat` (or run it from Command Prompt / PowerShell):
```bat
git clone https://github.com/aniket296/offline-regex-studio.git
cd offline-regex-studio
run_local.bat
```
`run_local.bat` automatically creates `.venv`, installs `requirements.txt`, generates `assets\app_icon.ico` if missing, and launches the studio.

### Option 3: Developer Terminal Setup
```powershell
git clone https://github.com/aniket296/offline-regex-studio.git
cd offline-regex-studio
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m src.main
```

### Option 4: Rebuilding the Standalone `.exe` & Windows Installer
```bat
:: Build standalone dist\OfflineRegexStudio.exe (runs pytest first)
scripts\build_exe.bat

:: Build both the standalone .exe and dist_installer\OfflineRegexStudio_Setup.exe (requires Inno Setup 6)
scripts\build_installer.bat
```

---

## Tech Stack & Testing

| Layer | Technology |
| :--- | :--- |
| **Language & Runtime** | Python 3.11+ (Windows 10/11 High-DPI) |
| **Desktop GUI** | Native `tkinter` / `ttk` (`clam` theme + custom `tk.Canvas` railroad renderer) |
| **Regex Engines** | `regex` (timeout, atomic groups, Unicode properties) & Python stdlib `re` |
| **Imaging & Config** | `Pillow` (multi-resolution `.ico`), `python-dotenv` |
| **Testing** | `pytest` (26 automated unit & integration tests) |
| **Distribution** | `PyInstaller` (single-file `.exe`) & `Inno Setup 6` (`OfflineRegexStudio_Setup.exe`) |

Run the full automated test suite anytime:
```powershell
pytest -v
```
