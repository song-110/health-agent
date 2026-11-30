"""录屏演示用动态数据流。

每 tick 一次，在真实 2026 上半年数据之后追加一天模拟数据，
让前端约每 10-15 秒看到新的动态异常报告。
"""

from __future__ import annotations

import csv
import datetime as dt
import random
from pathlib import Path


def _f(value, fallback: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


class DemoStreamer:
    def __init__(self, base_csv_path: str | Path, output_csv_path: str | Path, start_date: str = "2026-07-01"):
        self.base_csv_path = Path(base_csv_path)
        self.output_csv_path = Path(output_csv_path)
        self.next_date = dt.date.fromisoformat(start_date)
        self.base_rows = self._read_csv(self.base_csv_path)
        self.output_rows = self._read_csv(self.output_csv_path)
        if self.output_rows:
            last = self.output_rows[-1].get("date")
            if last:
                self.next_date = dt.date.fromisoformat(last) + dt.timedelta(days=1)
        random.seed(7)
        self.day_index = 0

    @staticmethod
    def _read_csv(path: Path) -> list[dict]:
        if not path.exists():
            return []
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def tick(self) -> Path:
        if not self.base_rows:
            raise FileNotFoundError(f"base csv not found: {self.base_csv_path}")
        last = self.base_rows[-1]
        date_str = self.next_date.isoformat()
        anomaly = (self.day_index % 2) == 1
        base_steps = _f(last.get("steps"), 14000)
        base_hr = _f(last.get("rest_hr"), 70)
        base_spo2 = _f(last.get("spo2_p50"), 96)
        base_sleep = _f(last.get("sleep_score"), 80)
        base_rdi = _f(last.get("rdi"), 4)

        if anomaly:
            row = {
                "date": date_str,
                "rest_hr": round(base_hr + random.uniform(8, 18), 1),
                "hr_p90": round(_f(last.get("hr_p90"), 115) + random.uniform(10, 22), 1),
                "spo2_p50": round(max(88, base_spo2 - random.uniform(3, 7)), 1),
                "spo2_min": round(max(84, base_spo2 - random.uniform(6, 11)), 1),
                "sleep_score": round(max(45, base_sleep - random.uniform(15, 28)), 1),
                "steps": int(base_steps + random.uniform(3000, 9000)),
                "rdi": round(base_rdi + random.uniform(9, 16), 1),
                "snore_freq": round(_f(last.get("snore_freq"), 10) + random.uniform(8, 16), 1),
                "high_alert": random.choice([1, 2, 3]),
            }
        else:
            row = {
                "date": date_str,
                "rest_hr": round(max(60, base_hr + random.uniform(-2, 4)), 1),
                "hr_p90": round(max(95, _f(last.get("hr_p90"), 115) + random.uniform(-4, 8)), 1),
                "spo2_p50": round(min(99, base_spo2 + random.uniform(-1.5, 1.5)), 1),
                "spo2_min": round(min(99, _f(last.get("spo2_min"), 94) + random.uniform(-2, 2)), 1),
                "sleep_score": round(min(95, base_sleep + random.uniform(-6, 6)), 1),
                "steps": int(max(2000, base_steps + random.uniform(-2500, 3500))),
                "rdi": round(max(1, base_rdi + random.uniform(-2, 3)), 1),
                "snore_freq": round(max(1, _f(last.get("snore_freq"), 10) + random.uniform(-3, 5)), 1),
                "high_alert": random.choice([0, 0, 0, 1]),
            }

        self.output_csv_path.parent.mkdir(parents=True, exist_ok=True)
        exists = self.output_csv_path.exists()
        with self.output_csv_path.open("a", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=row.keys())
            if not exists:
                writer.writeheader()
            writer.writerow(row)
        self.next_date += dt.timedelta(days=1)
        self.day_index += 1
        return self.output_csv_path
