"""推送消息存储，供后台 API 查询和后续接入真实推送渠道。"""

from __future__ import annotations

import datetime as dt
import threading
from collections import deque


class PushStore:
    def __init__(self, maxlen: int = 200):
        self._items: deque[dict] = deque(maxlen=maxlen)
        self._lock = threading.Lock()

    def append(self, title: str, content: str, severity: str = "info") -> dict:
        item = {
            "id": f"PUSH-{dt.datetime.now().strftime('%Y%m%d%H%M%S')}-{len(self._items)}",
            "title": title,
            "content": content,
            "severity": severity,
            "created_at": dt.datetime.now().isoformat(),
        }
        with self._lock:
            self._items.append(item)
        return item

    def list(self, limit: int = 50) -> list[dict]:
        with self._lock:
            return list(self._items)[-limit:]
