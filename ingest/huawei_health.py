"""华为健康导出数据接入器。

只做标准化转换，不做医学判断。原始缺失关键信号不插值。
"""

from __future__ import annotations

import datetime as dt
import glob
import json
import os
from collections import defaultdict

from config.settings import FeatureConfig
from features.calculators import build_daily_features
from ingest.base import HealthDataSource
from schema.models import DataEnvelope, DailyFeatureFrame

TZ = dt.timezone(dt.timedelta(hours=8))


def day_str(ms: int) -> str:
    return dt.datetime.fromtimestamp(ms / 1000.0, tz=TZ).strftime("%Y-%m-%d")


def parse_num(value) -> float | None:
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    try:
        return float(s)
    except Exception:
        pass
    try:
        obj = json.loads(s)
        if isinstance(obj, dict):
            for key in ("bpm", "restBpm", "value"):
                if key in obj and isinstance(obj[key], (int, float, str)):
                    try:
                        return float(obj[key])
                    except Exception:
                        pass
    except Exception:
        pass
    return None


class HuaweiHealthSource(HealthDataSource):
    def __init__(self, root_dir: str, feature_config: FeatureConfig | None = None):
        self.root_dir = root_dir
        self.feature_config = feature_config or FeatureConfig()

    def load(self) -> DataEnvelope:
        frame = self.load_daily_features()
        return DataEnvelope(
            generated_at=dt.datetime.now(tz=TZ).isoformat(),
            data_quality=frame.metadata,
            payload=frame,
        )

    def load_daily_features(self) -> DailyFeatureFrame:
        raw = self._collect_raw()
        frame = build_daily_features(
            hr=raw["hr"],
            rest=raw["rest"],
            spo2=raw["spo2"],
            sleep=raw["sleep"],
            sport=raw["sport"],
            stress=raw["stress"],
            active_hours=raw["active_hours"],
            alerts=raw["alerts"],
            config=self.feature_config,
        )
        frame.metadata["source"] = "huawei_health"
        return frame

    def _collect_raw(self) -> dict:
        hr: dict[str, list[float]] = defaultdict(list)
        rest: dict[str, list[float]] = defaultdict(list)
        spo2: dict[str, list[float]] = defaultdict(list)
        stress: dict[str, list[float]] = defaultdict(list)
        active_hours: dict[str, list[int]] = defaultdict(list)
        sleep: dict[str, list[dict]] = defaultdict(list)
        sport: dict[str, list[dict]] = defaultdict(list)
        alerts: dict[str, dict[str, int]] = defaultdict(lambda: {"high": 0, "low": 0})

        self._collect_health_detail(hr, rest, spo2, stress, active_hours, alerts)
        self._collect_sleep(sleep)
        self._collect_sport(sport)

        return {
            "hr": dict(hr),
            "rest": dict(rest),
            "spo2": dict(spo2),
            "sleep": dict(sleep),
            "sport": dict(sport),
            "stress": dict(stress),
            "active_hours": dict(active_hours),
            "alerts": dict(alerts),
        }

    def _collect_health_detail(self, hr, rest, spo2, stress, active_hours, alerts) -> None:
        path = os.path.join(self.root_dir, "Health detail data & description", "*.json")
        for file_path in glob.glob(path):
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            seen_spo2: set = set()
            seen_stress: set = set()
            for record in data:
                for sample in record.get("samplePoints") or []:
                    key = sample.get("key")
                    start = sample.get("startTime")
                    if not key or start is None:
                        continue
                    d = day_str(start)
                    if key in ("DYNAMIC_HEART_RATE", "DATA_POINT_DYNAMIC_HEARTRATE"):
                        value = parse_num(sample.get("value"))
                        if value is not None:
                            hr[d].append(value)
                    elif key in ("RESTING_HEART_RATE", "DATA_POINT_NEW_REST_HEARTRATE"):
                        value = parse_num(sample.get("value"))
                        if value is not None:
                            rest[d].append(value)
                    elif key == "BLOOD_OXYGEN_SATURATION":
                        mark = (start, sample.get("endTime"))
                        if mark in seen_spo2:
                            continue
                        seen_spo2.add(mark)
                        value = parse_num(sample.get("value"))
                        if value is not None:
                            spo2[d].append(value)
                    elif key in ("HEART_RATE_RISE_ALARM", "HIGH_HEART_RATE"):
                        alerts[d]["high"] += 1
                    elif key in ("BRADYCARDIA_ALARM", "LOW_HEART_RATE"):
                        alerts[d]["low"] += 1
                    elif key in ("STRESS", "STRESS_DATA"):
                        mark = (start, sample.get("endTime"))
                        if mark in seen_stress:
                            continue
                        seen_stress.add(mark)
                        value = parse_num(sample.get("value"))
                        if value is not None:
                            stress[d].append(value)
                    elif key == "ACTIVE_HOUR":
                        value = parse_num(sample.get("value"))
                        active_hours[d].append(1 if value and value > 0 else 0)

    def _collect_sleep(self, sleep) -> None:
        path = os.path.join(self.root_dir, "Sample sequence data & description", "*.json")
        for file_path in glob.glob(path):
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for record in data:
                start = record.get("startTime")
                end = record.get("endTime")
                if start is None:
                    continue
                try:
                    summary = json.loads(record.get("summaryData") or "{}")
                except Exception:
                    summary = {}
                sleep[day_str(start)].append(
                    {
                        "score": float(summary.get("sleepScore") or 0),
                        "duration_h": (end - start) / 3600000.0 if end else None,
                        "efficiency": float(summary.get("sleepEfficiency") or 0),
                        "rdi": float(summary.get("rdi") or 0),
                        "snore_freq": float(summary.get("snoreFreq") or 0),
                        "deep_part": float(summary.get("deepPart") or 0),
                        "wake_count": float(summary.get("wakeCount") or 0),
                    }
                )

    def _collect_sport(self, sport) -> None:
        path = os.path.join(
            self.root_dir,
            "Sport per minute merged data & description",
            "sport per minute merged data.json",
        )
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        for day_record in data:
            for row in day_record.get("sportDataUserData") or []:
                start = row.get("startTime")
                if start is None:
                    continue
                basic = (row.get("sportBasicInfos") or [{}])[0]
                sport[day_str(start)].append(
                    {
                        "steps": int(basic.get("steps") or 0),
                        "distance": float(basic.get("distance") or 0),
                        "calorie": int(basic.get("calorie") or 0),
                    }
                )
