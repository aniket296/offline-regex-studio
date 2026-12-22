"""Environment configuration and local studio data directory management."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from src.models.regex_models import EngineFlavor


# Load .env from project root if present without overriding explicit env vars
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
load_dotenv(_PROJECT_ROOT / ".env", override=False)


STUDIO_DIR_NAME = ".offline_regex_studio"


def get_resource_path(relative_path: str) -> Path:
    """Resolve bundled asset paths for both source execution and PyInstaller builds."""
    base_path = Path(getattr(sys, "_MEIPASS", _PROJECT_ROOT))
    return base_path / relative_path


def get_studio_dir(custom_dir: Path | None = None) -> Path:
    """Ensure and return the local studio data directory (~/.offline_regex_studio/).

    Falls back to a temporary directory if the user home directory is not writable.
    """
    studio_dir = custom_dir if custom_dir is not None else Path.home() / STUDIO_DIR_NAME
    try:
        studio_dir.mkdir(parents=True, exist_ok=True)
        return studio_dir
    except OSError:
        if custom_dir is not None:
            raise
        fallback_dir = Path(tempfile.gettempdir()) / STUDIO_DIR_NAME
        fallback_dir.mkdir(parents=True, exist_ok=True)
        return fallback_dir


def get_user_patterns_path(custom_dir: Path | None = None) -> Path:
    """Return path to the persistent user snippet vault JSON file."""
    return get_studio_dir(custom_dir) / "user_patterns.json"


def get_log_file_path(custom_dir: Path | None = None) -> Path:
    """Return path to the rotating application log file."""
    return get_studio_dir(custom_dir) / "app.log"


def atomic_write_json(target_path: Path, payload: Any) -> None:
    """Atomically write JSON data via temporary file and os.replace."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(target_path.parent),
        prefix=f".{target_path.name}.",
        suffix=".tmp",
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, target_path)
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


def _parse_int_env(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
        return max(minimum, min(maximum, value))
    except ValueError:
        return default


def _parse_flavor_env(name: str, default: EngineFlavor) -> EngineFlavor:
    raw = os.getenv(name, "").strip().lower()
    if raw == EngineFlavor.STDLIB_RE.value:
        return EngineFlavor.STDLIB_RE
    if raw == EngineFlavor.REGEX.value:
        return EngineFlavor.REGEX
    return default


@dataclass(frozen=True)
class AppConfig:
    """Typed runtime configuration loaded from environment defaults."""

    log_level: str = "INFO"
    default_engine_flavor: EngineFlavor = EngineFlavor.REGEX
    eval_timeout_ms: int = 500
    eval_debounce_ms: int = 120
    max_matches_cap: int = 5000


def load_config() -> AppConfig:
    """Read typed configuration settings from environment variables."""
    log_level = os.getenv("APP_LOG_LEVEL", "INFO").strip().upper() or "INFO"
    if log_level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        log_level = "INFO"

    return AppConfig(
        log_level=log_level,
        default_engine_flavor=_parse_flavor_env("DEFAULT_ENGINE_FLAVOR", EngineFlavor.REGEX),
        eval_timeout_ms=_parse_int_env("EVAL_TIMEOUT_MS", 500, minimum=50, maximum=10000),
        eval_debounce_ms=_parse_int_env("EVAL_DEBOUNCE_MS", 120, minimum=20, maximum=2000),
        max_matches_cap=_parse_int_env("MAX_MATCHES_CAP", 5000, minimum=100, maximum=100000),
    )


def get_default_engine_flavor() -> EngineFlavor:
    return load_config().default_engine_flavor


def get_eval_timeout_ms() -> int:
    return load_config().eval_timeout_ms


def get_eval_debounce_ms() -> int:
    return load_config().eval_debounce_ms


def get_max_matches_cap() -> int:
    return load_config().max_matches_cap
