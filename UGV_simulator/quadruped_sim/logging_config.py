from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


LOG_DIR = Path("logs")
PROGRAM_LOG = LOG_DIR / "program.log"
API_LOG = LOG_DIR / "api.log"
CLIENT_LOG = LOG_DIR / "client.log"


def setup_logging() -> None:
    LOG_DIR.mkdir(exist_ok=True)
    root = logging.getLogger()
    if getattr(root, "_quadruped_logging_ready", False):
        return
    root.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
    program_handler = RotatingFileHandler(PROGRAM_LOG, maxBytes=2_000_000, backupCount=5, encoding="utf-8")
    program_handler.setFormatter(formatter)
    root.addHandler(program_handler)
    for name, path in [("api", API_LOG), ("api_client", CLIENT_LOG), ("ros_bridge", CLIENT_LOG)]:
        logger = logging.getLogger(name)
        logger.setLevel(logging.INFO)
        handler = RotatingFileHandler(path, maxBytes=2_000_000, backupCount=5, encoding="utf-8")
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.propagate = True
    root._quadruped_logging_ready = True  # type: ignore[attr-defined]
