"""Rotating file logger and thread-safe GUI status queue handler."""

from __future__ import annotations

import logging
import queue
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from src.utils.config import get_log_file_path, load_config


LOGGER_NAME = "offline_regex_studio"
STATUS_QUEUE: queue.Queue[str] = queue.Queue(maxsize=256)


class StatusQueueHandler(logging.Handler):
    """Thread-safe logging handler pushing formatted status messages for the GUI."""

    def __init__(self, target_queue: queue.Queue[str]) -> None:
        super().__init__(level=logging.INFO)
        self._queue = target_queue

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
            if self._queue.full():
                try:
                    self._queue.get_nowait()
                except queue.Empty:
                    pass
            self._queue.put_nowait(msg)
        except Exception:
            self.handleError(record)


def setup_logger(log_path: Optional[Path] = None) -> logging.Logger:
    """Configure and return the application rotating file & GUI queue logger."""
    logger = logging.getLogger(LOGGER_NAME)
    if logger.handlers:
        return logger

    cfg = load_config()
    level = getattr(logging, cfg.log_level, logging.INFO)
    logger.setLevel(level)
    logger.propagate = False

    resolved_path = log_path if log_path is not None else get_log_file_path()
    resolved_path.parent.mkdir(parents=True, exist_ok=True)

    file_formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler = RotatingFileHandler(
        resolved_path,
        maxBytes=1_048_576,  # 1 MB
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    queue_handler = StatusQueueHandler(STATUS_QUEUE)
    queue_handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(queue_handler)

    return logger


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """Return the root studio logger or a child logger."""
    base = setup_logger()
    return base.getChild(name) if name else base
