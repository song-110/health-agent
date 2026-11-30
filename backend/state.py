"""后台运行状态，供 API 查询。"""

from __future__ import annotations

import datetime as dt
import threading
from typing import Optional

from schema.models import DailyFeatureFrame, DynamicAlert, DynamicReport, RiskEvent, SlowBrainResponse
from utils.serialization import to_dict


class BackendState:
    def __init__(self):
        self._lock = threading.RLock()
        self._data = {
            "last_analysis_at": None,
            "feature_count": 0,
            "event_count": 0,
            "csv_mtime": None,
            "last_frame": None,
            "last_events": [],
            "last_alerts": [],
            "last_reports": [],
            "last_slow_brain": None,
        }

    def update(
        self,
        frame: Optional[DailyFeatureFrame] = None,
        events: Optional[list[RiskEvent]] = None,
        alerts: Optional[list[DynamicAlert]] = None,
        reports: Optional[list[DynamicReport]] = None,
        slow_brain: Optional[SlowBrainResponse] = None,
        csv_mtime: Optional[str] = None,
    ) -> None:
        with self._lock:
            if frame is not None:
                self._data["feature_count"] = len(frame.features)
                self._data["last_frame"] = frame
            if events is not None:
                self._data["event_count"] = len(events)
                self._data["last_events"] = events
            if alerts is not None:
                self._data["last_alerts"] = alerts
            if reports is not None:
                self._data["last_reports"] = reports
            if slow_brain is not None:
                self._data["last_slow_brain"] = slow_brain
            if csv_mtime is not None:
                self._data["csv_mtime"] = csv_mtime
            self._data["last_analysis_at"] = dt.datetime.now().isoformat()

    def snapshot(self) -> dict:
        with self._lock:
            data = {
                "last_analysis_at": self._data["last_analysis_at"],
                "feature_count": self._data["feature_count"],
                "event_count": self._data["event_count"],
                "active_alert_count": len(self._data["last_alerts"]),
                "active_report_count": len(self._data["last_reports"]),
                "csv_mtime": self._data["csv_mtime"],
                "last_slow_brain": to_dict(self._data["last_slow_brain"]),
            }
            return data

    def frame(self) -> Optional[DailyFeatureFrame]:
        with self._lock:
            return self._data["last_frame"]

    def events(self) -> list[RiskEvent]:
        with self._lock:
            return list(self._data["last_events"])

    def alerts(self) -> list[DynamicAlert]:
        with self._lock:
            return list(self._data["last_alerts"])

    def reports(self) -> list[DynamicReport]:
        with self._lock:
            return list(self._data["last_reports"])
