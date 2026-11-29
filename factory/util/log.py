"""Structured console + file logging."""
from __future__ import annotations

import logging
import sys
from pathlib import Path

from rich.logging import RichHandler

_LEVELS = {
    "trace": logging.DEBUG,
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "warn": logging.WARNING,
    "error": logging.ERROR,
}


def setup_logging(level: str, log_file: Path | None) -> logging.Logger:
    logger = logging.getLogger("factory")
    logger.setLevel(_LEVELS.get(level, logging.INFO))
    logger.handlers.clear()
    logger.propagate = False

    console = RichHandler(rich_tracebacks=True, markup=False, show_path=False)
    console.setLevel(logger.level)
    logger.addHandler(console)

    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)-7s %(name)s %(message)s")
        )
        fh.setLevel(logger.level)
        logger.addHandler(fh)

    return logger


def get_logger(name: str = "factory") -> logging.Logger:
    return logging.getLogger(name)


def _excepthook(exc_type, exc, tb):
    get_logger().error("unhandled", exc_info=(exc_type, exc, tb))


sys.excepthook = _excepthook
