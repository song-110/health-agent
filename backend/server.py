"""零依赖 HTTP 后台服务。

提供 CSV 回访、风险事件、推送消息、动态日志和 SSE 日志流接口。
"""

from __future__ import annotations

import json
import mimetypes
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from backend.push_store import PushStore
from backend.scheduler import AnalysisScheduler
from backend.state import BackendState
from utils.log_store import LogStore
from utils.serialization import to_dict

WEB_ROOT = Path(__file__).resolve().parents[1] / "web"


class HealthBackendHandler(BaseHTTPRequestHandler):
    state: BackendState
    push_store: PushStore
    log_store: LogStore
    scheduler: AnalysisScheduler

    def log_message(self, fmt, *args):
        # 不向 stderr 输出原始 HTTP 日志，统一进入 LogStore。
        self.log_store.append(fmt % args, "DEBUG", "http")

    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(to_dict(payload), ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_sse(self, event: dict) -> None:
        body = f"data: {json.dumps(event, ensure_ascii=False)}\n\n".encode("utf-8")
        self.wfile.write(body)
        self.wfile.flush()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        query = parse_qs(parsed.query)
        path = parsed.path

        if path == "/api/v1/status":
            self._send_json({"ok": True, "status": self.state.snapshot()})
            return
        if path == "/api/v1/daily":
            frame = self.state.frame()
            limit = int(query.get("limit", ["30"])[0])
            features = frame.sorted_features()[-limit:] if frame else []
            self._send_json({"items": [to_dict(f) for f in features]})
            return
        if path == "/api/v1/events":
            limit = int(query.get("limit", ["50"])[0])
            self._send_json({"items": [to_dict(e) for e in self.state.events()[-limit:]]})
            return
        if path == "/api/v1/alerts":
            limit = int(query.get("limit", ["50"])[0])
            self._send_json({"items": [to_dict(a) for a in self.state.alerts()[-limit:]]})
            return
        if path == "/api/v1/reports":
            limit = int(query.get("limit", ["50"])[0])
            self._send_json({"items": [to_dict(r) for r in self.state.reports()[-limit:]]})
            return
        if path == "/api/v1/push":
            limit = int(query.get("limit", ["50"])[0])
            self._send_json({"items": self.push_store.list(limit)})
            return
        if path == "/api/v1/logs":
            lines = int(query.get("lines", ["100"])[0])
            self._send_json({"items": self.log_store.tail(lines)})
            return
        if path == "/api/v1/logs/stream":
            self._stream_logs()
            return
        if path == "/":
            self._send_static("index.html")
            return
        if path.startswith("/app/"):
            self._send_static(path[len("/app/"):])
            return
        self._send_json({"error": "not found"}, 404)

    def do_POST(self) -> None:
        if urlparse(self.path).path == "/api/v1/analyze":
            import threading

            threading.Thread(target=self.scheduler.run_analysis, daemon=True).start()
            self._send_json({"ok": True, "message": "analysis triggered"})
            return
        self._send_json({"error": "not found"}, 404)

    def _stream_logs(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        last_index = self.log_store.latest_index()
        try:
            while True:
                for item in self.log_store.since(last_index):
                    self._send_sse(item)
                    last_index = item["index"]
                time.sleep(1)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_static(self, name: str) -> None:
        target = (WEB_ROOT / name).resolve()
        if not str(target).startswith(str(WEB_ROOT.resolve())) or not target.is_file():
            self._send_json({"error": "not found"}, 404)
            return
        body = target.read_bytes()
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if target.name.endswith(".html"):
            content_type = "text/html; charset=utf-8"
        elif target.name.endswith(".css"):
            content_type = "text/css; charset=utf-8"
        elif target.name.endswith(".js"):
            content_type = "application/javascript; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def start_server(
    host: str,
    port: int,
    state: BackendState,
    push_store: PushStore,
    log_store: LogStore,
    scheduler: AnalysisScheduler,
) -> ThreadingHTTPServer:
    HealthBackendHandler.state = state
    HealthBackendHandler.push_store = push_store
    HealthBackendHandler.log_store = log_store
    HealthBackendHandler.scheduler = scheduler
    server = ThreadingHTTPServer((host, port), HealthBackendHandler)
    return server
