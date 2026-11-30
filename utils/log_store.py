"""线程安全的日志存储，供后台日志接口动态读取。"""

from __future__ import annotations

import threading
from collections import deque
from typing import Optional


class LogStore:
    def __init__(self, maxlen: int = 2000):
        self._items: deque[dict] = deque(maxlen=maxlen)
        self._lock = threading.Lock()
        self._index = 0

    def append(self, message: str, level: str = "INFO", source: str = "system") -> dict:
        item = {"index": self._index, "message": message, "level": level, "source": source}
        with self._lock:
            self._items.append(item)
            self._index += 1
        return item

    def tail(self, lines: int = 100) -> list[dict]:
        with self._lock:
            return list(self._items)[-lines:]

    def since(self, index: int) -> list[dict]:
        with self._lock:
            return [item for item in self._items if item["index"] > index]

    def latest_index(self) -> int:
        with self._lock:
            return self._index - 1 if self._items else -1
