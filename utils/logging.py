"""统一日志配置。"""

from __future__ import annotations

import logging
import sys
from typing import Optional

from utils.log_store import LogStore


class LogStoreHandler(logging.Handler):
    def __init__(self, log_store: LogStore):
        super().__init__()
        self.log_store = log_store

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.log_store.append(self.format(record), record.levelname, record.name)
        except Exception:
            pass


def configure_logging(level: int = logging.INFO, log_store: Optional[LogStore] = None) -> None:
    root = logging.getLogger()
    root.handlers.clear()
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(formatter)
    root.addHandler(stream_handler)
    if log_store is not None:
        log_handler = LogStoreHandler(log_store)
        log_handler.setFormatter(formatter)
        root.addHandler(log_handler)
    root.setLevel(level)
